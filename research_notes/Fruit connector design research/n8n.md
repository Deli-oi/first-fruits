# n8n connector model (nodes + credentials)

Research date: 2026-11-30. All sources fetched that day (live docs/GitHub). Note: several docs pages fetched were thin overviews; details come mainly from the official starter repo and the credentials reference.

## 1. What is in a node definition; declarative vs programmatic; credential type definition

### Takeaway
A node is a TypeScript class whose `description` object (identity, I/O types, credentials, requestDefaults, `properties` array) fully drives both UI and behavior; REST-only nodes can be pure JSON ("declarative", no code), anything else implements `execute()`. A credential type is a separate class with `properties` (fields), `authenticate` (how to inject into requests) and `test` (a request to validate).

### Cited Findings
- Node `description` fields in the official starter: `displayName`, `name`, `version`, `group`, `description`, `icon` (light/dark SVG), `subtitle` (an expression), `defaults.name`, `usableAsTool: true`, `inputs`/`outputs` (`NodeConnectionTypes.Main`) — [n8n-nodes-starter GithubIssues.node.ts](https://raw.githubusercontent.com/n8n-io/n8n-nodes-starter/master/nodes/GithubIssues/GithubIssues.node.ts)
- Same node: `credentials` array of two entries (`githubIssuesApi`, `githubIssuesOAuth2Api`), each `required: true` and shown conditionally via `displayOptions` on an `authentication` property; `requestDefaults` sets `baseURL` and default headers; `properties` holds `authentication`, `resource` (`noDataExpression: true`), and spreads per-resource operation definitions from separate modules; `methods.listSearch` supplies dynamic dropdown loaders (getRepositories, etc.) — [starter](https://raw.githubusercontent.com/n8n-io/n8n-nodes-starter/master/nodes/GithubIssues/GithubIssues.node.ts)
- Declarative style is the default for new nodes: JSON config, REST only, no `execute()`, requests/responses handled via the `routing` key (`routing.request.preSend`, `routing.output.postReceive`) — [Choose a node building style](https://docs.n8n.io/connect/create-nodes/plan-your-node/choose-a-node-building-style.md)
- Programmatic style needs an `execute()` method; required for trigger nodes, non-REST (e.g. GraphQL) or dependency-using nodes, and item-level transformation; styles can be mixed in one package — [same page](https://docs.n8n.io/connect/create-nodes/plan-your-node/choose-a-node-building-style.md)
- Node types: trigger nodes (webhook, polling, other e.g. Schedule) start workflows; action nodes do operations — [Node types](https://docs.n8n.io/integrations/creating-nodes/plan/node-types/)
- Package layout: `nodes/` (base file, optional codex file, modules), `credentials/` (credentials file), and a `package.json` — [Node file structure](https://docs.n8n.io/integrations/creating-nodes/build/reference/node-file-structure/)
- Credential class implements `ICredentialType`; `properties` = array of `{displayName, name, type, default}` fields — [Credentials files](https://docs.n8n.io/integrations/creating-nodes/build/reference/credentials-files/)
- `authenticate` with `type: 'generic'` injects into `header`, `body`, `qs`, or `auth` (basic) using expressions like `'=Bearer {{$credentials.authToken}}'` — [Credentials files](https://docs.n8n.io/integrations/creating-nodes/build/reference/credentials-files/)
- `test` is an `ICredentialTestRequest` with `request: {baseURL, url}` that n8n sends to verify credentials — [Credentials files](https://docs.n8n.io/integrations/creating-nodes/build/reference/credentials-files/)

### Inferences
- The pattern worth copying: one manifest object per connector (identity + auth + request defaults + resource/operation property tree), with auth as a separate reusable type with a built-in test call. Operations are modeled as a `resource` x `operation` pair of dropdowns.
- Declarative routing is basically "operation -> HTTP request template + response postprocess", which suits a personal app's REST connectors; triggers/polling need code.

### Gaps
- Exact declarative `routing` syntax and OAuth2 `extends` were not retrievable from the docs pages fetched (thin overviews); not verified here.

## 2. Per-node settings, expressions, output shaping; community node packaging

### Takeaway
Parameters are typed fields in `properties` with conditional display; values can be expressions (`{{ }}`, prefixed `=`). Community nodes are npm packages tagged `n8n-community-node-package`, declared in a `package.json` `n8n` section, installed via GUI (self-hosted) or `npm i` in `~/.n8n/nodes`.

### Cited Findings
- Credential/parameter strings use `=` + `{{ ... }}` expression syntax (e.g. `$credentials.x`, `$parameter["operation"]` in `subtitle`) — [Credentials files](https://docs.n8n.io/integrations/creating-nodes/build/reference/credentials-files/), [starter](https://raw.githubusercontent.com/n8n-io/n8n-nodes-starter/master/nodes/GithubIssues/GithubIssues.node.ts)
- Declarative output shaping goes through `routing.output.postReceive`; request shaping through `routing.request.preSend` — [building style](https://docs.n8n.io/connect/create-nodes/plan-your-node/choose-a-node-building-style.md)
- Starter `package.json`: keyword `n8n-community-node-package`; `n8n` section with `n8nNodesApiVersion: 1`, `strict: true`, `credentials` and `nodes` arrays pointing to built `dist/*.js` files; scripts use an `n8n-node` CLI (`build`, `dev`, `lint`, `release`) — [starter package.json](https://raw.githubusercontent.com/n8n-io/n8n-nodes-starter/master/package.json)
- GUI install: Settings > Community Nodes > Install by npm package name (version/dist-tag allowed); Browse lists npm packages with the keyword; unverified packages require self-hosting and a risk acknowledgement; manual route: `npm i <package>` in `~/.n8n/nodes` then restart (needed for queue mode/private packages) — [n8n docs search summary](https://docs.n8n.io/integrations/community-nodes/installation-and-management/gui-installation), [manual install](https://docs.n8n.io/integrations/community-nodes/installation-and-management/manual-installation.md)
- Verification requirements: name starts `n8n-nodes-` or `@scope/n8n-nodes-`, keyword present, published via GitHub Actions with provenance, no runtime dependencies — [verification guidelines](https://docs.n8n.io/integrations/creating-nodes/build/reference/verification-guidelines)

### Inferences
- A personal app could copy: npm-style packaging with a manifest pointing at compiled files, and a keyword for discovery. Likely overkill for single-user; a local folder of manifest files would do.

### Gaps
- Output data format (items as `{json, binary}` arrays) is well known but I could not retrieve a doc page confirming it this session; unverified here. Node versioning details also not retrieved.

## 3. AI agent exposure (tools, usableAsTool, MCP)

### Takeaway
Any node can be exposed to an AI Agent as a tool via `usableAsTool: true` in its description; MCP is supported both directions (MCP Client Tool node consumes external servers; MCP Server Trigger exposes n8n tools).

### Cited Findings
- `usableAsTool: true` appears in the official starter node description — [starter](https://raw.githubusercontent.com/n8n-io/n8n-nodes-starter/master/nodes/GithubIssues/GithubIssues.node.ts)
- Community nodes are blocked from agent tool use unless `N8N_COMMUNITY_PACKAGES_ALLOW_TOOL_USAGE=true` — reported via search summary of community packages/forum (secondary source; not primary docs) — [forum](https://community.n8n.io/t/creating-a-custom-node-tool/79651)
- MCP Client Tool node lets agents call tools from an external MCP server; can expose all, selected, or all-except tools; auth options bearer, generic header, multiple headers, OAuth2, none; page references an SSE endpoint — [MCP Client Tool docs](https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.toolmcp/)
- MCP Server Trigger exposes n8n tools to external agents — [same docs / search summary](https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.toolmcp/)

### Inferences
- n8n gets tool exposure nearly free because each operation is already a typed parameter schema; the same idea (derive tool schemas from connector manifests) is the transferable part.

### Gaps
- How the tool schema is auto-derived from node properties (e.g. `$fromAI`) was not verified. MCP transport support beyond SSE (e.g. streamable HTTP) not confirmed on the fetched page.

## 4. License and maturity

### Takeaway
Sustainable Use License v1.0 (source-available, "fair-code", not OSI open source) permits personal and internal-business use, so single-user self-hosting is fine. The project is very active.

### Cited Findings
- SUL: use/modify only for own internal business purposes or non-commercial/personal purposes; may distribute only free of charge and non-commercially; must keep notices and pass on terms; non-transferable, no sublicensing; `.ee.` files under separate enterprise license — [LICENSE.md](https://raw.githubusercontent.com/n8n-io/n8n/master/LICENSE.md)
- GitHub: ~212,621 stars, ~61,708 forks, created 2019-06-22, last push 2026-11-30; license reported as "Other/NOASSERTION" — [GitHub API](https://api.github.com/repos/n8n-io/n8n)
- Releases: stable n8n 2.49.x (patch releases 2.49.7 on 2026-11-26, 2.49.8 on 2026-11-27, 2.49.9 on 2026-11-30); beta 2.50.x in parallel; several releases per week — [GitHub releases API](https://api.github.com/repos/n8n-io/n8n/releases?per_page=8)

### Inferences
- Reuse of n8n's code in a personal app is permitted if kept personal/non-commercial; copying the design pattern (not code) carries no license concern. Redistributing a derived product commercially would not be allowed.

### Gaps
- "fair-code" naming was not checked against n8n's own wording; not independently confirmed from fetched pages. Adoption beyond GitHub stars (users, workflows) not retrieved.
