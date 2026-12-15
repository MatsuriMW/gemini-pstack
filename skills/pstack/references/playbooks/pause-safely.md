# Pause Safely Playbook

Suspend mid-task work cleanly at an atomic boundary, persist a durable cloud checkpoint, and hand back a concrete resume-first-action so the next turn or session can continue via `references/playbooks/session-pickup.md` without redoing verified steps.

Read `references/principles.md` (`Make Operations Idempotent`, `Never Block on the Human`, `Guard the Context Window`, `Prove It Works`). For GitHub MCP operations below, follow `references/gemini-tools.md` Sections 1 and 2 (locate the matching `[GitHub MCP Server]` entry, copy its exact full runtime-scoped name verbatim, expand via `retriever:expand_tools` when deferred, and invoke by that same exact full name). For `conversations:*`, `schedules:*`, `manage_task`, `view_file`, and `write_to_file`, invoke their bare tool names directly (expanding deferred `schedules:list` via `retriever:expand_tools` when needed) per `references/gemini-tools.md` Sections 3 through 5.

## Trigger Gate: Explicit Pause Only

Run this playbook **only** when the user explicitly asks to pause, stop, wrap up, or checkpoint mid-task (`pause`, `stop here`, `wrap up`, `checkpoint`). Never trigger it automatically on continuation prompts (`keep going`, `continue`, overnight runs) or scheduled wakeups.

## Step 1: Reach an Atomic Boundary and Check Active Async Work

1. **Finish or back out of the current atomic step**: if the active edit or check is nearly done and self-contained, finish and verify it cleanly; otherwise back out half-written edits and remove throwaway `/tmp/pstack-*` scratch directories so no broken state is left behind.
2. **Never execute irreversible external writes during pause**: do not merge PRs, delete branches, close issues, send emails, or retire active schedules (schedule retirement requires all four fail-closed preconditions in Step 2.3).
3. **Audit active background tasks and subagents**:
   - Inspect running background sandbox commands via `manage_task(Action="list")` and stop any safe-to-cancel task via `manage_task(Action="kill", TaskId="<id>")` per `references/gemini-tools.md` Section 4 (if `manage_task` is unavailable in the runtime, record the running command on `artifacts/planner/task.md`; never invoke tools during an `<Automated subagent execution update>` while sibling subagents remain `CONVERSATION_STATUS_ACTIVE`).
   - Check spawned subagents via `conversations:list(only_return_subagents=true, statuses=["CONVERSATION_STATUS_ACTIVE"], page_size=100)`. Never emit `ask_question` or write-confirmation cards while sibling subagents remain `CONVERSATION_STATUS_ACTIVE`. Because spawned subagents cannot be forcibly terminated by `conversations:*`, record every still-active subagent's role and status on `artifacts/planner/task.md` so the resuming turn can collect them via `conversations:read` once finished.

## Step 2: Persist a Durable Cloud Checkpoint

Because `/working_dir/<conversation_id>/artifacts/planner/` is isolated per session (`references/gemini-tools.md` Section 3), persist state to both the session board and, when resuming in a new session is expected, a remote durable store (never rely solely on `/tmp/` scratch files):

1. **Update the session board and decision log**: reconcile `artifacts/planner/task.md` (`references/workflows/show-me-your-work.md`) so verified completed items stay `- [x]`, the paused slice is marked `- [/]` with its exact stop point and next check, and unstarted slices stay `- [ ]`. Append one `phase="pause"` row to `artifacts/planner/decisions.tsv` using the safe append helper in `references/workflows/show-me-your-work.md`, citing the verified commit SHA, branch, or PR pointer.
2. **Preserve clean work on a remote feature branch when needed**: if zero subagents remain `CONVERSATION_STATUS_ACTIVE` and clean, verified file changes exist only in the sandbox, push a `wip:` commit to an isolated feature branch via the expanded GitHub MCP `create_branch` and `push_files` operations (never push to `main`, never force-push, and never emit external write confirmations while sibling subagents are active). If a feature branch or PR already holds the latest verified commit, record its exact 40-char `head` SHA instead of pushing redundant commits.
3. **Check active schedules without mutating them silently**: if the session registered an active watcher via `schedules:*`, inspect it via `schedules:list` (when deferred, expand via `retriever:expand_tools`) and note its status on `artifacts/planner/task.md`. Never retire a schedule automatically during pause; call `schedules:mark_completed` only when the user explicitly requests stopping it, zero subagents are active, and **all four fail-closed retirement preconditions** in `references/workflows/show-me-your-work.md` Step 4 hold (zero unfinished `- [ ]` or `- [/]` targets, every named target verified terminal `- [x]` without `n/a:`, current session ID confirmed from `/working_dir/<conversation_id>` or a single `conversations:list(channels=["GEMINI_APP"], statuses=["CONVERSATION_STATUS_ACTIVE"])` entry, and `schedules:list` uniquely matching both `channel_identifier.channel_conversation_id` and the recorded schedule `title`). If unfinished targets remain or the session ID cannot be confirmed, fail closed and keep the schedule active.

## Step 3: Hand Off Resume-First-Action (Not a Final Report)

Deliver a concise pause handoff using `references/workflows/writing.md` (never write a final completion report, never claim unfinished steps are done, and never expose raw `/working_dir/...` container paths):

1. **Completed & verified**: bullet list of verified `- [x]` items with commit SHAs or PR links.
2. **Paused at**: the exact unfinished slice, why it stopped, and any active subagents or schedules still running.
3. **Durable checkpoint**: branch name and `head` SHA (or PR link), confirming `artifacts/planner/task.md` and `decisions.tsv` are updated.
4. **Resume-first-action**: the single concrete first step, verification command, or playbook section to execute when resuming via `references/playbooks/session-pickup.md`.
