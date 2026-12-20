# Bug Fix & Test-First (`tdd`) Playbook

**Be scientific. Every shipped line must trace to runtime or trace evidence.**

Speculative guards ("belt-and-suspenders that might help") are hypotheses, not fixes, and do not ship. Read `references/principles.md` (`Fix Root Causes`, `Laziness Protocol`, `Prove It Works`, `Test Behavior, Not Implementation`, `Sequence Work into Verifiable Units`).

## Steps

1. **Reproduce the failure.** Build the smallest executable reproduction directly in an active LocalMCP checkout (`references/gemini-tools.md` Section 2) or in `/tmp/pstack-verify/`. If full integration setup is impractical in the cloud sandbox, extract the pure target module/function and synthesize the exact input that triggers the bug. Ask the user to reproduce only after exhausting sandbox and MCP inspection, stating the exact blocker.
2. **Find the first wrong state transition.** Follow the evidence. A stack trace or focused test can isolate the defect directly. Use history or bisection when it narrows an uncertain regression. Revisit assumptions after repeated failed fixes.
3. **Keep the fix local.** Distinguish valid input from a producer violating its contract. Fix the cause and check related callers. Use `references/workflows/architect.md` if the fix changes a public contract or ownership of shared state. Separate unrelated cleanup.
4. **Lock down with a failing-first check.** When the codebase has a cheap, focused unit/regression test path, write the failing test first and confirm it fails for the expected reason before applying the fix (`Test Behavior, Not Implementation`). Skip adding a permanent test if it would require brittle mock-heavy scaffolding; use the standalone sandbox repro script instead.
5. **Apply the smallest fix and rerun verification.** Confirm the reproduction fails before the fix and passes after it on the same verification tier, and check nearby callers for regressions.
6. **Run `references/playbooks/opening-a-pr.md`** when delivering to GitHub (ordering the regression test cleanly alongside or ahead of the fix).

## Standalone Test-First Mode (`pstack tdd` / `/tdd`)

When the user explicitly invokes `pstack tdd` or `/tdd` (for a bug fix, regression check, or focused behavior slice with a clear test path), enforce the red-green loop before touching production logic:

1. **Pick the narrowest real test target**: reuse the closest existing unit, component, or regression test suite. Prefer no permanent new test over a bad test (never build mock-heavy mirrors that test mocks rather than real modules, encode private implementation details, or churn unrelated fixtures; when a permanent test is impractical, use a targeted executable check in `/tmp/pstack-verify/` and state why).
2. **Run failing-before first**: write the minimal test asserting intended public observable behavior and execute it **before** editing production code. Verify it fails for the exact expected reason (if it passes prematurely or fails on a setup typo, fix the test first).
3. **Make the smallest production change to turn green**: never weaken existing assertions just to match broken code. Rerun the new test and nearby checks until green.

## Reply Contract

Report what broke (or the behavior locked down in `tdd` mode), the exact root cause (`file:line`), the minimal production change, and verbatim **failing-before** and **passing-after** test or executable-check output (explicitly stating why if failing-before required a standalone repro script rather than a permanent test).
