"""Word the agent's answers with an OpenRouter model (OPENROUTER_MODEL / OPENROUTER_KEY in .env).

The model only rewrites an answer the rules already decided to give. It sees the guest's message and
the facts the agent may share (never the whole booking), and it is told to answer in the guest's language.
Its reply is used only if it keeps every number in the facts and adds no new ones; otherwise, or if the
call fails, the template reply is used. Safety and escalation replies are never sent to the model.
"""
from __future__ import annotations

import json
import os
import re
import ssl
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
TIMEOUT_SECONDS = 15

SYSTEM_PROMPT = """You are a guest support assistant for short-term rental stays.
Write a short, friendly reply to the guest using ONLY the facts given.
Rules:
- Reply in the same language the guest wrote in.
- Include every fact exactly as given: codes, dates and times must keep the same digits.
- Do not add any other information, number, promise, link, or question.
- No greeting sign-off or signature. At most 3 sentences.
Send the reply with the send_reply tool."""

# Some models (e.g. tool-call-only models) can only answer with a tool call, so the reply comes back
# as the argument of this tool. Models that answer in plain text instead are accepted too.
REPLY_TOOL = {
    "type": "function",
    "function": {
        "name": "send_reply",
        "description": "Send the reply text to the guest.",
        "parameters": {
            "type": "object",
            "properties": {"reply": {"type": "string", "description": "The reply to the guest"}},
            "required": ["reply"],
        },
    },
}


def load_dotenv(path: str | None = None) -> None:
    """Read KEY=value lines from .env into os.environ (values already set in the environment win)."""
    path = path or os.path.join(ROOT, ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            os.environ.setdefault(key.strip().removeprefix("export "), value)


def _ssl_context() -> ssl.SSLContext:
    """Use certifi's CA bundle when installed: some macOS Python builds ship without system CAs."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _numbers(text: str) -> list[str]:
    return sorted(set(re.findall(r"\d+", text)))


def keeps_facts(reply: str, facts: str) -> bool:
    """True if the reply has exactly the numbers the facts have (codes keep leading zeros)."""
    fact_numbers = set(_numbers(facts))
    reply_numbers = set(_numbers(reply))
    # A date may be written without the year or with a different day format; the code and times may not.
    years = {n for n in fact_numbers if len(n) == 4 and n.startswith("20")}
    return (fact_numbers - years) <= reply_numbers and reply_numbers <= fact_numbers


def _reply_text(message: dict) -> str:
    for call in message.get("tool_calls") or []:
        fn = call.get("function") or {}
        if fn.get("name") == "send_reply":
            args = fn.get("arguments") or "{}"
            args = json.loads(args) if isinstance(args, str) else args
            return str(args.get("reply") or "").strip()
    return (message.get("content") or "").strip()


def _error_message(e: urllib.error.HTTPError) -> str:
    try:
        return json.loads(e.read(2000))["error"]["message"]
    except (ValueError, KeyError, TypeError):
        return e.reason or "request failed"


class ReplyWriter:
    def __init__(self, model: str | None = None, api_key: str | None = None):
        load_dotenv()
        self.model = model or os.environ.get("OPENROUTER_MODEL")
        self.api_key = api_key or os.environ.get("OPENROUTER_KEY") or os.environ.get("OPENROUTER_API_KEY")
        self.last_error: str | None = None

    @property
    def enabled(self) -> bool:
        return bool(self.model and self.api_key)

    def rewrite(self, guest_message: str, facts: str) -> str | None:
        """The model's wording of `facts`, or None to fall back to the template."""
        self.last_error = None
        if not self.enabled:
            self.last_error = "OPENROUTER_MODEL or OPENROUTER_KEY not set"
            return None
        body = {
            "model": self.model,
            "temperature": 0.2,
            "max_tokens": 200,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Guest message:\n{guest_message}\n\nFacts to share:\n{facts}"},
            ],
            "tools": [REPLY_TOOL],
            "tool_choice": {"type": "function", "function": {"name": "send_reply"}},
        }
        req = urllib.request.Request(
            OPENROUTER_URL, data=json.dumps(body).encode(), method="POST",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json",
                     "X-Title": "guest-triage-agent"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS, context=_ssl_context()) as r:
                data = json.load(r)
            reply = _reply_text(data["choices"][0]["message"])
        except urllib.error.HTTPError as e:
            self.last_error = f"OpenRouter HTTP {e.code}: {_error_message(e)}"
            return None
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError) as e:
            self.last_error = f"OpenRouter call failed: {e}"
            return None
        if not reply:
            self.last_error = "model returned an empty reply"
            return None
        if not keeps_facts(reply, facts):
            self.last_error = "model reply changed, dropped or added a number"
            return None
        return reply
