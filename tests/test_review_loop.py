"""Replay the skill's JSON decisions with synthetic inputs, without Gemini or GitHub."""

import json
import re
import unittest
from pathlib import Path

REFERENCES = Path(__file__).resolve().parents[1] / "skills/pstack/references"


def tables(path):
    text = (REFERENCES / path).read_text(encoding="utf-8")
    return [json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", text, re.S)]


POLICY, RECEIPT_PROOFS = tables("playbooks/review-loop.md")
DELIVERY, COMPLETION = tables("review-loop/publish.md")


def decide(rows, *facts):
    """Interpret ordered first-match rules, never default to a write."""
    return next(action for condition, action in rows if condition == "otherwise" or condition in facts)


def worker(event, age, *, current=True, lease=30):
    if not current:
        event = "superseded"
    elif age >= lease and event in {"active", "unknown"}:
        event = "expired"
    return POLICY["workers"][event]


def slots(live, used):
    return max(0, min(POLICY["max_in_flight"] - live, POLICY["turn_budget"] - used))


def select(ordered, count):
    """Input is in normal priority order, with (waiting_since, key) entries."""
    oldest = sorted(ordered)[:min(count, POLICY["oldest_slots"])]
    return (oldest + [entry for entry in ordered if entry not in oldest])[:count]


class ReviewLoopReplay(unittest.TestCase):
    def test_five_ready_siblings_and_one_expired_worker(self):
        actions = [worker(event, 31) for event in ["ready"] * 5 + ["active"]]
        self.assertEqual(actions, ["stage"] * 5 + ["retry"])
        self.assertEqual(worker("active", 29), "keep")
        self.assertEqual(worker("unknown", 29), "keep")
        self.assertEqual(worker("unknown", 30), "retry")
        self.assertEqual(worker("ready", 42, current=False), "ignore")

    def test_failure_isolation_and_retry_budget(self):
        self.assertEqual([worker(e, 1) for e in ("blocked", "error", "stale", "skipped")],
                         ["block", "retry", "probe", "probe"])
        self.assertEqual(POLICY["retry_minutes"], [15, 30, 60])
        self.assertEqual(slots(1, 6), 3)
        self.assertEqual(slots(6, 0), 0)
        self.assertEqual(slots(0, 10), 0)

    def test_old_backlog_drains_under_continuous_arrivals(self):
        backlog = [(0, i) for i in range(16)]
        for tick in range(1, 17):
            arrivals = [(tick, i) for i in range(6)]
            picked = select(arrivals + backlog, slots(0, 0))
            self.assertEqual(len(set(picked)), 6)
            self.assertIn((0, tick - 1), picked)
            backlog = [job for job in arrivals + backlog if job not in picked]
        self.assertFalse(any(age == 0 for age, key in backlog))

    def test_oldest_probe_and_last_free_seat(self):
        cold = (0, 42)
        hot = [(1, i) for i in range(20)]
        # Two detail reads per target, plus one call for the next partial page.
        count, remainder = divmod(POLICY["probe_calls"], 2)
        self.assertEqual((count, remainder), (7, 1))
        self.assertIn(cold, select(hot + [cold], count))
        self.assertEqual(select(hot + [cold], slots(5, 0)), [cold])
        self.assertEqual(select(hot + [cold], 0), [])

    def test_legacy_short_header_needs_native_sha(self):
        def accepts(*evidence):
            return any(set(row).issubset(evidence) for row in RECEIPT_PROOFS)

        self.assertFalse(accepts())
        self.assertFalse(accepts("legacy_header", "matching_prefix"))
        self.assertFalse(accepts("legacy_header", "native_commit_id"))
        self.assertFalse(accepts("native_commit_id"))
        self.assertTrue(accepts("legacy_header", "matching_prefix", "native_commit_id"))
        self.assertTrue(accepts("canonical_stamp"))
        self.assertTrue(accepts("canonical_provenance"))

    def test_push_after_publication_even_at_same_timestamp(self):
        reviewed = {"sha": "a" * 40, "updated_at": 123}
        live = {"sha": "b" * 40, "updated_at": 123}
        self.assertEqual(decide(DELIVERY, "validated"), "publish")
        change = "version_changed" if reviewed["sha"] != live["sha"] else "same_version"
        self.assertEqual(decide(COMPLETION, change), "probe")
        self.assertEqual(decide(COMPLETION, "read_failed", "same_version"), "reconcile")
        self.assertEqual(decide(COMPLETION), "reconcile")

    def test_crash_after_submit_replays_receipt_without_reposting(self):
        actions = [
            decide(DELIVERY, "validated"),
            decide(DELIVERY, "uncertain_write", "validated"),
            decide(DELIVERY, "receipt_found", "uncertain_write", "validated"),
            decide(COMPLETION, "same_version"),
        ]
        self.assertEqual(actions, ["publish", "hold", "record", "done"])
        self.assertEqual(decide(DELIVERY, "receipt_found", "version_changed"), "record")
        self.assertEqual(decide(COMPLETION, "version_changed"), "probe")

    def test_stale_issue_or_pr_and_permission_loss(self):
        for condition, expected in [
            ("version_changed", "probe"), ("ineligible", "retire"), ("permission_missing", "block")
        ]:
            with self.subTest(condition=condition):
                self.assertEqual(decide(DELIVERY, condition, "validated"), expected)
        self.assertEqual(decide(DELIVERY), "block")

    def test_malformed_delivery_transitions_to_retry_not_block(self):
        self.assertEqual(decide(DELIVERY, "malformed"), "retry")
        self.assertEqual(decide(DELIVERY, "malformed", "validated"), "retry")
        self.assertEqual(decide(DELIVERY, "permission_missing", "malformed"), "block")
        self.assertEqual(decide(DELIVERY, "receipt_found", "malformed"), "record")
        self.assertEqual(decide(DELIVERY, "version_changed", "malformed"), "probe")

    def test_mode_b_and_mode_c_contract_is_consistent_across_interrogate_worker_and_publish(self):
        interrogate_text = (REFERENCES / "workflows/interrogate.md").read_text(encoding="utf-8")
        worker_text = (REFERENCES / "review-loop/worker.md").read_text(encoding="utf-8")
        publish_text = (REFERENCES / "review-loop/publish.md").read_text(encoding="utf-8")
        review_loop_text = (REFERENCES / "playbooks/review-loop.md").read_text(encoding="utf-8")

        # Shared Mode B and Mode C structural tokens across all three specifications.
        shared_mode_b_c_tokens = (
            "Review: approved",
            "## 方向评估",
            "## Direction Assessment",
            "## 其他意见",
            "<!-- gemini-app-pr-review: repo=<owner>/<repo> pr=<number> head_sha=<40-char-head-sha> -->",
            "Triage: valid-ready | needs-decision | needs-info | already-resolved | duplicate | not-planned",
            "## 仓库现状核验",
            "## 合理性评估",
            "## 验收与改动边界",
            "## 待决选项",
            "## 需补充信息",
            "## 关联实现与单据",
            "decorative emojis",
        )
        for doc_name, text in (
            ("interrogate.md", interrogate_text),
            ("worker.md", worker_text),
            ("publish.md", publish_text),
        ):
            for token in shared_mode_b_c_tokens:
                with self.subTest(doc=doc_name, token=token):
                    self.assertIn(token, text)

        # All 8 Issue watermark keys must appear in interrogate.md, worker.md, and publish.md.
        watermark_keys = (
            "repo",
            "issue",
            "verdict",
            "round",
            "last_comment_id",
            "body_anchor",
            "issue_updated_at",
            "baseline_sha",
        )
        for key in watermark_keys:
            self.assertIn(f"{key}=", interrogate_text)
            self.assertIn(f"{key}=", worker_text)
            self.assertIn(f"`{key}`", publish_text)

        # Complete Mode C verdict-to-convergence-heading mapping must be explicit in worker.md and publish.md.
        for mapping in (
            "`valid-ready` -> `## 验收与改动边界`",
            "`needs-decision` -> `## 待决选项`",
            "`needs-info` -> `## 需补充信息`",
            "## 关联实现与单据",
        ):
            self.assertIn(mapping, worker_text)
            self.assertIn(mapping, publish_text)
        for terminal_verdict in ("`already-resolved`", "`duplicate`", "`not-planned`"):
            self.assertIn(terminal_verdict, worker_text)
            self.assertIn(terminal_verdict, publish_text)

        # Worker dispatch forwards skills and inlines Mode B/C headers verbatim.
        for snippet in (
            'skills=["user:pstack"]',
            "Review: approved | changes-requested | needs-decision",
            "Reviewer: Gemini App (<exact-exposed-model-or-Gemini>) @ <8-char-head-sha>",
            "> Reviewed via **Gemini App** · Model: **<same-model>** · Commit: `<40-char-head-sha>`",
            "Type: bug | feature | refactor | docs | question · Reviewer: Gemini App (<exact-exposed-model-or-Gemini>) @ <8-char-default-branch-sha>",
            "> Reviewed via **Gemini App** · Model: **<same-model>** · Baseline: `<40-char-default-branch-sha>` · Round: `<N>`",
        ):
            self.assertIn(snippet, worker_text)

        # Harvest and publish gates align on rejecting malformed packets without calling GitHub.
        self.assertIn("Format gate in `references/review-loop/publish.md`", review_loop_text)
        self.assertIn("even on unmounted turns", review_loop_text)
        self.assertIn("## Format gate before staging or publishing", publish_text)
        self.assertIn("Never publish a non-compliant body", publish_text)

    def test_setup_readback_gate_and_missing_board_recovery_preserve_existing_ledgers(self):
        REQUIRED_SECTIONS = ("## Configuration", "## Runtime Lease & Watermarks", "## Session Cleanup Gates")

        def setup_board(disk, *, now_iso, schedule_titles):
            watermarks = disk.get("watermarks.json")
            packets = disk.get("pending-publish.json")
            existing_board = disk.get("task.md")

            if watermarks is None:
                watermarks = {}
            if packets is None:
                packets = []

            if existing_board and "loop_boot_at:" in existing_board:
                boot_at = re.search(r"loop_boot_at: `([^`]+)`", existing_board).group(1)
            else:
                timestamps = [
                    ts
                    for rec in watermarks.values()
                    for ts in (rec.get("first_seen_at"), rec.get("updated_at"))
                    if ts
                ]
                boot_at = min(timestamps) if timestamps else now_iso

            gates = "\n".join(f"- [ ] Perpetual patrol clock `{title}`" for title in schedule_titles)
            board = (
                "# Unified Review Loop Board\n\n"
                "## Configuration\n- targets: `pr, issue`\n\n"
                f"## Runtime Lease & Watermarks\n- schema_version: `2`\n- loop_boot_at: `{boot_at}`\n\n"
                f"## Session Cleanup Gates\n{gates}\n"
            )
            return {"task.md": board, "watermarks.json": watermarks, "pending-publish.json": packets}

        def verify_readback(disk):
            board = disk.get("task.md")
            if not board or any(sec not in board for sec in REQUIRED_SECTIONS):
                return "blocked (state-error)"
            if "<exact-title-" in board:
                return "blocked (state-error)"
            if not isinstance(disk.get("watermarks.json"), dict) or not isinstance(disk.get("pending-publish.json"), list):
                return "blocked (state-error)"
            return "ready"

        fresh = setup_board({}, now_iso="2026-12-23T00:00:00Z", schedule_titles=["Patrol clock one", "Patrol clock two"])
        self.assertEqual(verify_readback(fresh), "ready")
        self.assertEqual(fresh["watermarks.json"], {})
        self.assertEqual(fresh["pending-publish.json"], [])

        dropped = dict(fresh)
        dropped.pop("task.md")
        self.assertEqual(verify_readback(dropped), "blocked (state-error)")

        placeholder = setup_board({}, now_iso="2026-12-23T00:00:00Z", schedule_titles=["<exact-title-1>"])
        self.assertEqual(verify_readback(placeholder), "blocked (state-error)")

        existing_disk = {
            "watermarks.json": {
                "pr:sample/alpha#1": {"status": "done", "first_seen_at": "2026-12-20T14:54:09Z", "updated_at": "2026-12-21T01:00:00Z"},
                "pr:sample/alpha#2": {"status": "pending", "first_seen_at": "2026-12-23T08:00:00Z", "updated_at": "2026-12-23T08:56:30Z"},
            },
            "pending-publish.json": [{"key": "pr:sample/alpha#3"}],
        }
        recovered = setup_board(
            existing_disk,
            now_iso="2026-12-23T13:30:00Z",
            schedule_titles=["Patrol clock one", "Patrol clock two", "Patrol clock three", "Patrol clock four"],
        )
        self.assertEqual(verify_readback(recovered), "ready")
        self.assertEqual(len(recovered["watermarks.json"]), 2)
        self.assertEqual(len(recovered["pending-publish.json"]), 1)
        self.assertIn("loop_boot_at: `2026-12-20T14:54:09Z`", recovered["task.md"])

    def test_board_durability_and_missing_task_fail_closed_contract(self):
        setup_text = (REFERENCES / "review-loop/setup.md").read_text(encoding="utf-8")
        review_loop_text = (REFERENCES / "playbooks/review-loop.md").read_text(encoding="utf-8")

        for snippet in (
            "/working_dir/<conversation_id>/artifacts/planner/",
            "When rebuilding a missing `task.md` alongside an existing `watermarks.json` or `pending-publish.json`, never overwrite those files with `{}` or `[]`",
            "recover `loop_boot_at` from the earliest `first_seen_at` or `updated_at`",
            "Read back `task.md`, `watermarks.json`, and `pending-publish.json` via `view_file`",
            "blocked (state-error)",
            "zero `<exact-title-...>` placeholders before reporting setup complete",
        ):
            self.assertIn(snippet, setup_text, snippet)

        for snippet in (
            "/working_dir/<conversation_id>/artifacts/planner/<file>",
            "If `task.md` is missing or unreadable on disk",
            "blocked (state-error)",
            "without falling back to chat history or context-compaction summaries",
            "leaving existing `watermarks.json` and `pending-publish.json` untouched",
        ):
            self.assertIn(snippet, review_loop_text, snippet)

if __name__ == "__main__":
    unittest.main()
