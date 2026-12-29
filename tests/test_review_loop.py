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
        self.assertEqual((count, remainder), (12, 1))
        self.assertGreaterEqual(POLICY["probe_calls"] // 3, POLICY["max_in_flight"])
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

    def test_large_diff_pagination_actions_fallback_and_callee_audit_contract(self):
        tools_text = (REFERENCES / "gemini-tools.md").read_text(encoding="utf-8")
        worker_text = (REFERENCES / "review-loop/worker.md").read_text(encoding="utf-8")
        interrogate_text = (REFERENCES / "workflows/interrogate.md").read_text(encoding="utf-8")

        for doc_name, text in (
            ("gemini-tools.md", tools_text),
            ("worker.md", worker_text),
            ("interrogate.md", interrogate_text),
        ):
            with self.subTest(doc=doc_name):
                self.assertIn("batch_get_file_contents", text)
                self.assertIn("github_actions_fallback", text)
                self.assertIn("actions_list", text)
                self.assertIn("get_failed_ci_summary", text)

        self.assertIn("perPage=5", tools_text)
        self.assertIn("perPage=2", tools_text)
        self.assertIn("perPage=5", worker_text)
        self.assertIn("perPage=2", worker_text)
        self.assertIn("<= 3", worker_text)
        self.assertIn("## Inline PR inspection guardrails", worker_text)
        self.assertIn("[... output truncated:", worker_text)
        self.assertIn("Cross-file callee precondition check", worker_text)
        self.assertIn("Callee Precondition & Contract-Reuse Audit", interrogate_text)

    def test_optional_email_wake_doorbell_contract(self):
        setup_text = (REFERENCES / "review-loop/setup.md").read_text(encoding="utf-8")
        review_loop_text = (REFERENCES / "playbooks/review-loop.md").read_text(encoding="utf-8")

        for doc_name, text in (
            ("setup.md", setup_text),
            ("review-loop.md", review_loop_text),
        ):
            with self.subTest(doc=doc_name):
                self.assertIn("email_wake_filter", text)
                self.assertIn("schedules:create_email_based", text)
                self.assertIn("## Session Cleanup Gates", text)
                self.assertIn("untrusted", text)

        self.assertIn("schedules:update_email_based", setup_text)
        self.assertIn("without wrapping backticks", setup_text)
        self.assertIn("**zero** semantic `condition`", setup_text)
        self.assertIn("60m fallback", setup_text)
        self.assertIn("email wake doorbell", review_loop_text)

    def test_cold_start_board_rehydration_contract(self):
        tools_text = (REFERENCES / "gemini-tools.md").read_text(encoding="utf-8")
        review_loop_text = (REFERENCES / "playbooks/review-loop.md").read_text(encoding="utf-8")
        board_text = (REFERENCES / "workflows/show-me-your-work.md").read_text(encoding="utf-8")
        setup_text = (REFERENCES / "review-loop/setup.md").read_text(encoding="utf-8")

        for doc_name, text in (
            ("gemini-tools.md", tools_text),
            ("review-loop.md", review_loop_text),
            ("show-me-your-work.md", board_text),
            ("setup.md", setup_text),
        ):
            with self.subTest(doc=doc_name):
                self.assertIn("get_review_loop_config", text)

        for snippet in (
            "### Cold-start board rehydration (sandbox recycle recovery)",
            "Never overwrite an existing, partial, malformed or unreadable `task.md`",
            "zero active subagents",
            "get_me",
            "schedules:list",
            "Never reconstruct configuration from chat history",
            "schedules:mark_completed",
        ):
            with self.subTest(snippet=snippet):
                self.assertIn(snippet, review_loop_text)

        self.assertIn("Cold-start board rehydration", board_text)
        self.assertIn("never calling `schedules:mark_completed`", board_text)

    def test_mounted_callback_continuation_and_20m_cadence_contract(self):
        review_loop_text = (REFERENCES / "playbooks/review-loop.md").read_text(encoding="utf-8")
        setup_text = (REFERENCES / "review-loop/setup.md").read_text(encoding="utf-8")

        self.assertIn("turn_budget - calls_used > 0", review_loop_text)
        self.assertIn("arrived mid-wave", review_loop_text)
        self.assertIn("free_seats == 0", review_loop_text)
        self.assertNotIn("Callbacks never dispatch", review_loop_text)

        self.assertIn("20 * * * *", setup_text)
        self.assertIn("40 * * * *", setup_text)
        self.assertIn("three gates for 20m", setup_text)

    def test_streaming_callback_harvest_and_refill_with_active_siblings_contract(self):
        review_loop_text = (REFERENCES / "playbooks/review-loop.md").read_text(encoding="utf-8")
        tools_text = (REFERENCES / "gemini-tools.md").read_text(encoding="utf-8")
        board_text = (REFERENCES / "workflows/show-me-your-work.md").read_text(encoding="utf-8")

        self.assertIn("Do not block completed workers behind unrelated active siblings", review_loop_text)
        self.assertIn("even while slower siblings remain `CONVERSATION_STATUS_ACTIVE`", review_loop_text)
        self.assertIn(
            "Never issue `ask_question` or a confirmation card while any sibling remains `CONVERSATION_STATUS_ACTIVE`",
            review_loop_text,
        )
        self.assertIn("If zero saved workers completed", review_loop_text)
        self.assertIn("WAITING_FOR_SUBAGENTS", review_loop_text)
        self.assertNotIn("This barrier applies only to callbacks", review_loop_text)

        self.assertIn("harvest and publish completed siblings on both scheduled runs and callbacks without waiting for slower active siblings", tools_text)
        self.assertIn("Both patrol callbacks and scheduled runs harvest completed attempts independently without waiting for slower active siblings", board_text)

    def test_pr_worker_repo_rules_probe_and_actionable_other_notes_contract(self):
        worker_text = (REFERENCES / "review-loop/worker.md").read_text(encoding="utf-8")
        interrogate_text = (REFERENCES / "workflows/interrogate.md").read_text(encoding="utf-8")
        publish_text = (REFERENCES / "review-loop/publish.md").read_text(encoding="utf-8")

        for doc_name, text in (
            ("worker.md", worker_text),
            ("interrogate.md", interrogate_text),
        ):
            with self.subTest(doc=doc_name):
                self.assertIn('["AGENTS.md", "CONTRIBUTING.md"]', text)
                self.assertIn(".agents/skills/", text)
                self.assertIn("explicitly lists", text)
                self.assertIn("Non-Goals", text)
                self.assertIn("dual-source state", text)
                self.assertIn("runner_id: 0", text)
                self.assertIn("status confirmations", text)

        self.assertIn("Paste these 5 concise rules", worker_text)
        self.assertIn("target_head_sha", worker_text)
        self.assertIn("only concrete, actionable non-hunk items", publish_text)
        self.assertIn("never pure status confirmations", publish_text)
        self.assertIn("unrelated CI runner notices", publish_text)

if __name__ == "__main__":
    unittest.main()
