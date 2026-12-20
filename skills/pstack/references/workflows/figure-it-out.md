# Figure It Out Workflow

When a large migration, cross-cutting initiative, or open-ended engineering goal fits no narrow playbook, design an auditable custom workflow first.

## Phase A: Frame

Read `references/principles.md` first. Do not touch production files until you establish:

- **Falsifiable Done Predicate**: concrete check that proves completion (`Prove It Works`).
- **Quantified Scope & Blockers**: file/module counts, dependencies, and runtime constraints discovered from initial code reads.
- **Calibrated Rigor**: irreversible or wide-blast-radius doors get upfront `references/workflows/architect.md` + `references/workflows/blast-radius.md` gates; reversible local steps stay lightweight (`Laziness Protocol`).

For durable tasks record phases per `references/workflows/show-me-your-work.md`. On multi-hour or multi-PR efforts, pause once to confirm framing if product scope is open; otherwise proceed (`Never Block on the Human`).

## Phase B: Design the Sequence

- **Sequence riskiest unknowns first**, and land scaffolding + baseline verification harnesses before feature edits (`Foundational Thinking`, `Sequence Work into Verifiable Units`).
- Capture pre-change baselines so every check compares `before vs after`.
- Fan out via `invoke_subagent` only across clean read-only seams; serialize shared writes (`Separate Before Serializing Shared State`).

## Phase C: Scientific Hypothesis Loop

Treat each unit as a controlled step: state hypothesis -> make minimal edit -> run predicate check on the real artifact -> keep on pass, revert on regression. Verdict every step strictly as `VERIFIED`, `NOT VERIFIED`, or `INCONCLUSIVE` (`INCONCLUSIVE` is never a pass). Log each milestone and pivot immediately to `artifacts/planner/decisions.tsv` per `references/workflows/show-me-your-work.md`.

## Phase D: Final Verification & Structural Encoding

Verify the integrated result against Phase A's end-to-end done predicate. Encode any recurring pitfall discovered during the run into a validator script, type guard, or regression test (`Encode Lessons in Structure`).

## Reply Contract

Summarize the custom phases executed, verification tier and predicate results, key pivots from the decision trail, and any remaining open items.
