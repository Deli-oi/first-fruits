# MCP Python SDK 2.x (modelcontextprotocol/python-sdk, PyPI `mcp`)

Research date: 2026-11-30. Sources are the live GitHub repo (main branch) and PyPI JSON, fetched via a summarizing fetch tool (not raw reading), so wording is paraphrased unless in code blocks.

## What changed 1.x to 2.x; spec revision

### Takeaway
2.0.0 (2026-07-28) is stable, `pip install mcp` now installs 2.x, and 1.x is security-fix-only. It is a large breaking release: FastMCP became MCPServer, transport config moved out of the constructor, httpx became httpx2. It targets spec revision 2026-07-28 and still serves older revisions.

### Cited Findings
- v2.0.0 published 2026-07-28; supports the 2026-07-28 MCP revision and still serves earlier revisions from the same server; `pip install mcp` installs 2.x; "v1.x is in maintenance mode and will only receive security fixes"; tasks extension (SEP-2663) not included — [GitHub releases API](https://api.github.com/repos/modelcontextprotocol/python-sdk/releases?per_page=8)
- Latest 2.x found: v2.3.0 (2026-10-02); also 2.0.1 (2026-08-26), 2.1.0 (2026-08-24), 2.1.1, 2.2.0 (2026-09-07). Latest 1.x is 1.30.0 (2026-09-07) — [GitHub releases API](https://api.github.com/repos/modelcontextprotocol/python-sdk/releases?per_page=8); [PyPI JSON](https://pypi.org/pypi/mcp/json) (info.version 2.3.0)
- v1 `LATEST_PROTOCOL_VERSION` was 2025-11-25; in v2 it is 2026-07-28, which cannot be negotiated via the `initialize` handshake. Handshake-era versions (e.g. 2025-11-25, 2025-06-18) still use `initialize`; client `mode="auto"` (default) probes `server/discover`, falls back to handshake — [migration.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/migration.md); [protocol-versions.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/protocol-versions.md)
- Renames/removals: `FastMCP` -> `MCPServer`; import `mcp.server.fastmcp` -> `mcp.server.mcpserver` (README shows `from mcp.server import MCPServer`); `McpError` -> `MCPError`; `ctx.fastmcp` -> `ctx.mcp_server`; default server name `mcp-server`; `MCPServer.get_context()` removed (use `ctx: Context` param); `mount_path` removed; `streamablehttp_client` removed; WebSocket transport and experimental Tasks removed; protocol types moved to new `mcp-types` package; fields snake_case (`input_schema`, `is_error`), use `by_alias=True` for wire format — [migration.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/migration.md)
- Transport params (`host`, `port`, `streamable_http_path`, `json_response`, `stateless_http`, `event_store`, etc.) moved from constructor to `run()` / `streamable_http_app()`. Constructor positional order now `name, title, description, instructions, website_url, icons, version` (positional `instructions` from v1 silently lands in `title`) — [migration.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/migration.md)
- Other behavior changes: sync handlers run on a worker thread; 4 MiB request body limit on Streamable HTTP; lifespan entered once at session-manager startup; `MCP_*` env vars/.env no longer read; OpenTelemetry on by default; `MCPError` raised in a tool becomes a JSON-RPC error rather than `isError`; httpx replaced by `httpx2` (new required deps `httpx2`, `mcp-types`, `opentelemetry-api`; `httpx`, `httpx-sse`, `ws` extra dropped) — [migration.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/migration.md)
- v2.1.0: content-block tool returns no longer advertise `outputSchema` unless `structured_output=True`; handler exceptions show clients a generic error — [releases](https://api.github.com/repos/modelcontextprotocol/python-sdk/releases?per_page=8)

### Inferences
- A new project should start on 2.x and avoid any 1.x/FastMCP tutorials (many online examples are now wrong: `FastMCP(..., host=, port=)` and `mount_path` no longer work).
- Pin `mcp>=2,<3` (the migration guide itself recommends this) given the pace of 2.x minors.

### Gaps
- Migration guide was only read up to ~100k of ~225k chars; lowlevel server, client, transport, and OAuth sections were seen as headings only. The docs site https://py.sdk.modelcontextprotocol.io/migration/ did load (no 503), but was also truncated.
- Did not read "what's new" (docs/whats-new.md).

## Minimum Python version

### Takeaway
Conflicting: PyPI metadata for 2.3.0 says `>=3.10`, but the repo's main-branch pyproject.toml and README say `>=3.11`. Treat 3.11 as the safe minimum; the 3.10 PyPI value could not be reconciled.

### Cited Findings
- main pyproject: `requires-python = ">=3.11"`, classifiers 3.11 to 3.15, "Development Status :: 5 - Production/Stable" — [pyproject.toml](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/pyproject.toml)
- PyPI JSON info.requires_python `>=3.10` for version 2.3.0 — [PyPI JSON](https://pypi.org/pypi/mcp/json)
- README says Python 3.11+ — [README](https://github.com/modelcontextprotocol/python-sdk)

### Inferences
- Likely main has raised the floor after 2.3.0 (or PyPI metadata is stale), but unverified. Use Python 3.11+ (3.12 or 3.13 is safer) for First Fruits.

### Gaps
- Did not check pyproject at the v2.3.0 tag, which would settle which is right for the released package. Quick check: `pip install mcp==2.3.0` on 3.10, or read the tag's pyproject.

## Mounting in FastAPI/Starlette over Streamable HTTP

### Takeaway
Yes, documented. Call `mcp.streamable_http_app()`, mount it, and enter `mcp.session_manager.run()` in the host app's lifespan, or the first request fails.

### Cited Findings
- Official example (docs_src/asgi/tutorial002.py, summarized by fetch tool, not verbatim): `MCPServer("Notes")` with an `@mcp.tool()`; an async lifespan context manager that runs `mcp.session_manager.run()`; a Starlette app with `Mount("/", app=mcp.streamable_http_app())` and that lifespan. Endpoint stays at `/mcp` — [asgi.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/run/asgi.md); [tutorial002.py](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs_src/asgi/tutorial002.py)
- Root mount matches every path, so own routes must come before it. Sub-app's own lifespan never runs when mounted. `session_manager` exists only after `streamable_http_app()` is called, so build routes at module level and touch the manager only inside the lifespan. Without it: `RuntimeError: Task group is not initialized. Make sure to use run().` Host-based routing is an alternative to `Mount("/")` — [asgi.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/run/asgi.md)
- DNS rebinding protection auto-enables in app factories when host is 127.0.0.1 (bare `Host` headers get 421) — [migration.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/migration.md)

### Inferences
- FastAPI is a Starlette subclass, so the same pattern should work with `app.mount(...)` and a FastAPI `lifespan=`; the docs show only Starlette. If multiple sub-apps or a non-root mount path is used, the `streamable_http_path` option on `streamable_http_app()` controls the final path (not verified by example).

### Gaps
- No FastAPI-specific example found; did not run the code. Verbatim code was not retrievable (fetch tool summarized it).

## Tool annotations, `instructions`, server auth

### Takeaway
Annotations are passed via `annotations=` on `@mcp.tool()`; `instructions` is an `MCPServer` constructor argument; auth is a bearer `TokenVerifier` plus `AuthSettings`, with the server acting as an OAuth 2.1 resource server.

### Cited Findings
- Tool annotations: `@mcp.tool()` takes `annotations`; fields named `read_only_hint=True`, `open_world_hint=False`, `destructive_hint`, `idempotent_hint`; docs say "They are hints, not security." The example (tutorial005.py) sets a title plus read-only and not-open-world on a `search_books` tool — [tools.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/servers/tools.md); [tutorial005.py](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs_src/tools/tutorial005.py)
- `instructions` is a constructor parameter of `MCPServer` (order: name, title, description, instructions, website_url, icons, version) — [migration.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/migration.md). No usage example found; use the keyword form.
- Auth: server is an OAuth 2.1 resource server (validates bearer tokens, never issues them). `TokenVerifier` protocol has one async method `verify_token(token)` returning `AccessToken` or `None`. `AuthSettings` fields: `issuer_url`, `resource_server_url`, `required_scopes`, `validate_token_resource`. `token_verifier=` and `auth=` must be passed together to `MCPServer(...)` or it raises `ValueError`. 401s carry `WWW-Authenticate` pointing to `/.well-known/oauth-protected-resource/mcp`. `get_access_token()` gives the current request's token. Applies to HTTP only (not stdio or in-memory `Client(mcp)`). Embedded authorization server (`auth_server_provider=`) is discouraged for new servers. Example uses a static one-token verifier — [authorization.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/run/authorization.md); [tutorial001.py](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs_src/authorization/tutorial001.py)
- `validate_token_resource`: if unset while `resource_server_url` is set, SDK warns and treats as False; docs say 3.0 will default to True. Added in 2.2.0 — [authorization.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/run/authorization.md); [releases](https://api.github.com/repos/modelcontextprotocol/python-sdk/releases?per_page=8)

### Inferences
- For single-user First Fruits, a static-token `TokenVerifier` (compare against an env secret) is the documented minimal pattern; `issuer_url` is still a required AuthSettings field, so a placeholder issuer may be needed. Some clients (e.g. Claude connectors) may expect real OAuth discovery; not researched here.

### Gaps
- Exact annotation call syntax (`annotations={...}` dict vs `ToolAnnotations(...)` object) not confirmed; the fetch tool would not reproduce code. Check docs_src/tools/tutorial005.py directly.
- Whether `issuer_url` can be omitted/placeholder not verified.

## Using the SDK only as a client

### Takeaway
Yes. 2.x has a high-level `Client` that works over Streamable HTTP, stdio, or in-memory, with `call_tool`. Stability is production-grade by classifier, but the client layer had heavy breaking changes in 2.0.

### Cited Findings
- README example: `from mcp import Client`; `async with Client("http://localhost:8000/mcp") as client: result = await client.call_tool("add", {"a": 1, "b": 2}); result.structured_content` — [README](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/README.md)
- `Client(mcp)` connects in-memory to a server object (for tests); v2.1.0 added `StdioServerParameters` support; `mode` defaults to `auto` (probe then fallback), `legacy` skips probing — [get-started](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/get-started/index.md); [protocol-versions.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/protocol-versions.md); [releases](https://api.github.com/repos/modelcontextprotocol/python-sdk/releases?per_page=8)
- Client breaking changes in 2.0: timeouts are float seconds, request timeouts raise `-32001`, non-2xx responses become `MCPError`, `ClientSession` rebuilt, `httpx2` required for custom `http_client=` or OAuth providers — [migration.md](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/docs/migration.md)

### Inferences
- Client API is new (introduced/reworked in 2.x) with only about 4 months of releases, so expect some churn in minors; pin the version. Direct tool calls from FastAPI code are possible, but if the server is in the same process, calling the Python functions directly would avoid the protocol entirely.

### Gaps
- No independent third-party stability reports found; PyPI `Development Status :: 5 - Production/Stable` comes from main's pyproject only.
