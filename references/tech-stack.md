# Tech stack for fruits

Choices that extend the existing First Fruits stack (Python 3.11+, FastAPI, PyMongo async, APScheduler,
Pydantic v2, MongoDB Atlas, Railway). Verified by tests on 2026-11-30 where noted.

| Choice | Why | Alternatives considered | Version and status |
|---|---|---|---|
| Fruit manifest as YAML files validated by one Pydantic v2 model (`app/fruits/schema.py`) | Same schema module for reader and writer, per the project conventions; the repo already uses Pydantic v2 | JSON, TOML, a Mongo collection | New |
| Manifest shape follows MCP tool definitions plus `ask` and `mode` | The only part with no precedent is `ask`; copying MCP keeps Claude and Gemini paths open | n8n node classes (too heavy, license), Agent Skills frontmatter (no auth or tool schema) | Design decision, see `reports/` |
| Official MCP Python SDK, `mcp>=2,<3` | MIT, thin, mounts in FastAPI, supports static-token auth | Hand-rolled JSON-RPC, Composio, Nango | 2.3.0 tested on Python 3.12; installs on 3.10 |
| FastAPI mount of `MCPServer.streamable_http_app()` with lifespan entering `session_manager.run()` | Tested locally: auth 401 without a token, tool call with a token | Separate service | Tested |
| Static bearer `TokenVerifier` for the single-user MCP endpoint | Simplest for one user; OAuth later for other people | Full OAuth 2.1 now | Tested; Claude custom connector use is untested |
| Gemini: `google-genai` with `parameters_json_schema`, own call loop | Accepts `$ref`, `oneOf`, `additionalProperties`; avoids the SDK's experimental MCP helper | SDK MCP helper, Interactions API remote MCP tool | 3.6.1 tested. The older README advice to pin below 3.0 no longer matches the current release; pin the tested version |
| Gemini models | Pin an explicit id, with a fallback model and retry with backoff | Floating aliases | 3.5-flash and 3.6-flash worked; 3.8-flash gave 503; free tier gave 429 |
| Credentials in a `connections` collection, encrypted with the existing Fernet vault (`app/vault.py`), `user_id` on every row | Already built and unused; matches Google and vendor guidance | Third-party vault | Existing |
| pytest, ruff (existing CI) | Already in the repo | n/a | Existing |

Python floor: 3.11+. The 3.10 install of `mcp` worked but the server was not run there.
