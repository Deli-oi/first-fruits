# How Claude consumes MCP server instructions and tool annotations, and where per-connector text belongs

Research date: 2026-11-30. All docs were fetched live on that date. Current Claude Code docs mention versions up to about v2.1.296.

## Does Claude Code use server `instructions`? Limits?

### Takeaway
Yes. Claude Code loads server instructions at session start, and with tool search (the default) the tool names and instructions are all that load upfront. They are truncated at 4,096 characters per server (2,048 before v2.1.296). That limit makes instructions a good place for short routing text and a poor place for long formatting rules.

### Cited Findings
- The MCP spec defines `InitializeResult.instructions` as "Instructions describing how to use the server and its features... a 'hint' to the model. For example, this information MAY be added to the system prompt." So whether and how it is used is client-defined. — [MCP schema 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/schema)
- "Only tool names and server instructions load at session start", so instructions are the one server-authored text always in context under tool search. — [Claude Code MCP docs](https://code.claude.com/docs/en/mcp)
- Claude Code guidance for server authors: instructions "help Claude understand when to search for your tools, similar to how skills work". They should explain the category of tasks, when to search for the tools, and key capabilities. — [Claude Code MCP docs](https://code.claude.com/docs/en/mcp)
- Truncation: server instructions and the description of an upfront-loaded tool are cut at 4,096 characters, and Claude sees only the text before the cut. A tool description loaded via tool search is cut at 16,384. "Before v2.1.296, the shorter limit was 2,048 characters." Docs say to put critical details first. — [Claude Code MCP docs](https://code.claude.com/docs/en/mcp)
- The env var `CLAUDE_CODE_MAX_MCP_DESCRIPTION_LENGTH` (v2.1.280 or later) overrides both limits. Some Anthropic-hosted servers at api.anthropic.com are exempt and arrive in full. — [Claude Code MCP docs](https://code.claude.com/docs/en/mcp)
- Older user reports, now superseded by the 4,096 limit:
  - A 2KB cap on instructions and tool descriptions was undocumented at first (issue titled "[DOCS] MCP docs do not mention the 2KB cap...", reported fixed).
  - With several servers, a combined-instructions truncation was reported.
  - A log line "Server instructions truncated from 9029 to 2048 chars" appears when trimming happens, while tool-description truncation leaves no log.
  - These come from search-result summaries of claudeissues.com mirrors of GitHub issues. I could not fetch the pages (DNS failure), so treat the details as unverified. — [issue 39106](https://claudeissues.com/issue/39106-docs-mcp-docs-do-not-mention-the-2kb-cap-on-tool-descriptions-and-server-instruc), [43474](https://claudeissues.com/issue/43474-mcp-server-instructions-are-silently-truncated-when-multiple-servers-are-configu), [81268](https://claudeissues.com/issue/81268-mcp-truncation-at-2048-chars-is-invisible-tool-description-leaves-no-log-mcp-sho)
- The API MCP connector docs (beta header `mcp-client-2026-09-15`) describe tool calling only. They cover `mcp_servers` plus an `mcp_toolset` entry with allowlist, denylist and per-tool configuration. Resources and prompts are not supported there; the docs point to client-side SDK helpers for local servers, prompts and resources. I did not see server `instructions` mentioned. — [MCP connector docs](https://platform.claude.com/docs/en/agents-and-tools/mcp-connector)

### Inferences
- A user-written per-connector instruction cannot rely on the server's `instructions` field. Users don't control third-party servers, and the text is capped.
- Under the API connector, the caller's own system prompt is the only place for formatting rules, because instructions, resources and prompts are not documented as consumed there.

### Gaps
- Whether claude.ai and Claude Desktop inject server `instructions` into the model context: no primary source found.
- Whether the API connector ignores `instructions`: the docs I fetched are silent, so this is absence of evidence only.

## Do annotations change permission prompts or auto-approval?

### Takeaway
In Claude Code, I found no documentation that annotations affect permission prompts or auto-approval. The docs use `readOnlyHint` for parallel execution and `idempotentHint` for retrying a pending call after a dropped connection. For claude.ai, Anthropic's directory docs say Claude "can use" the hints to decide on confirmation, but the exact behavior is undocumented.

### Cited Findings
- Claude Code docs: `readOnlyHint` means the tool "changes nothing. Claude Code also runs the tool's calls in parallel with other read-only calls." `idempotentHint` lets Claude Code repeat a call that was pending when a connection closed, once, for HTTP servers and claude.ai connectors. — [Claude Code MCP docs](https://code.claude.com/docs/en/mcp)
- Claude Code also reads its own `_meta` keys, such as `anthropic/requiresUserInteraction`, which withholds one-tap approval in Remote Control and Agent SDK apps. — [Claude Code MCP docs](https://code.claude.com/docs/en/mcp)
- A feature request (#30142, opened 2026-03-02) asked for read-only MCP tools to be auto-allowed. The author said there is "no way to express this today" and keeps 80+ per-tool allowlist entries. It was closed as "not planned" by the stale bot on 2026-03-30 with no maintainer reply. — [anthropics/claude-code#30142](https://github.com/anthropics/claude-code/issues/30142)
- Other issues in the same area:
  - #87452, "Permission engine should process MCP ToolAnnotations hints", says Claude Code treats MCP calls uniformly and only recognizes its Anthropic-specific `_meta` fields.
  - #90058 asks that plan mode admit a tool that is both `readOnlyHint` and allow-listed.
  - Both are known only from search-result summaries, since the claudeissues.com mirror was unreachable, and their dates are unknown. — [87452](https://claudeissues.com/issue/87452-feature-permission-engine-should-process-mcp-toolannotations-hints-readonlyhint), [90058](https://claudeissues.com/issue/90058-plan-mode-admit-an-mcp-tool-that-declares-readonlyhint-and-is-allow-listed)
- Anthropic's connector directory checklist requires every tool to have a `title` plus `readOnlyHint: true` or `destructiveHint: true`. Quote: "Claude can use these hints to decide when to ask the user for confirmation. Read-only tools can run without per-call confirmation, and destructive tools can require it. Whether they do can depend on the user's settings, the organization's settings, and the conversation's permission setting." The language is hedged ("can"). Tool names must be 64 characters or fewer, and descriptions must not tell Claude how to behave, which is a prompt-injection rejection criterion. — [Connector pre-submission checklist](https://claude.com/docs/connectors/building/review-criteria)
- MCP spec position: all four hints (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`) are hints. Omitted values default to the worst case (non-read-only, destructive, open-world). Clients "must treat them as untrusted unless they come from a trusted server". No client surfaces annotations in approval prompts. — [MCP blog, 2026-03-16](https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/)
- I found no source describing how `openWorldHint` or `destructiveHint` is consumed by any Claude product, beyond the directory checklist.

### Inferences
- Setting annotations is still worthwhile. Directory submission needs them, and claude.ai may use them. But do not assume a read-only hint removes prompts in Claude Code. Allow rules like `mcp__server__tool` or `mcp__server` are the documented route.

### Gaps
- The exact claude.ai and Desktop confirmation behavior per annotation: undocumented in what I found.
- Behavior of annotations in the API MCP connector: not documented in what I fetched.
- Claude Code auto mode (a classifier) may weigh annotations: no source found.

## Can a skill reference connector tools, and is that the recommended way to attach instructions?

### Takeaway
A local skill can pre-approve MCP tools through `allowed-tools` using full `mcp__server__tool` names, and skills are Anthropic's own analogy for server instructions. I found no doc that calls a skill the recommended way to attach per-connector usage text. The best-documented newer mechanism is a skill shipped by the server itself ("Skills over MCP").

### Cited Findings
- The Claude Code docs say to use the full name `mcp__<server>__<tool>` (plugin servers use `mcp__plugin_<plugin>_<server>__<tool>`) in "permission rules, a skill's `allowed-tools` list, a subagent's `tools` field, or a hook matcher". — [Claude Code MCP docs](https://code.claude.com/docs/en/mcp)
- `allowed-tools` "grants permission for the listed tools during the turn that invokes the skill... does not restrict which tools are available". — [Claude Code skills docs](https://code.claude.com/docs/en/skills)
- Skill loading:
  - Only descriptions sit in context. The description plus `when_to_use` is capped at 1,536 characters in the listing.
  - The body loads on invocation, and `SKILL.md` should stay under 500 lines.
  - After compaction, the most recent invocation of each skill is re-attached, keeping the first 5,000 tokens each, within a shared 25,000-token budget.
  — [Claude Code skills docs](https://code.claude.com/docs/en/skills)
- MCP servers can supply skills (Claude Code v2.1.331 or later), with supporting files read as MCP resources.
  - Frontmatter such as `allowed-tools` is ignored for these skills, and they get no tool grant.
  - Limits: up to 100 skills per server, 100 KB per text file and 400 KB per skill.
  - Anthropic scans skills only from some connectors, and Team and Enterprise plans must switch the feature on.
  - Skills from claude.ai connectors load only with a claude.ai `/login`, not with an API key or Console login.
  - A model of Sonnet 5, Opus 4.8, Haiku 5.5 or later is required.
  — [Claude Code MCP docs](https://code.claude.com/docs/en/mcp), [skills docs](https://code.claude.com/docs/en/skills)
- The tool-search docs compare server instructions to skills ("similar to how skills work"), not to a replacement for them. — [Claude Code MCP docs](https://code.claude.com/docs/en/mcp)

### Inferences
- For a per-connector, user-owned formatting rule, a skill named after the connector is a reasonable fit:
  - Its short description acts as the trigger and its body holds the rules.
  - `allowed-tools` can pre-approve the read tools.
  - Cost is low because the body loads only when invoked.
  - Whether a skill is the best option for the user's case is my judgment, not a documented recommendation.
- The risk is that a skill only helps if Claude invokes it, whereas CLAUDE.md is always loaded.

### Gaps
- Whether claude.ai (web) and Desktop chat let a user skill steer a connector's output: not researched in primary sources beyond the Claude Code docs.
- No doc explicitly says "attach usage instructions to a connector via a skill".

## How do MCP prompts, resources, CLAUDE.md and skills compare in Claude Code for per-connector formatting?

### Takeaway
Each is a different trigger. Server `instructions` are always loaded but small and server-controlled. Skills load on demand. MCP prompts are user-invoked slash commands only. Resources are user-referenced by @ mention. CLAUDE.md was not re-fetched here.

### Cited Findings
- Prompts: Claude Code lists each MCP prompt as `/servername:promptname (MCP)`, and `/mcp__servername__promptname` also runs it. They are run by the user, not auto-injected. — [Claude Code MCP docs](https://code.claude.com/docs/en/mcp)
- Resources: referenced with @ mentions and fuzzy-searchable. With `claude -p`, a mention stays plain text. — [Claude Code MCP docs](https://code.claude.com/docs/en/mcp)
- A server can mark tools `alwaysLoad` so they load upfront. A user can force deferral per server with `"alwaysLoad": false`. — [Claude Code MCP docs](https://code.claude.com/docs/en/mcp)
- Unlike CLAUDE.md, "a skill's body loads only when it's used". — [Claude Code skills docs](https://code.claude.com/docs/en/skills)

### Inferences
- A short rule can go in CLAUDE.md for always-on behavior, in the server `instructions` if you control the server and stay under 4,096 characters, and in a skill for longer, on-demand rules.
- Prompts and resources are the weakest for automatic formatting, since a human must invoke them.

### Gaps
- CLAUDE.md size limits and its exact per-connector behavior: not fetched in this pass.
- How claude.ai and Desktop treat prompts and resources from a connector: not found.
- Per-connector text fields in the claude.ai UI (custom instructions per connector): not found in any source.
