# MCP specification and calling tools from a Gemini API key

Research date: 2026-11-30. Latest MCP spec revision seen: 2026-07-28 (the "latest" URL resolves to it). Gemini docs pages carry no publication dates and now live at aistudio.google.com/docs (ai.google.dev 301-redirects there).

## What does an MCP server declare (tools, resources, prompts, schemas, annotations)?

### Takeaway
A server declares capabilities (`tools`, `resources`, `prompts`) and lists items. Tools are model-controlled and carry name, description, JSON Schema input, optional output schema and behavior hints. Resources are application-driven data addressed by URI. Prompts are user-selected templates. Annotation hints such as `readOnlyHint` are advisory only.

### Cited Findings
- Spec revision 2026-07-28. Every request must now carry `_meta` fields (`io.modelcontextprotocol/protocolVersion`, `clientInfo`, `clientCapabilities`). Results carry `resultType` (`complete` or `input_required`), and list results carry `ttlMs` and `cacheScope` for caching. — [Tools spec](https://modelcontextprotocol.io/specification/latest/server/tools)
- Tool fields are `name`, `title?`, `description?`, `icons?`, `inputSchema`, `outputSchema?`, `annotations?` and `_meta?`. `inputSchema` must be an object schema (`type: "object"`). It defaults to JSON Schema 2020-12 unless `$schema` is set, and may use `oneOf`/`anyOf`/`$ref`/`$defs`. For no-arg tools, `{"type":"object","additionalProperties":false}` is recommended. — [Schema reference](https://modelcontextprotocol.io/specification/2026-07-28/schema.md)
- `outputSchema` is optional. If it is provided, servers MUST return conforming `structuredContent`, and clients SHOULD validate it. For backward compatibility, servers SHOULD also put the serialized JSON in a text content block. `structuredContent` may be any JSON value (object, array and so on). — [Tools spec](https://modelcontextprotocol.io/specification/latest/server/tools)
- `ToolAnnotations` has `title`, `readOnlyHint` (default false), `destructiveHint` (default true; meaningful only when not read-only), `idempotentHint` (default false) and `openWorldHint` (default true). All are hints. Clients "should never make tool use decisions based on ToolAnnotations received from untrusted servers". Display-name precedence is `title`, then `annotations.title`, then `name`. — [Schema reference](https://modelcontextprotocol.io/specification/2026-07-28/schema.md)
- Tool names SHOULD be 1-128 characters from A-Z, a-z, 0-9, `_`, `-` and `.`, and unique per server. Aggregators should prefix names to avoid collisions. — [Tools spec](https://modelcontextprotocol.io/specification/latest/server/tools)
- Tool results use `content` blocks (text, image, audio, resource_link, embedded resource) and `isError: true` for execution errors that the model can act on. Protocol errors (unknown tool, malformed request) are JSON-RPC errors. — [Tools spec](https://modelcontextprotocol.io/specification/latest/server/tools)
- Tool lists MAY vary by authorization (scopes). The spec says there SHOULD be a human in the loop with the ability to deny tool calls. — [Tools spec](https://modelcontextprotocol.io/specification/latest/server/tools)
- `x-mcp-header` is a new optional input-schema property annotation. On Streamable HTTP it mirrors a parameter into an `Mcp-Param-{name}` header. Clients may ignore it on stdio. — [Tools spec](https://modelcontextprotocol.io/specification/latest/server/tools)
- Tool servers declare `capabilities.tools.listChanged`. Change notifications now arrive through `subscriptions/listen` streams. — [Tools spec](https://modelcontextprotocol.io/specification/latest/server/tools)
- Resources are "application-driven". Fields are `uri`, `name`, `title?`, `description?`, `mimeType?`, `size?`, `icons?` and `annotations?` (`audience`, `priority` 0-1, `lastModified`). Methods are `resources/list`, `resources/read` and `resources/templates/list` (RFC 6570 `uriTemplate`). `subscribe` and `listChanged` are optional. Contents are `text` or base64 `blob`. — [Resources spec](https://modelcontextprotocol.io/specification/2026-07-28/server/resources)
- Prompts are "user-controlled" (slash-command style). A Prompt has `name`, `title?`, `description?`, `arguments?` (`name`, `description`, `required`) and `icons?`. `prompts/get` returns `messages` with `role` and `content`. — [Prompts spec](https://modelcontextprotocol.io/specification/2026-07-28/server/prompts)

### Inferences
- For an LLM-driven connector, only tools matter. Resources and prompts are host-UI features and are not needed to call tools from Gemini.
- For safety, set `readOnlyHint: true` on read tools. Treat the hint as advisory, and enforce read-only in the server itself and in the client allow-list.

### Gaps
- I did not verify the deprecated or removed features of the 2026-07-28 revision (for example, whether the `initialize` handshake was removed). The `_meta` per-request fields and the missing session concept suggest it was. See the stateful-tools note in the Tools spec.

## How does MCP auth work, and how can a single-user server authenticate simply?

### Takeaway
Authorization is OPTIONAL. For HTTP transports the spec defines OAuth 2.1 with PKCE, resource-server metadata and RFC 8707 resource indicators. For stdio, the spec says to take credentials from the environment. A single-user server can use a static bearer token, but that departs from the spec's OAuth flow.

### Cited Findings
- Authorization is optional. HTTP transports SHOULD conform to the spec, and stdio SHOULD NOT follow it and should read credentials from the environment instead. — [Authorization spec 2026-07-28](https://modelcontextprotocol.io/specification/latest/basic/authorization)
- The MCP server acts as an OAuth 2.1 resource server and the client as an OAuth 2.1 client. The authorization server may be separate. Standards cited: OAuth 2.1 draft-13, RFC 6750 (Bearer), RFC 8414, RFC 9728 (Protected Resource Metadata, MUST be implemented by servers), RFC 8707 (the `resource` parameter MUST be sent on authorize and token requests), RFC 9207 (`iss` validation) and OIDC Discovery. — [Authorization spec](https://modelcontextprotocol.io/specification/latest/basic/authorization)
- Flow: the unauthenticated request gets a 401 with `WWW-Authenticate: Bearer resource_metadata=...`. The client then does metadata discovery, client registration, a PKCE authorization-code flow in the browser, and a token request with `code_verifier`. After that it sends `Authorization: Bearer <token>` on every request, never in the query string. — [Authorization spec](https://modelcontextprotocol.io/specification/latest/basic/authorization)
- Client registration priority is Client ID Metadata Documents (SHOULD), then pre-registration, then Dynamic Client Registration. DCR is now deprecated and kept for backward compatibility. — [Authorization spec](https://modelcontextprotocol.io/specification/latest/basic/authorization)
- Servers MUST validate that tokens were issued for them (audience) and MUST NOT accept or pass through other tokens. 403 `insufficient_scope` with `scope=` drives step-up authorization. — [Authorization spec](https://modelcontextprotocol.io/specification/latest/basic/authorization)
- Gemini's own remote MCP tool has a `headers` field (see the next section), so a static `Authorization: Bearer ...` header can be supplied without an OAuth flow. — [Gemini function-calling docs](https://aistudio.google.com/docs/function-calling)

### Inferences
- Simplest single-user options:
  1. Run the MCP client and server in one process, or over stdio, with an API key from an environment variable. This is spec-compliant.
  2. For a hosted HTTP server, require a long random bearer token checked on every request, plus HTTPS. This is a pragmatic shortcut and not the OAuth flow. Third-party MCP clients, such as claude.ai connectors, may insist on OAuth.
- If the server is called only by your own Python code that holds the Gemini key, a plain function-calling loop needs no MCP auth at all.

### Gaps
- I did not read the Python SDK's server-side auth API (token verifier and similar) because the migration doc fetch returned 503.
- I did not verify how popular third-party clients handle static-token servers.

## Can the Gemini API use MCP servers or function declarations directly, and how do schemas map?

### Takeaway
Yes, in three ways. (1) Plain function declarations (manual or automatic loop). (2) The google-genai SDK accepts an MCP `ClientSession` as a tool, a feature documented as experimental that supports tools only. (3) The newer Interactions API docs describe a remote `mcp_server` tool (Streamable HTTP only). Schemas map almost one-to-one, but Gemini accepts only a subset of the schema language.

### Cited Findings
- A function declaration is `{type:"function", name, description, parameters:{type, properties, required}}`. The model returns a `function_call` step, the app runs it, and the app returns a `function_result`. This is the Interactions API format. Modes (`tool_choice`) are `auto`, `any`, `none` and `validated`, plus an `allowed_tools` restriction. — [Gemini function calling](https://aistudio.google.com/docs/function-calling)
- Parallel and compositional calls are supported. Gemini 3-series models use thought signatures, and the SDKs handle them automatically. In stateless mode you must send model steps back unmodified, or the API returns 400. Tool declarations are not stored with an interaction and must be resent on each request. — [Gemini function calling](https://aistudio.google.com/docs/function-calling)
- Built-in tools such as `google_search` can be combined with function calling on Gemini 3 and 4 models in Interactions. Model IDs in the docs include `gemini-4-hydrogen` and `gemini-3.6-flash`. — [Gemini function calling](https://aistudio.google.com/docs/function-calling)
- Remote MCP: "Remote MCP only works with Streamable HTTP servers" (SSE is not supported). The tool entry is `{type:"mcp_server", name, url, headers, allowed_tools}`. Server names must not contain `-` (use snake_case). — [Gemini function calling](https://aistudio.google.com/docs/function-calling)
- Schema limits: "Only a subset of the OpenAPI schema is supported". Overly large or nested schemas can give `400 INVALID_ARGUMENT`. The docs advise keeping the active tool set to 10-20 tools, and consider tool retrieval (`defer_loading` plus a `tool_search` tool) beyond about 20-30. I found no hard maximum tool count and no stated name-length limit. — [Gemini function calling](https://aistudio.google.com/docs/function-calling)
- google-genai Python SDK: built-in MCP support is "an experimental feature". On the Developer API, create an `mcp` `ClientSession` (for example over `stdio_client`) and pass `tools=[session]`. The SDK runs automatic function calling. In ANY mode the default limit is 10 remote calls (`maximum_remote_calls`). Manual use is available through `types.FunctionDeclaration` (with `parameters_json_schema=` accepting plain JSON Schema). The README advises pinning below 3.0.0 to avoid major-version changes. License Apache-2.0. — [python-genai README](https://github.com/googleapis/python-genai)
- A third-party doc says the Gemini MCP support handles tools only (no resources or prompts) and that the JS SDK has an `mcpToTool` helper. This is secondary. — [FastMCP Gemini integration](https://gofastmcp.com/docs/integrations/gemini); older forum report that automatic function calling with CallableTools could not be mixed with other tool types (date unknown) — [Google AI forum](https://discuss.ai.google.dev/t/gemini-2-5-pro-mcp-function-calling/92432)

### Inferences
- Mapping from MCP to Gemini: MCP `name` maps to `name`, `description` to `description`, and `inputSchema` to `parameters` (or `parameters_json_schema`). `outputSchema`, `annotations` and `title` have no Gemini counterpart. A bridge should use `annotations` for its own policy (confirmation, allow-listing) and not send them. Sanitize `$ref`, `$defs`, `oneOf` and `$schema` if the OpenAPI-subset parameter field rejects them. `parameters_json_schema` may avoid this, but I did not verify how far it is supported.
- Simplest robust design for a connector: use a small MCP server, and have a Python client call `tools/list`, convert the tools to declarations, run its own loop with `tools/call`, and set `allowed_tools` or an allow-list to the read-only tools. This avoids depending on experimental SDK behavior and works whichever Gemini API surface is used.

### Gaps
- I could not find the Gemini API's exact function-name character limits, hard tool-count limit or request size limits.
- The classic `generateContent` function-calling page was not reachable. The fetched page describes only the Interactions API, so I cannot say whether `generateContent` still supports the same `mcp_server` tool.
- I found no dated official page confirming whether SDK MCP support is still experimental as of late 2026. The README says experimental.
- Gemini remote MCP auth beyond a static `headers` field is undocumented in what I read.

## Official Python SDK, license and maturity

### Takeaway
The official `mcp` Python SDK (modelcontextprotocol/python-sdk) is MIT-licensed, marked Production/Stable on PyPI, and moved to a 2.x line. The Gemini SDK is Apache-2.0.

### Cited Findings
- `mcp` on PyPI: latest 2.3.0 (upload date not seen). License MIT. Requires Python >=3.10 per PyPI metadata. Classifier "Development Status :: 5 - Production/Stable". Recent 1.x releases were 1.25.0 (2025-12-19), 1.26.0 (2026-01-24), 1.27.0 (2026-04-02), 1.29.0 (2026-07-28) and 1.30.0 (2026-09-07). — [PyPI JSON](https://pypi.org/pypi/mcp/json)
- GitHub repo: MIT license, about 25.0k stars and 4.2k forks. The README mentions a "What's new in v2" guide and a migration guide, and its examples use `from mcp.server import MCPServer`. It states Python 3.11 or later, which conflicts with PyPI's >=3.10. — [python-sdk repo](https://github.com/modelcontextprotocol/python-sdk)
- google-genai: Apache-2.0, with experimental MCP support (see above). — [python-genai](https://github.com/googleapis/python-genai)

### Inferences
- The 1.x to 2.x change appears to rename the high-level server class to `MCPServer` (previously `FastMCP`). Pin the version and read the migration guide before writing code.

### Gaps
- I could not read the v2 migration guide (503), so I do not know which spec revision v2 supports or its server-side auth API.
- The upload date of 2.3.0 was not seen.
- Minimum Python version is inconsistent between sources (3.10 versus 3.11).
- I did not check the TypeScript or other SDK repos.
