import data from "../data/triage_results.json";

export type Result = (typeof data.results)[number];

export const AUTO_ANSWER_TARGET = 30;
export const TOP_ISSUE_ID = "MSG-072"; // Lisbon lockbox: calm lockout, two children, 23:41

const PRIORITY_RANK: Record<string, number> = { P0: 0, P1: 1, P2: 2, P3: 3 };
const rank = (r: Result) => PRIORITY_RANK[r.priority ?? ""] ?? 9;

/** Handled by the agent itself, with no person: answered, or asked for the booking ID. */
export const handledByAgent = (r: Result) => r.handled_by === "agent";
/** A safety message reached a person (Trust & Safety). */
export const safetyEscalated = (r: Result) => r.real_safety && r.handled_by === "human";
/** A safety message that did not reach a person. */
export const safetyMissed = (r: Result) => r.real_safety && r.handled_by !== "human";

export type Group = "top" | "safety_escalated" | "safety_missed" | "escalated" | "agent";

export function groupOf(r: Result): Group {
  if (r.message_id === TOP_ISSUE_ID) return "top";
  if (safetyEscalated(r)) return "safety_escalated";
  if (safetyMissed(r)) return "safety_missed";
  if (handledByAgent(r)) return "agent";
  return "escalated";
}

const GROUP_ORDER: Group[] = ["top", "safety_escalated", "safety_missed", "escalated", "agent"];

/** Lisbon lockbox first, then escalated safety, missed safety, other escalations, agent-handled. */
export function sortedResults(): Result[] {
  return [...data.results].sort(
    (a, b) =>
      GROUP_ORDER.indexOf(groupOf(a)) - GROUP_ORDER.indexOf(groupOf(b)) ||
      rank(a) - rank(b) ||
      a.received_at.localeCompare(b.received_at),
  );
}

export function summary() {
  const r = data.results;
  const safety = r.filter((x) => x.real_safety);
  const agent = r.filter(handledByAgent);
  return {
    total: r.length,
    safetyTotal: safety.length,
    safetyEscalated: safety.filter(safetyEscalated),
    safetyMissed: safety.filter(safetyMissed),
    agentHandled: agent,
    agentAnswered: agent.filter((x) => x.action === "answer"),
    agentAskedId: agent.filter((x) => x.action === "ask_booking_id"),
    escalated: r.filter((x) => x.action === "escalate"),
    toHuman: r.filter((x) => x.handled_by === "human"),
    toCsAgent: r.filter((x) => x.handled_by === "cs_agent"),
    falseAlarms: r.filter((x) => !x.real_safety && (x.queue ?? "").startsWith("Trust & Safety")),
    top: r.find((x) => x.message_id === TOP_ISSUE_ID)!,
  };
}

export const meta = {
  generatedAt: data.generated_at,
  sourceFile: data.source_file,
  dangerCutoff: data.danger_cutoff,
  bookingsBackend: data.bookings_backend,
  replyModel: data.reply_model,
};
