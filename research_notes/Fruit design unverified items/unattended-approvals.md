# Unattended Claude runs and MCP connector tool approvals ("Needs approval" / "Always allow")

Research date: 2026-11-30. GitHub issue content was read through WebFetch summaries, not raw pages, so check the quoted details against the issues before relying on them.

## 1. What do official docs say about permissions and connectors in scheduled tasks, routines and headless `claude -p`?

### Takeaway
Official docs say cloud scheduled tasks (formerly "routines") attach your claude.ai connectors and start in auto mode, where a classifier decides instead of a human. Docs say a run can still stop and wait for a human on ask rules or repeated blocks. Headless `claude -p` denies any call that needs approval. Org-level connector tool controls set to `ask` always prompt, and in a `-p` run with nobody to answer they are denied.

### Cited Findings
- Cloud scheduled tasks (formerly routines) are in research preview, and their behavior may change. Each task is a prompt, repos and a set of connectors. — [Claude Code docs: scheduled tasks](https://code.claude.com/docs/en/routines)
- All connected connectors are included by default on a new task. The docs say to remove the ones the task doesn't need, because "Claude can use an included connector during a run, including writes". — [same](https://code.claude.com/docs/en/routines)
- Connectors are the claude.ai integrations on your account. Locally added `claude mcp add` servers are not included unless you add them as a connector or commit a `.mcp.json`. — [same](https://code.claude.com/docs/en/routines)
- Permission prompts during a run: a new cloud session "begins in auto mode unless auto mode is unavailable", and a classifier allows or blocks actions that would otherwise wait for approval. — [same](https://code.claude.com/docs/en/routines)
- A run "still stops and waits for an answer" when an action matches an ask rule, or after repeated auto-mode blocks reach the thresholds. The prompt then waits in the run's session until someone answers it from the task's detail page. If auto mode is unavailable (org turned it off, or the model doesn't support it), the run keeps the mode it launched in. — [same](https://code.claude.com/docs/en/routines)
- The fired prompt "is therefore not live user input and can't act as approval or consent for actions during the run". — [same](https://code.claude.com/docs/en/routines)
- Run status "Succeeded" only means the session ended without a reported failure. "Missing connector tools" and blocked requests show in the transcript, not on the row. — [same](https://code.claude.com/docs/en/routines)
- `/schedule` can read a run's log and explain tool errors and permission denials (needs Claude Code v2.1.227 or later). — [same](https://code.claude.com/docs/en/routines)
- Headless `-p`: `--allowedTools` auto-approves listed tools. "In a Manual mode `claude -p` run, a call that needs approval is denied unless something approves it" (a `PermissionRequest` hook or `--permission-prompt-tool`). From v2.1.302, `-p` starts in Manual mode when nothing sets a mode. — [Headless docs](https://code.claude.com/docs/en/headless)
- `--permission-mode dontAsk` denies every call that would prompt. Calls covered by `--allowedTools` or `permissions.allow` still run. But `AskUserQuestion`, connector tools "your organization set to `ask`" and MCP tools marked `requiresUserInteraction` are denied even when an allow rule matches. — [Headless docs](https://code.claude.com/docs/en/headless)
- `--permission-prompts none` (v2.1.259 or later) is documented for scheduled jobs. Anything that would prompt is denied, Claude is told nobody can approve, and the run continues. Denials show as `permission_denied` messages and in `permission_denials`. The setting `permissions.denyInsteadOfPrompting` makes this persistent. — [Headless docs](https://code.claude.com/docs/en/headless)
- Org connector tool controls: a tool set to `ask` prompts on every call, even in `acceptEdits`, `auto` and `bypassPermissions`, and allow rules don't skip the prompt. In `dontAsk` mode, or a `-p` run with nothing to answer, "Claude Code denies the call instead". A tool set to `blocked` is filtered out before Claude sees it. — [MCP docs](https://code.claude.com/docs/en/mcp)
- In the desktop app's local and SSH sessions, the org `ask` setting "doesn't reach Claude Code", so ordinary permission rules apply. — [MCP docs](https://code.claude.com/docs/en/mcp)
- In cloud sessions the proxy authenticates to connectors using the authorization granted in claude.ai. No sign-in flow runs. — [MCP docs](https://code.claude.com/docs/en/mcp)
- Claude Desktop and Cowork scheduled tasks: for connector tools you can choose "Allow for all scheduled runs" (Cowork), "Always allow" (Code), or "Allow for 7 days", within your org's time limit. — [Claude Desktop scheduled tasks docs](https://claude.com/docs/third-party/claude-desktop/scheduled-tasks) (seen through a search snippet only, not fetched)
- Cowork help article: if a connector tool is set to "Always ask", "a scheduled task that uses it may wait for your answer or finish without the tool". — [Support: Schedule recurring tasks in Cowork](https://support.claude.com/en/articles/13854387-schedule-recurring-tasks-in-cowork)

### Inferences
- The docs and bug reports use the labels "ask" (org control), "Always ask" (Cowork article) and "Needs approval" (user-facing label, as I understand it). I did not find an official page that equates them. Treat "Needs approval" as an ask-type setting that does not run unattended.
- The docs never promise that claude.ai-chat "Always allow" carries over to a cloud scheduled run. They describe the cloud mechanism as auto mode plus attached connectors. They do not describe a per-tool grant.
- Per the documented `dontAsk` and `-p` behavior, an ask-type tool fails fast in headless runs. It does not hang.

### Gaps
- No official page found that explicitly says what a cloud routine does with a connector tool the user set to "Needs approval". Documented behavior is only "a prompt waits for someone" or, in the Cowork article, "may wait ... or finish without the tool".
- RemoteTrigger and the `schedule` skill: I did not check them for any permission field. The only evidence is that issue #61015 mentions an `mcp_connections[].permitted_tools` API field.
- I did not verify the self-hosted-environment "Permissions and tool approval" page.

## 2. Do claude.ai connectors attach to scheduled cloud runs, is "Always allow" honored, and what is the failure mode?

### Takeaway
Connectors do attach by design. In practice, since about 19-21 May 2026, many users report cloud runs failing every connector call with "MCP tool call requires approval". An Anthropic maintainer said it was fixed on 21 May, but users reported it persisting through at least August 2026. Failure modes seen are a fast error, a silent no-op, a hang, and tools missing from the registry. All are user reports, not documentation.

### Cited Findings
- Reported error: `Streamable HTTP error: Error POSTing to endpoint: MCP tool call requires approval`. It affected Gmail, Google Calendar, Microsoft 365, Notion, Slack, Todoist, Linear, Atlassian and custom connectors, starting about 19-21 May. Reporters said it worked before, and that the same connectors worked in claude.ai chat and in local sessions at the same time. — [Issue #61027](https://github.com/anthropics/claude-code/issues/61027) (opened 2026-05-21, closed as duplicate of #61015, locked about July 2026)
- Reporters of #61027 said the routine form banner said connectors run without asking. Attempts that did not help: `settings.json` allowlist, `CLAUDE_PERMISSION_MODE=bypassPermissions`, `permitted_tools` changes, reconnecting, manual `RemoteTrigger` runs. — [Issue #61027](https://github.com/anthropics/claude-code/issues/61027)
- A second failure mode in #61027: on one account, a Notion plus Gmail routine had zero `mcp__*` tools in its registry (ToolSearch found nothing). A Notion-only routine had the tools but blocked by approval. — [Issue #61027](https://github.com/anthropics/claude-code/issues/61027)
- Primary issue #61015, "Scheduled routines fail every MCP tool call ... (regression ~2026-05-20)". Closed as completed 2026-05-21. A maintainer (omid-ant) wrote "This issue should be addressed" and later "that issue should now be fixed as well". Users confirmed relief on May 21-22. Locked 2026-09-28. — [Issue #61015](https://github.com/anthropics/claude-code/issues/61015)
- After closure, #61015 users reported: Jul 6, triggers created after about May 19 never get the grant even when approved on a manual run. Jul 18, some sessions hang with no output even with tools set to "Always". Jul 23, silent no-op on Sentry with explicit `permitted_tools`. Aug 4 and Aug 12, per-call approval prompts and approvals not carried to later runs. One user said the same connectors worked headless in Cowork scheduled tasks. — [Issue #61015](https://github.com/anthropics/claude-code/issues/61015)
- Issue #56757, "MCP connector 'Always allow' ignored on individual Pro plan". Opened 2026-05-06. Closed as not planned 2026-05-09 by a bot (labeled `invalid`, "doesn't appear to be about Claude Code"). Locked 2026-07-10. Personal connectors re-prompted every call, and away from the keyboard the call timed out with `No approval received`. The reporter noted that error looks like an auth failure. A May 21 comment reports the same on Desktop Routines for Gmail, Calendar and Notion. No maintainer reply, fix or workaround. — [Issue #56757](https://github.com/anthropics/claude-code/issues/56757)
- Issue #47180 "Cowork scheduled tasks ignore 'Always allow' permissions". Opened 2026-04-13, still open (activity into November 2026), no maintainer response. Tasks re-prompt on every run and stall until a human clicks Allow. A task with an `approvedPermissions` array only gets the listed tools. Cloud task commenters report prompts for connector and WebFetch permissions, write-type MCP tools prompting while read-type calls on the same server did not, and `PROVENANCE_REQUIRED` for WebFetch. Three stalled tasks hit a limit and caused other scheduled tasks to be skipped. — [Issue #47180](https://github.com/anthropics/claude-code/issues/47180)

### Inferences
- "Always allow" in claude.ai chat or on an individual account is not a reliable grant for unattended cloud runs. The evidence is consistent across #56757, #61015 and #47180.
- Failure is mostly a fast error or silent no-op, but hangs are reported (#61015, #47180). A "Succeeded" run row proves nothing, because the docs say connector failures appear only in the transcript.
- A user comment says a write-type tool prompted while read-type calls on the same server did not (#47180). That is one commenter's report, but it fits read-only tools being the safest for unattended use.

### Gaps
- I did not read #61015's full comment list or the follow-up issues #61044, #61097, #61143, #58757. I could not confirm whether the post-fix failures were ever fixed. Their status is unknown after the 2026-09-28 lock.
- Issue content came through a summarizing fetch tool, not raw HTML. Dates and quotes should be spot-checked.
- No evidence found for the state of this bug in October-November 2026.
- Some #47180 claims came from an account describing itself as an AI agent, and no maintainer confirmed them. I have not relied on them.

## 3. Recommended configuration for a morning run that calls read-only connector tools and never prompts

### Takeaway
Use a read-only connector set with every tool you need set to "Always allow" (or, in Cowork, "Allow for all scheduled runs"), and block or remove the write tools. Add a headless or scripted fallback so a prompt can never hang the run. Do a manual "Run now" and read the transcript to prove it before trusting the schedule.

### Cited Findings
- Remove every connector the task does not need, because included connectors can write. — [Scheduled tasks docs](https://code.claude.com/docs/en/routines)
- For org-managed connectors, an admin can set tools to `blocked`, which hides them from Claude. A tool set to `ask` can never run unattended. — [MCP docs](https://code.claude.com/docs/en/mcp)
- Local headless variant: `claude -p "..." --allowedTools "mcp__<server>__<read_tool>" --permission-mode dontAsk --permission-prompts none` (flags documented, v2.1.259 or later for `--permission-prompts`). Unlisted calls are denied instead of hanging. — [Headless docs](https://code.claude.com/docs/en/headless)
- Reported workarounds from users: pre-approve with "Run now" before the first scheduled run (#47180). Recreate the trigger after the May fix (unconfirmed, #61015). Fall back to a non-MCP REST call, or run local cron against the same connector (#61015). Use Auto mode on a cloud task (one #47180 commenter said it ran unattended). Add a first step that fails loudly if tools are missing (#47180). — [#47180](https://github.com/anthropics/claude-code/issues/47180), [#61015](https://github.com/anthropics/claude-code/issues/61015)

### Inferences
- Recommended: (1) Attach only the connectors the morning run reads. (2) Set read-only tools to "Always allow" and write tools to "Blocked". Never rely on "Needs approval" for anything the run must call. (3) Put a preflight line in the prompt: list available tools, and if a needed `mcp__*` tool is missing or errors, write "CONNECTOR UNAVAILABLE" and stop. (4) Do a "Run now" and read the transcript, then check again after the first scheduled fire. A "Succeeded" status is not proof. (5) If cloud connectors stay flaky, use the local headless `claude -p` pattern above, or the vendor's REST API with a stored key.
- Because the docs list `ask` tools as denied in `-p` and the cloud runs use auto mode, the safe design assumption is that any tool needing approval will be skipped or error, never answered.

### Gaps
- I could not verify any of this against the user's actual account or plan. The behavior differs between individual, Team and Enterprise plans, and I found no confirmed current-status evidence for November 2026.
- I did not test a live scheduled run.
