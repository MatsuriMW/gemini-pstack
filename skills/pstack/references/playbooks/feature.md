# Feature Playbook

**You own the design. Plan, shape, verify, ship.**

## Steps

1. **Trace the affected subsystem.** Read the existing entry points, types, callers, and tests before proposing changes. Read `references/principles.md` (`Foundational Thinking`, `Model the Domain`, `Sequence Work into Verifiable Units`).
2. **Identify the contract.** Follow the existing design for a straightforward extension. Use `references/workflows/architect.md` for significant changes to public interfaces, state ownership or competing designs.
3. **Choose how to work.** Keep dependent edits together. For parallel work, agree on interfaces and give each write target one owner. Track outstanding handoffs per `references/workflows/show-me-your-work.md`.
4. **Implement in verifiable slices.** Keep changes cohesive, migrate affected callers and follow repository conventions. Use authorized LocalMCP patches or the available repository connector per `references/gemini-tools.md` Section 2.
5. **Verify the behavior.** Use the evidence rules in `references/gemini-tools.md` Section 2. Check affected callers and report any remaining gaps using the L4 disclosure in `SKILL.md`.
6. **Stress-test contested designs.** If the change has non-obvious concurrency, boundary, or blast-radius risk, run `references/workflows/interrogate.md` or `references/workflows/blast-radius.md` before opening the PR.
7. If PR delivery is in scope, follow `references/playbooks/opening-a-pr.md`.

## Reply Contract

Report the change, verification evidence and remaining risks. Explain design choices only when they affect the outcome.
