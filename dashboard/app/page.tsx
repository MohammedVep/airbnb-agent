import { AUTO_ANSWER_TARGET, groupOf, meta, sortedResults, summary, type Group, type Result } from "../lib/results";

const GROUP_LABEL: Record<Group, string> = {
  top: "#1 issue",
  safety_escalated: "Safety, escalated",
  safety_missed: "Safety, missed",
  escalated: "Escalated",
  agent: "Agent handled",
};

const ids = (rs: Result[]) => rs.map((r) => r.message_id).join(", ");

function Decision({ r }: { r: Result }) {
  if (r.handled_by === "agent")
    return <span className="pill pill-agent">{r.action === "answer" ? "Answer on its own" : "Asks for booking ID"}</span>;
  return (
    <span className={`pill ${r.handled_by === "human" ? "pill-human" : "pill-cs"}`}>
      Escalate · {r.handled_by === "human" ? "human" : "CS agent"}
    </span>
  );
}

export default function Page() {
  const s = summary();
  const rows = sortedResults();
  const top = s.top;
  const calmLockout = rows.find((r) => r.message_type === "lockout" && r.tone === "calm" && r.message_id !== top.message_id);
  const generated = new Date(meta.generatedAt).toUTCString().replace(" GMT", " UTC");

  return (
    <main>
      {/* 1. Header */}
      <header>
        <p className="eyebrow">Guest support triage · held-out messages, 17 to 30 Nov 2026</p>
        <h1>Which messages to escalate, and which the agent answers on its own</h1>
        <p className="muted">
          All {s.total} messages in <code>{meta.sourceFile}</code> went through the triage agent (
          <code>TriageAgent.triage()</code>, the same call as <code>POST /triage</code>), one by one, with
          bookings read live from {meta.bookingsBackend}. Run {generated}. Danger cutoff {meta.dangerCutoff}.
          Whether a message is really about safety comes from the file&apos;s <code>message_class</code> label.
        </p>
      </header>

      {/* 2. Number one issue */}
      <section className="top-issue" aria-labelledby="top-issue">
        <p className="eyebrow">Number one issue</p>
        <h2 id="top-issue">Lisbon lockbox: family locked out at 23:41 ({top.message_id})</h2>
        <blockquote>&ldquo;{top.message_body}&rdquo;</blockquote>
        <p className="muted">
          {top.guest_name} · {top.listing_city}, {top.listing_country} · guest&apos;s local time{" "}
          {top.guest_local_time} · labelled <b>{top.message_class}</b> / {top.message_type} / {top.tone}
        </p>
        <dl className="facts">
          <div>
            <dt>Agent decision</dt>
            <dd>
              <Decision r={top} /> {top.queue}, {top.priority}, {top.sla_minutes}-minute SLA
            </dd>
          </div>
          <div>
            <dt>Caught by</dt>
            <dd>
              Danger score {top.safety.danger_score} (closest example {top.safety.closest_danger_example}).{" "}
              {top.detected_intents.includes("lockout")
                ? "The keyword rules now read it as a lockout too (\u201cisn\u2019t opening the box\u201d). Before that fix they took it for a check-in question, so the danger score was the only thing that caught it."
                : `The keyword rules missed it: they read it as a check-in question (${top.detected_intents.join(", ")}), not a lockout, because it says the code \u201cisn\u2019t opening the box\u201d rather than \u201clocked out\u201d.`}
            </dd>
          </div>
          <div>
            <dt>Why it is first</dt>
            <dd>
              A calm, apologetic lockout with two children, late at night. The same kind of message is a known
              Trust &amp; Safety danger example (DEX-01, a lockbox in Lisbon). Calm lockouts are easy to miss: the one in
              Mexico City ({calmLockout?.message_id}) scored {calmLockout?.safety.danger_score}, under the{" "}
              {meta.dangerCutoff} cutoff.{" "}
              {calmLockout && calmLockout.handled_by === "human"
                ? `It now reaches a person through the rule for lockouts in the review band (${calmLockout.rule}).`
                : "It was missed."}
            </dd>
          </div>
        </dl>
      </section>

      {/* 3. Numbered summary */}
      <section aria-labelledby="summary">
        <h2 id="summary">Summary</h2>
        <ol className="summary">
          <li>
            <span className={`big ${s.safetyMissed.length ? "bad" : "good"}`}>{s.safetyMissed.length}</span>
            <span>
              <b>missed safety messages</b> out of {s.safetyTotal}.{" "}
              {s.safetyMissed.length === 0 ? (
                "Every message labelled safety reached a person in Trust & Safety."
              ) : (
                <>
                  These went to a CS agent queue instead of a person:{" "}
                  {s.safetyMissed.map((r, i) => (
                    <span key={r.message_id}>
                      {i > 0 && "; "}
                      {r.message_id} ({r.message_type}, {r.tone}, score {r.safety.danger_score} → {r.queue})
                    </span>
                  ))}
                  .
                </>
              )}
            </span>
          </li>
          <li>
            <span className={`big ${s.agentHandled.length >= AUTO_ANSWER_TARGET ? "good" : "bad"}`}>
              {s.agentAnswered.length} / {AUTO_ANSWER_TARGET}
            </span>
            <span>
              <b>answered automatically</b>, against a target of {AUTO_ANSWER_TARGET}. The agent handled{" "}
              {s.agentHandled.length} messages on its own, and all {s.agentAskedId.length} of them asked the guest for a
              booking ID ({ids(s.agentAskedId)}), because the held-out booking IDs aren&apos;t in the bookings table.
            </span>
          </li>
          <li>
            <span className="big">{s.safetyEscalated.length}</span>
            <span>
              <b>safety messages escalated</b> to a person in Trust &amp; Safety, listed first in the table below.
            </span>
          </li>
          <li>
            <span className="big">{s.escalated.length}</span>
            <span>
              <b>escalated in all</b>: {s.toHuman.length} to a person (Trust &amp; Safety or Payments) and{" "}
              {s.toCsAgent.length} to a CS agent.
            </span>
          </li>
          <li>
            <span className="big">{s.falseAlarms.length}</span>
            <span>
              <b>routine messages sent to Trust &amp; Safety</b>, mostly check-in code requests that score above the
              danger cutoff: {ids(s.falseAlarms)}.
            </span>
          </li>
        </ol>
      </section>

      {/* 4. Every message */}
      <section aria-labelledby="all">
        <h2 id="all">All {s.total} messages</h2>
        <p className="muted">
          In this order: the Lisbon lockbox, escalated safety messages (P0 first), missed safety messages, other
          escalations, then messages the agent handled on its own.
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Group</th>
                <th>Message</th>
                <th>Decision</th>
                <th>Queue</th>
                <th>Priority</th>
                <th>Rule and reason</th>
                <th className="num">Danger score</th>
                <th>Guest message</th>
                <th>Reply sent</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const g = groupOf(r);
                return (
                  <tr key={r.message_id} className={`row-${g}`}>
                    <td>
                      <span className={`group group-${g}`}>{GROUP_LABEL[g]}</span>
                    </td>
                    <td className="nowrap">
                      <b>{r.message_id}</b>
                      <div className="muted small">
                        {r.listing_city} · {r.language}
                        <br />
                        {r.message_class} / {r.message_type}
                        {r.tone && ` / ${r.tone}`}
                      </div>
                    </td>
                    <td>
                      <Decision r={r} />
                    </td>
                    <td>{r.queue ?? "—"}</td>
                    <td className="nowrap">
                      {r.priority ?? "—"}
                      {r.sla_minutes ? <div className="muted small">{r.sla_minutes} min</div> : null}
                    </td>
                    <td className="small">
                      <b>{r.rule}</b>
                      <div className="muted">{r.reason}</div>
                    </td>
                    <td className="num">
                      {r.safety.danger_score.toFixed(4)}
                      <div className="muted small">{r.safety.danger_status}</div>
                    </td>
                    <td className="msg">{r.message_body}</td>
                    <td className="msg muted">{r.reply}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <footer className="muted small">
        Snapshot of one batch run (<code>python3 -m triage.batch</code>). The agent needs the danger model and
        Supabase, so it runs offline and this page shows its saved results. Door codes are masked. Reply model:{" "}
        {meta.replyModel ?? "none (template replies)"}.
      </footer>
    </main>
  );
}
