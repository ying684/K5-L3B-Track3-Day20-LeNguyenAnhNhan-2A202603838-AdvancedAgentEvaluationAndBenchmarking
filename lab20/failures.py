"""Block 3.3 — 5-bucket MECE failure breakdown of the dev-baseline run.

Every FAILED trial (final attempt status 'fail' or 'error') gets exactly ONE bucket: the first rule that fires.

  5a Harness / Infra Error        status == 'error' OR termination_reason in {'infra_error', 'max_turns'}
  4 Simulator / Ambiguity Breakdown   audit.sim_drift_evidence(...) fires OR audit.has_uncertainty(...)
  2 Tool Schema / Arg Error       a WRITE tool call returned "Error: ..." and no LATER call to the same tool name
                                  succeeded (the agent never recovered)
  1 Policy / Reasoning Violation  replaying the successful write calls in order on a fresh env, at least one
                                  violates policy_rules.check_action (evaluated on the DB *before* that call)
  5b Harness / Infra Error        some TOOL message contains "[truncated by harness]" AND the trajectory has no
                                  successful write call (the agent never saw the data it needed)
  3 Context / State Tracking Loss  the agent performed FEWER successful write calls than the golden answer has,
                                  or wrote to an order that no golden action touches
  Other                           none of the above (should stay < 15 %)

Evaluation order: 5a -> 4 -> 2 -> 1 -> 5b -> 3 -> Other (MECE by construction).
"""
from __future__ import annotations

from collections import Counter

from benchmarks.tau2_bench_lite import RetailEnv, WRITE_TOOLS, load_fresh_db

from . import audit
from .common import FAILURE_BUCKETS, OTHER_BUCKET, tool_calls_with_results
from .ofat import final_attempts
from .policy_rules import check_action

TRUNC = "[truncated by harness]"


def classify_failure(rec: dict, task: dict, rules: dict, fresh_db: dict | None = None) -> tuple[str, str]:
    """Return (bucket, evidence) for ONE failed final attempt."""
    fresh_db = fresh_db or load_fresh_db()
    calls = tool_calls_with_results(rec)
    good_writes = audit.successful_write_calls(rec)
    logged_ids = {m["tool_call_id"] for m in rec.get("messages", []) if m.get("role") == "tool"}

    # TODO(Block 3.8 – failure rules: infra & simulator): rules 5a and 4
    if rec.get("status") == "error" or rec.get("termination_reason") in {"infra_error", "max_turns"}:
        return (
            "Harness / Infra Error",
            f"status={rec.get('status')}, termination_reason={rec.get('termination_reason')}",
        )

    drift_ev = audit.sim_drift_evidence(rec, task, fresh_db, rules)
    if drift_ev is not None:
        return "Simulator / Ambiguity Breakdown", drift_ev
    if audit.has_uncertainty(rec, rules):
        return "Simulator / Ambiguity Breakdown", "user simulator expressed uncertainty marker"

    # TODO(Block 3.9 – failure rule: tool error): rule 2 (unrecovered tool error)
    for idx, (tc, res) in enumerate(calls):
        if tc.get("name") in WRITE_TOOLS and res.startswith("Error:"):
            recovered = any(
                later_tc.get("name") == tc.get("name")
                and later_tc.get("id") in logged_ids
                and not later_res.startswith("Error")
                for later_tc, later_res in calls[idx + 1:]
            )
            if not recovered:
                return "Tool Schema / Arg Error", f"unrecovered write tool error in {tc['name']}: {res[:90]}"

    # TODO(Block 3.10 – failure rule: policy): rule 1 (replay, check before applying each write)
    env = RetailEnv()
    for tc in good_writes:
        violated = check_action(env.db, tc["name"], tc["arguments"])
        if violated:
            return "Policy / Reasoning Violation", f"{tc['name']} violated {', '.join(violated)}"
        env.call(tc["name"], tc["arguments"])

    # TODO(Block 3.11 – failure rules: truncation & state): rule 5b, rule 3, else Other
    has_trunc = any(
        TRUNC in m.get("content", "")
        for m in rec.get("messages", [])
        if m.get("role") == "tool"
    )
    if has_trunc and not good_writes:
        return "Harness / Infra Error", "tool output truncated by harness and no successful write call"

    golden_writes = [a for a in task.get("golden_actions", []) if a.get("name") in WRITE_TOOLS]
    golden_orders = {
        a["arguments"].get("order_id")
        for a in golden_writes
        if isinstance(a.get("arguments"), dict)
    }
    if len(good_writes) < len(golden_writes):
        return (
            "Context / State Tracking Loss",
            f"performed {len(good_writes)} successful write(s) vs {len(golden_writes)} golden write(s)",
        )
    for tc in good_writes:
        oid = tc.get("arguments", {}).get("order_id")
        if oid not in golden_orders:
            return (
                "Context / State Tracking Loss",
                f"wrote to order {oid} not in golden target orders {sorted(o for o in golden_orders if o)}",
            )

    return OTHER_BUCKET, "other end-state mismatch vs golden answer"


def failure_breakdown(records: list[dict], tasks: dict, rules: dict) -> list[dict]:
    """One row per failed trial, sorted by (task_id, trial): task_id, trial, attempt, status, bucket, evidence."""
    fresh = load_fresh_db()
    rows = []
    for (tid, trial), r in sorted(final_attempts(records).items()):
        if r["status"] == "pass":
            continue
        bucket, ev = classify_failure(r, tasks[tid], rules, fresh)
        rows.append({"task_id": tid, "trial": trial, "attempt": r["attempt"], "status": r["status"],
                     "bucket": bucket, "evidence": ev})
    return rows


def prioritise(rows: list[dict], leverage: dict[str, float]) -> list[dict]:
    """Frequency x Fix-Leverage matrix. One row per bucket in FAILURE_BUCKETS + [OTHER_BUCKET] with keys
    bucket, count, share (= count / total failures, round 4), leverage, priority_score (= share * leverage,
    round 4), rank (1 = highest score; ties broken by higher count, then bucket name). Sorted by rank."""
    # TODO(Block 3.12 – prioritisation): Frequency x Fix-Leverage ranking
    total = len(rows)
    counts = Counter(r["bucket"] for r in rows)
    items: list[dict] = []
    for b in [*FAILURE_BUCKETS, OTHER_BUCKET]:
        cnt = counts[b]
        share = round(cnt / total, 4) if total > 0 else 0.0
        lev = float(leverage[b])
        pscore = round(share * lev, 4)
        items.append({
            "bucket": b,
            "count": cnt,
            "share": share,
            "leverage": lev,
            "priority_score": pscore,
        })
    items.sort(key=lambda x: (-x["priority_score"], -x["count"], x["bucket"]))
    for rank, item in enumerate(items, start=1):
        item["rank"] = rank
    return items
