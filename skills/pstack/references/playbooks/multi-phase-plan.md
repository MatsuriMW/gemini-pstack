# Multi-Phase Plan Playbook

**You own the plan, not the implementation. The deliverable is an auditable PR-by-PR checklist.**

Do not write production code during this playbook. Execution begins only after the user approves the plan.

## Steps

1. **Choose the right scale.** When one change suffices, give a short plan and a way to verify it, then stop. Reserve the full checklist for work with meaningful dependencies or staging needs.
2. **Settle empirical unknowns first.** Run throwaway checks via `references/playbooks/prototype.md` for technical questions an experiment can answer. Use `ask_question` only for product/scope choices no run can settle.
3. **Author the plan artifact.** Deliver in the format appropriate to the request (inline Markdown, saved `.md` file, or Google Doc). Open with:
   - Overall target outcome and non-goals
   - Ordered PR list (`PR 1`, `PR 2`, ...) and explicit dependency graph (which PRs branch independently from trunk, which stack on prior PRs, and exact file ownership per PR so concurrent work does not collide)
4. **Define self-proving PR sections (`Sequence Work into Verifiable Units`).** Give every PR section explicit checkboxes for:
   - Dependencies (`trunk` or prior PR IDs)
   - Touched files/modules
   - Single cohesive change delivered
   - Observable outcome
   - Verification gates: unit/slice gate, live/integration gate with a concrete pass predicate, and performance gate (metric, baseline, failure threshold) when latency/memory/throughput is in scope
   - Human review gate (flag any PR that alters user-facing interaction, public API, or persistent schema)
5. **Stop and hand back for approval.** Highlight review-gated PRs and any assumptions still unproven at runtime.
