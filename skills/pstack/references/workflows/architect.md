# Architect Workflow

Use for explicit design requests, consequential choices about public interfaces, state ownership or migrations, and changes with competing trade-offs. Routine edits can follow established patterns.

Trace callers, invariants, failure behavior and the owner of each state transition. Sketch the smallest design that preserves them. Include types or signatures when they clarify the contract. Follow the project's structure and keep transport limits in `references/gemini-tools.md` separate from design decisions.

Compare only credible alternatives. Focus on what would change the decision, such as compatibility, retry safety or migration cost. If a measurement can resolve uncertainty, use `references/playbooks/prototype.md` within the authorized scope.

Explain the chosen design and how to verify it. For design-only requests stop before implementation.
