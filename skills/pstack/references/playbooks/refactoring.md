# Refactoring Playbook

**You own the behavior contract. Structure changes; observable behavior does not.**

Distinct from `references/playbooks/feature.md` (adds behavior) and `references/playbooks/bug-fix.md` (changes broken behavior). If cleanup uncovers a real bug or missing feature, split it out instead of smuggling behavior changes inside a refactor. Route sprawling cross-repo restructures to `references/workflows/figure-it-out.md`.

Read `references/principles.md` (`Subtract Before You Add`, `Model the Domain`, `Redesign from First Principles`, `Laziness Protocol`, `Migrate Callers Then Delete Legacy APIs`, `Minimize Reader Load`, `Prove It Works`, `Sequence Work into Verifiable Units`).

## Steps

1. **Pin observable behavior first.** Before moving code, capture current behavior with characterization tests, golden input/output snapshots, or an equivalence script in an active LocalMCP checkout (`references/gemini-tools.md` Section 2) or `/tmp/pstack-verify/`. Typecheck and lint alone are not a behavior pin.
2. **Name the missing domain structure.** Identify which branches or synchronized flags disappear once modeled cleanly. Keep boring local code untouched when its shape is already clear.
3. **Name the target shape.** If the reshape changes ownership or poses a meaningful design choice, run `references/workflows/architect.md` first.
4. **Subtract before adding.** Delete dead code, collapse single-caller pass-through wrappers, and drop redundant internal guards before introducing the new structure. Revert speculative cleanups that do not earn their diff.
5. **Move in behavior-preserving steps and finish internal migrations.** Keep the behavior pin green at each step. Migrate all internal callers and delete the old internal API in the same wave (no lingering compatibility shims). Search string literals, configs, and docs so renames leave zero orphan references.
6. **Prove equivalence on the real artifact.** Run old-vs-new output comparison or the pinned test suite (`old output == new output`).
7. **Check reader-load delta.** Verify that a new reader now traces fewer layers and less mutable state (`Minimize Reader Load`). If reader load grew or stayed flat, revert.
8. **Order commits (subtraction -> reshape -> caller cleanup) and run `references/playbooks/opening-a-pr.md`** when delivering a PR.

## Reply Contract

State the structural change, the behavior pin used, verbatim equivalence proof, reader-load reduction, and confirmation that zero observable behavior changed.
