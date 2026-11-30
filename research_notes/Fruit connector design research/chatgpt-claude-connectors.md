# ChatGPT apps/connectors vs Claude connectors: packaging, authorization, customization

Research date: 2026-11-30. Most official pages carry no publication date (only "Updated this week/2 hours ago"), so treat all of them as "current as of fetch, 2026-11-30". OpenAI help-center menu names (Apps vs Plugins) are in flux; re-check before relying on exact steps.

## 1. How does a user add a connector (directory, custom by URL, OAuth), and what is the descriptor?

### Takeaway
Both products take a public HTTPS remote MCP URL. Claude allows this on every plan including Free (1 custom connector). ChatGPT's full custom MCP (read and write) is limited to Business/Enterprise/Edu, and Pro is read/fetch-only. The "manifest" is the MCP server itself (tool names, descriptions, schemas, annotations, optional server `instructions`). There is no separate user-edited manifest.

### Cited Findings
**Claude**
- Directory path: open the Connectors Directory from the "+" menu or Customize > Connectors, review the description, Connect/Install, authenticate. On Team/Enterprise an Owner must enable it first, and each person then authenticates individually. Enterprise-managed auth is beta. — [Claude help: use connectors](https://support.claude.com/en/articles/11176164)
- Custom by URL works on Free, Pro, Max, Ultra, Team and Enterprise. Free is limited to one custom connector. Path: Customize > Connectors > Add > Add custom connector > name + remote MCP URL (e.g. `https://mcp.example.com/mcp`) > auth settings > Add > Connect. On Team/Enterprise an Owner adds it under Organization settings > Connectors > Add > Custom, and members connect with their own accounts. — [Claude docs: add a connector not in the directory](https://claude.com/docs/connectors/custom/add-unlisted)
- Auth options: "Sign in now", "Sign in when needed", or "No sign-in" (with an API key in Request headers). OAuth client options: Claude's published identity (Client ID Metadata Document, recommended), automatic Dynamic Client Registration, or your own client ID. The callback URL is `https://claude.ai/api/mcp/auth_callback`. — [same page](https://claude.com/docs/connectors/custom/add-unlisted)
- Request headers (beta, limited orgs): up to 4 headers, stored and hidden after save. Anthropic must approve custom header names. `Authorization` can't be set on an OAuth connection. Marking a header Required makes the connection fail if it has no value. — [same page](https://claude.com/docs/connectors/custom/add-unlisted)
- Auth settings and URL can't be edited after adding. You must remove and re-add the connector. A URL ending in `/sse` selects legacy SSE transport; otherwise streamable HTTP. — [same page](https://claude.com/docs/connectors/custom/add-unlisted)
- Local alternative: a desktop extension (.mcpb bundle) in Claude Desktop under Settings > Extensions. — [same page](https://claude.com/docs/connectors/custom/add-unlisted)
- Connector toggled per conversation via the "+" menu. Tool access defaults to Auto, and "On demand" is suggested with 10+ connectors. — [Claude help](https://support.claude.com/en/articles/11176164)

**ChatGPT**
- Current flow (Business/Enterprise/Edu, web only): Plugins > "+" > Add custom MCP server > name + optional description > public HTTPS URL or "Secure MCP Tunnel" > configure auth > acknowledge risk > "Create as a plugin" > review discovered tools. Developer Mode not required in this flow. Legacy flow: Settings > Apps > Create, endpoint + metadata + auth method + "Scan Tools", app is a draft until published. — [OpenAI help: developer mode and MCP apps](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt)
- Who can create: Business, admins/owners only. Enterprise/Edu, RBAC permission "Create plugins with MCPs", but only admins/owners publish. Pro: Apps SDK and custom MCP connections with read/fetch permissions only; full MCP currently limited to Business/Enterprise/Edu. — [same page](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt)
- Remote servers only; local/private ones need Secure MCP Tunnel. Tool lists can be refreshed without recreating the app, but non-backward-compatible changes need admin refresh. Search/fetch tools are no longer required. — [same page](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt)
- OAuth: provider should advertise `offline_access` in discovery metadata so refresh tokens are issued. Otherwise users re-authenticate. — [same page](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt)
- Apps are selected per message by @mention. — [same page](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt)

**Descriptor (what the model sees)**
- ChatGPT/Apps SDK: each tool has action-oriented name, title, description ("Use this when the user wants to..."), input schema, optional output schema, annotations. Annotations: `readOnlyHint` (true only if the tool cannot change state), `destructiveHint`, `openWorldHint`. These guide confirmation behavior and do not replace server-side authorization. Server-level `instructions` are returned at MCP initialization and used with tool metadata for cross-tool guidance (call order). Keep key details in the first 512 characters. Results: `structuredContent` (model-visible), `content`, `_meta` (hidden from the model). — [Apps SDK: build MCP server](https://developers.openai.com/apps-sdk/build/mcp-server)
- Claude: no separate manifest. It reads the MCP server's tools, and the server's docs describe building via MCP. I did not fetch the Claude build docs for annotation or instructions-field handling. — [Claude docs index](https://claude.com/docs/connectors/custom/add-unlisted)

### Inferences
- For a single user, the same remote MCP server (with good tool descriptions and annotations) can serve both products. Claude is the lower-friction target for a personal custom connector, because ChatGPT write-capable custom MCP needs a Business-class workspace.
- Tool descriptions and server `instructions` are the only built-in "how to use this" text the model sees from the connector side.

### Gaps
- Exact ChatGPT Plus/Pro UI path for read-only custom connectors in late 2026 (help page now describes Business/Enterprise/Edu Plugins flow). Earlier search snippets said Pro gets read-only via Developer Mode, unverified in the fetched page.
- Whether Claude consumes MCP `instructions` and annotations: not confirmed in fetched pages.
- Dates: no source gives a publication date.

## 2. Where does per-connector customization live; is there a plain-text ask that controls use and output format?

### Takeaway
Neither product has a first-class per-connector "how to use this connector" field in the pages I found. Claude's closest equivalents are Skills (a folder with a SKILL.md whose `description` tells Claude when to use it), plus ordinary chat/project instructions. ChatGPT's closest is the server `instructions` and tool descriptions (developer-side) plus per-message @mention and normal custom instructions.

### Cited Findings
- Claude Skills: custom skill = folder with required `SKILL.md` (name and description; description tells Claude when to use it), zipped and uploaded at Customize > Skills > + > Create skill > Upload a skill. Private until shared. Team/Enterprise can share with people or groups, or publish to the organization. Available on all plans, requires code execution/file creation enabled. — [Claude help: use skills](https://support.claude.com/en/articles/12512180-use-skills-in-claude)
- The skills article does not say whether skills can reference connector/MCP tools. Not confirmed there. — same page
- Invoking a connector in plain language: toggle it on in "+"/"/" menu and ask in natural language; Claude can also bring in a connected app by itself. — [Claude help: use connectors](https://support.claude.com/en/articles/11176164)
- Cowork scheduled tasks have the same capabilities as regular Cowork tasks, including connected tools, skills and plugins. — [Claude help: schedule recurring tasks in Cowork](https://support.claude.com/en/articles/13854387-schedule-recurring-tasks-in-claude-cowork) (via search summary, page not fully fetched)
- ChatGPT: the developer-supplied `instructions` field and tool descriptions steer use. Per-app admin text is limited to name and optional description at creation. The help page does not describe per-app user instructions. — [Apps SDK](https://developers.openai.com/apps-sdk/build/mcp-server); [OpenAI help](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt)

### Inferences
- A plain-text "ask" controlling connector use and output format would in practice be (a) a Claude Skill, (b) project/custom instructions, or (c) text baked into the MCP server's tool descriptions/`instructions`. Putting it in the server works across both products.

### Gaps
- ChatGPT Projects/custom instructions interaction with apps, and ChatGPT per-app user instructions: not found in sources fetched.
- Claude Projects instructions with connectors: not fetched.
- Skill progressive-disclosure details and size limits: not in the fetched article.

## 3. Permission model: read vs write, per-tool approval, unattended runs

### Takeaway
Claude has explicit per-tool or per-category permissions (Always allow / Needs approval / Blocked), grouped read-only vs write/delete. ChatGPT confirms write actions by default and offers only a per-conversation "remember". Unattended run behavior is poorly documented for both, and user reports suggest friction.

### Cited Findings
- Claude: each permission category or tool can be Always allow, Needs approval, or Blocked. Tools are grouped (read-only vs write/delete). Owners set org-wide limits (Organization settings > Connectors > Tools tab). On Enterprise, the stricter of org/role/user setting wins. Individuals can also have Claude ask before each tool runs. — [Claude help](https://support.claude.com/en/articles/11176164)
- Claude guidance: only click Always allow for trusted servers; set unneeded tools to Blocked from your connectors page. — [Claude docs](https://claude.com/docs/connectors/custom/add-unlisted)
- Claude Cowork: modes control when Claude asks before using connectors. On Team/Enterprise, an admin setting to skip per-task approval for write-capable connector tools is off by default. — [Claude help (Cowork Team/Enterprise)](https://support.claude.com/en/articles/13455879-use-claude-cowork-on-team-and-enterprise-plans) (search summary only)
- Unattended Claude: sources disagree on whether scheduled tasks run in the cloud or locally; help says tasks needing local files/apps run only locally. — [schedule help](https://support.claude.com/en/articles/13854387-schedule-recurring-tasks-in-claude-cowork) (search summary). User-filed GitHub issues report scheduled tasks re-prompting for permissions despite "Always allow", and "MCP tool call requires approval" failures in routines. Unofficial, possibly fixed. — [GitHub issue 56757](https://github.com/anthropics/claude-code/issues/56757), [claudeissues 61015](https://claudeissues.com/issue/61015-bug-scheduled-routines-fail-every-mcp-tool-call-with-mcp-tool-call-requires-appr)
- ChatGPT: servers can expose read, fetch and write tools. ChatGPT may ask confirmation for writes based on app permissions and context, and some high-risk actions may be blocked outright. Deep research uses custom apps only for read/fetch. Company knowledge supports only search/fetch apps. Enterprise/Edu have per-tool controls. — [OpenAI help](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt)
- ChatGPT: "remember" approval lasts only within one conversation. Users have requested a persistent "always allow" in community forums (feature request, not a shipped feature). — [OpenAI Developer Mode doc](https://developers.openai.com/api/docs/guides/developer-mode), [community request](https://community.openai.com/t/feature-request-always-allow-option-for-mcp-connectors-remove-constant-confirm-deny/1359246) (secondary: via search summary, Boomi guide)
- ChatGPT scheduled tasks with apps: OpenAI help page does not cover it.

### Inferences
- Setting `readOnlyHint` correctly on server tools and separating read from write tools makes both products' read/write grouping and confirmation logic useful. For unattended runs, design for read-only tools or expect approval stalls.

### Gaps
- Official statement on how ChatGPT Tasks or Claude scheduled tasks treat Needs-approval tools when no one is present: not found.
- Whether ChatGPT "remember" now persists across chats: unconfirmed.

## 4. Maturity and limits for a single user wiring a custom connector

### Takeaway
Claude: broadly available, Free allows one custom connector, several features still beta (request headers, enterprise-managed auth, mobile install). ChatGPT: personal write-capable custom MCP is effectively unavailable outside Business/Enterprise/Edu workspaces, and naming/menus are changing (connectors became apps, now plugins).

### Cited Findings
- Claude Free: one custom connector. Auth settings are immutable after creation (remove and re-add). Request headers beta limited to some orgs, max 4. Connectors from custom URLs are unverified. — [Claude docs](https://claude.com/docs/connectors/custom/add-unlisted)
- ChatGPT: web only for custom MCP creation (not mobile), remote or tunnel only, no geographic restrictions, users and admins not proactively notified of connector errors. Pro read/fetch only. — [OpenAI help](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt)
- OpenAI warns about prompt injection and data exposure from untrusted MCP servers. Claude gives the same warning and says to monitor tool behavior changes. — [OpenAI help](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt); [Claude docs](https://claude.com/docs/connectors/custom/add-unlisted)
- Naming churn: help article slug and titles variously say "connectors", "developer mode and full MCP connectors", "MCP apps", and now "Plugins". — [OpenAI help search results](https://help.openai.com/en/articles/12584461)

### Inferences
- A single-user prototype should target Claude first. ChatGPT is workable for read-only on Pro, otherwise needs a Business seat.

### Gaps
- Rate/tool-count/payload limits for either product: not found.
- Apps SDK review/publishing requirements for the public directory: not researched.
