"""Replay the delivery decisions packaged in the Gemini skill."""

import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1] / "skills/pstack/references/playbooks"
QUEUE = (ROOT / "autonomous-run.md").read_text(encoding="utf-8")
RULES = json.loads(re.search(r"```json\n(.*?)\n```", QUEUE, re.S).group(1))
GREEN = {"current_head", "verified", "ci_passed", "review_passed", "clean", "merge_authorized"}


def action(facts):
    return next(name for required, name in RULES["actions"] if set(required) <= facts)


class DeliveryTests(unittest.TestCase):
    def test_requests_do_not_imply_other_writes(self):
        router = (ROOT.parents[1] / "SKILL.md").read_text(encoding="utf-8")
        limits = json.loads(re.search(r"```json\n(.*?)\n```", router, re.S).group(1))
        for intent in ("explain", "status", "plan"):
            self.assertEqual(limits[intent], [], intent)
        self.assertEqual(set(limits["fix"]), {"edit"})
        self.assertEqual(set(limits["open_pr"]), {"push_branch", "open_pr"})
        self.assertEqual(set(limits["follow"]), {"monitor"})
        # Even the combination of all ordinary requests cannot authorize merge.
        facts = GREEN - {"merge_authorized"}
        for effects in limits.values():
            self.assertTrue({"merge", "mark_ready", "merge_authorized"}.isdisjoint(effects))
            self.assertNotEqual(action(facts | set(effects)), "merge")

    def test_ready_before_review_without_merge_permission(self):
        facts = {"draft", "ready_authorized", "pre_ready_passed"}
        self.assertEqual(action(facts), "mark_ready")
        self.assertEqual(action(facts - {"ready_authorized"} | GREEN), "hold_draft")
        self.assertEqual(action(facts - {"pre_ready_passed"}), "hold_draft")
        self.assertEqual(action({"current_head", "review_due"}), "request_review")

    def test_evidence_applies_per_claim_and_never_waives_ci(self):
        tools = (ROOT.parent / "gemini-tools.md").read_text(encoding="utf-8")
        proof = tools.split("### Verification evidence", 1)[1].split("###", 1)[0]
        sources = json.loads(re.search(r"```json\n(.*?)\n```", proof, re.S).group(1))

        def verified(records):
            return any(source in sources and set(sources[source]) <= facts
                       for source, facts in records)

        matches = {"same_artifact", "covers_claim", "completed"}
        for level, result in (("L1", "exit_zero"), ("L2", "exit_zero"), ("L3", "ci_success")):
            facts = matches | {result}
            self.assertTrue(verified([(level, facts)]))
            for missing in facts:
                self.assertFalse(verified([(level, facts - {missing})]), (level, missing))
        # A stale CI success cannot fill the gap in a partial sandbox reproduction.
        self.assertFalse(verified([
            ("L2", {"same_artifact", "completed", "exit_zero"}),
            ("L3", {"covers_claim", "completed", "ci_success"}),
        ]))
        self.assertFalse(verified([("L4", matches | {"exit_zero"})]))
        self.assertFalse(verified([]))
        self.assertEqual(action(GREEN - {"ci_passed"}), "wait")
        self.assertEqual(action(GREEN | {"verified_failure"}), "isolate")

    def test_merge_requires_every_gate(self):
        self.assertEqual(action(GREEN), "merge")
        self.assertEqual(action(GREEN - {"merge_authorized"}), "await_owner")
        for gate in GREEN:
            with self.subTest(missing=gate):
                self.assertNotEqual(action(GREEN - {gate}), "merge")
        self.assertEqual(action(GREEN | {"terminal"}), "reconcile")
        self.assertEqual(action(GREEN | {"blocked"}), "isolate")

    def test_fix_invalidates_old_checks_and_approval(self):
        failure = {"verified_failure", "fix_authorized", "budget_left"}
        self.assertEqual(action(failure | GREEN), "fix")
        for gate in ("budget_left", "fix_authorized"):
            self.assertEqual(action(failure - {gate}), "isolate")
        new_head = GREEN - {"review_passed", "ci_passed"}
        self.assertEqual(action(new_head | {"review_due"}), "request_review")
        self.assertEqual(action(new_head), "wait")
        self.assertEqual(action(new_head | {"ci_passed"}), "wait")

    def test_waits_do_not_prevent_an_independent_merge(self):
        items = [{"current_head"}, {"blocked"}, GREEN]
        self.assertEqual(RULES["max_in_flight"], 3)
        self.assertEqual([action(item) for item in items], ["wait", "isolate", "merge"])

    def test_relay_recovery_is_independent_of_publication(self):
        tools = (ROOT.parent / "gemini-tools.md").read_text(encoding="utf-8")
        relay = tools.split("### Retrying skipped delivery signals", 1)[1]
        rules = json.loads(re.search(r"```json\n(.*?)\n```", relay, re.S).group(1))

        def signal(*facts):
            return next(result for key, result in rules if key == "otherwise" or key in facts)

        idle = "verified_current_and_unique_idle_peer"
        self.assertEqual(signal(), "defer")
        self.assertEqual(signal(idle), "send_once")
        self.assertEqual(signal("peer_busy_or_quota_exhausted", idle), "defer")
        self.assertEqual(signal("ambiguous_send", idle), "reconcile_only")
        self.assertEqual(signal("obsolete_or_already_done", "ambiguous_send", idle), "retire")
        self.assertEqual({value for _, value in rules}, {"defer", "send_once", "retire", "reconcile_only"})

    def test_last_fix_waits_for_current_verdict(self):
        # No budget for another fix, but approval of the final head is still valid.
        self.assertEqual(action(GREEN - {"review_passed"}), "wait")
        self.assertEqual(action(GREEN | {"verified_failure", "fix_authorized"}), "isolate")
        self.assertEqual(action(GREEN), "merge")

    def test_queue_owns_retirement_and_signal_recovery(self):
        self.assertIn("return to its delivery pass", (ROOT / "babysit.md").read_text(encoding="utf-8"))
        self.assertIn("retry a skipped busy-peer knock", (ROOT / "opening-a-pr.md").read_text(encoding="utf-8"))
        self.assertIn("even without new publications", (ROOT.parent / "gemini-tools.md").read_text(encoding="utf-8"))
        self.assertNotIn("open the single next", QUEUE)
        self.assertIn("Unknown overlap is a dependency", QUEUE)
