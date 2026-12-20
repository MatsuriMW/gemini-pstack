# No-Prose Workflow

Audit unstructured agent-facing prose in scope, replace mechanically enforceable rules with executable code, types, lints, or tests, and keep only surviving prose that proves its value under blinded ablation.

Scope defaults to the repository root, or to the directories and files the caller names. Read `references/principles.md` (`Encode Lessons in Structure`, `Subtract Before You Add`, `Prove It Works`) and `references/gemini-tools.md` Sections 1, 2, and 3 before starting.

## Step 1: Inventory and Classify

Enumerate every unstructured agent-facing file in scope from the local sandbox workspace or via GitHub MCP (traversing directory listings with `get_file_contents` from the scope root, plus repo-scoped `search_code` with `repo:<owner>/<repo>` when declared in `<available_deferred_tools>`; never treat uninspected paths as audited when discovery tools are unavailable), including `AGENTS.md`, `CLAUDE.md`, `skills/**`, and repository rule, architecture, or spec docs:

1. For multi-file audits, record each file's exact UTF-8 byte size and total bytes before and after edits.
2. Classify each individual claim (not just whole files) into exactly one bucket:
   - `restates-code`: restates code, types, package scripts, or rules an existing linter, validator, or test already enforces.
   - `mechanically-enforceable`: can be enforced by types, typed APIs, validators/lints whose error messages name the replacement, or automated tests.
   - `irreducible-judgment`: unencodable judgment call, operational/risk/security guardrail, or domain trade-off.

## Step 2: Enforce First and Delete Dead Prose

Apply `Encode Lessons in Structure` before ablating any prose:

1. Delete `restates-code` claims immediately.
2. Convert remaining `mechanically-enforceable` claims in scope into types, typed APIs, lints or validators whose error messages name the replacement, or unit tests. Verify each new check fails on a real violation with applicable `SKILL.md` evidence (L1/L2), then delete the replaced prose completely (never leave duplicate prose beside the check).
3. **Safety gate**: never delete an operational, runtime, or security rule based on a speculative sketch for code you did not inspect or edit. Keep operational, risk, and policy guardrails until real enforcing code exists and passes verification.
4. Shrink always-on root files (`AGENTS.md`, `CLAUDE.md`) to concise survivors that checks cannot catch. Keep task-specific judgment calls in on-demand skills or path-scoped references instead of moving them into always-on root files.

**Mutually exclusive exit vs. continue gate**:

- **Stop after Step 2** (recording Steps 3 and 4 as `- [x] <step> - n/a: <reason>` on `artifacts/planner/task.md`) when any of these holds:
  1. Zero non-guardrail prose survives Step 2 (still reporting before/after UTF-8 byte totals on multi-file audits);
  2. Reviewing a single short file whose only survivors are concise unencodable operational, risk, or policy guardrails (reply concisely without ablation or byte-count ceremony); or
  3. The caller explicitly asked for an audit/enforce-only pass without ablation (after pruning across multiple docs, if non-guardrail surviving prose remains, close with a brief next-step pointer to Step 3 instead of padding with an unrun plan). Note that standard invocations (`no-prose`, `/no-prose`, `agent prose audit`, `ablate instructions`) run the full workflow unless the caller explicitly limits scope to audit-only or skips ablation.
- **Otherwise, proceed to Step 3** for the remaining non-guardrail surviving prose.

## Step 3: Run a Blinded Ablation Eval on Surviving Prose

Executed only when Step 2 does not take the early exit. Follow `references/playbooks/eval.md` end to end (inheriting all its blinding, `run_id`, `eval-prereg`, `eval-pilot`, convergence-barrier, grading, and transcript-audit rules):

1. Pick 1 or 2 representative real tasks from the repository, each with deterministic behavioral probes first and an optional 3-to-6 criterion rubric only for dimensions no deterministic probe can grade.
2. Prepare the declared candidate-visible snapshots **before** preregistration. When self-auditing `pstack`, strip `references/workflows/no-prose.md`, `references/playbooks/eval.md`, and `references/workflows/reflect.md` along with every residual `references/` path, meta-eval clause, and bare trigger or description clause for those stripped workflows (such as `pstack eval`, `eval`, `ablation`, `pstack no-prose`, `no-prose`, `/no-prose`, `pstack reflect`, `reflect`, `/reflect`, `reflect on this run`, even when no `references/` path or meta-eval term appears) across the entire skill tree (including `SKILL.md` `description`, `## When to Use`, command quick-reference table, routing table, bottom workflow index, `references/playbooks/session-pickup.md`, and any sibling workflow/playbook), `README*.md`, and `tests/test_validate.py` (removing the stripped files' `assertIn` checks and decrementing `test_expected_file_inventory`'s total file, playbook, and workflow counts to match the sanitized tree), then confirm the sanitized baseline snapshot passes `python3 tools/validate.py` and the unit test suite before preregistering. Freeze those exact sanitized snapshots, their hashes/identifiers, and the prune rule in `artifacts/planner/decisions.tsv` (`phase="eval-prereg"`) before running any arm (for example, drop the larger text set unless its score beats the smaller set by the preregistered margin with zero deterministic probe regressions). Never modify candidate-visible snapshots after freezing `eval-prereg`.
3. Run `k >= 2` (or `k = 3` when variance matters) fresh isolated `invoke_subagent` replicates per condition (same model family, or `eval.md`'s single-session fallback when `invoke_subagent` is unavailable) on the frozen sanitized snapshots or project-shaped branches that differ only in the text under test:
   - **Condition A**: full sanitized current instructions and skills (after Step 2 enforcement).
   - **Condition B**: domain-only instructions.
   - **Condition C**: minimal root instructions only, with zero extra skills and zero extra docs.
4. Audit every run's real transcript via `conversations:read` (or persisted single-session raw logs per `eval.md` Step 6): distinguish files the candidate actually opened or read from files merely sitting in context, and flag any contamination (reading git history, sibling branches, installed copies of the skill under test, or live sessions).
5. Grade deterministically first:
   - **Subagent mode**: stage and test candidate patches under `/tmp/pstack-verify/<task-cell>-<sanitized-arm>-t<trial>/` per `eval.md` Step 5.1.
   - **Single-session fallback**: grade each arm directly inside `/tmp/pstack-<non-meta-project-slug>/`, write `artifacts/planner/eval-<task-cell>-<sanitized-arm>-t<trial>.log` plus its `phase="eval-arm"` pointer row, and delete that directory before running the next arm per `eval.md` Steps 2 and 5.1.
   - **Optional subjective judging**: only when preregistered subjective quality can change the decision (never overriding a deterministic tie or `no measurable difference`), freeze the planned `pair_id` list in `phase="eval-judge-pairs"` before dispatching judges, then run pairwise blinded comparisons across conditions (for example, `A vs B` and `B vs C`, plus `A vs C` if needed), dispatching two independent order-swapped read-only `invoke_subagent` judge sessions per pair with its own unique `pair_id` carried on both judge passes and its sealed `phase="eval-judge-map"` row (mapping `Output A`/`Output B` to that pair's two sealed arm labels) per `eval.md` Step 5.2. Step 4 unblinding requires recovering the latest complete `eval-judge-pairs` manifest and every expected `pair_id`'s latest complete `eval-judge-map` for that `run_id`, failing closed, discarding affected verdicts, and re-running under a fresh `pair_id` (with a complete superseding `eval-judge-pairs` row that restates all still-valid `pair_id`s) if any expected pair is missing.

## Step 4: Report, Prune by the Rule, and Encode Failures

Only after passing `eval.md` Step 7's fail-closed `eval-prereg` / `eval-judge-pairs` / `eval-judge-map` gates and per-pair unblinding:

1. Report the scorecard across Conditions A, B, and C with medians or `pass^k`, replicate spreads, deterministic probe pass rates, and exact UTF-8 byte sizes before and after.
2. List every doc and skill that was never opened, every leak or blinding defect found in transcripts or logs, and every case where extra text helped or hurt.
3. Delete every non-guardrail doc, rule, or skill that fails the pre-registered prune rule (never rationalize keeping prose that missed the bar, while continuing to honor Step 2.3's safety gate for unencoded operational, runtime, and security guardrails until real enforcing code exists and passes verification). Never call `skills:update_skill` inside the eval run itself; apply approved skill updates or repository PR deletions (`references/playbooks/opening-a-pr.md`) only as a separate post-eval step.
4. Convert every recurring failure mode observed across replicates into a test, type, validator, or lint instead of adding new prose.

## Delivery & Reply Contract

Apply `references/workflows/writing.md` and never expose raw `/working_dir/...` container paths.
