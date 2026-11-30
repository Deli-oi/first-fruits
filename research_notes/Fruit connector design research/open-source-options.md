# Open-source and hosted options for a single-developer connector system

Research date: 2026-11-30. Star counts and push dates come from the GitHub API on that date.

## Compare Nango, Composio, Pipedream, Activepieces, Airbyte declarative manifests, and the MCP Python SDK

### Takeaway
For one user now and more later, the official MCP Python SDK (MIT) is the only option that is both permissively licensed and a thin library. Composio (MIT repo, hosted backend) and Nango (ELv2) are the nearest ready-made "managed OAuth" options. Activepieces, Airbyte and Pipedream are workflow or ELT platforms, which is too heavy for this app.

### Cited Findings
- Nango: 13,357 stars. The GitHub API reports license "NOASSERTION", and the LICENSE file is Elastic License 2.0. ELv2 forbids offering the software to third parties as a hosted or managed service with a substantial set of its features, and forbids bypassing license-key features. Last push 2026-11-30. Releases v0.72.4 (2026-11-09), v0.72.5 and v0.72.6 (2026-11-16), so roughly weekly. The repo describes it as "Connect your agents to 1,600+ APIs." — [GitHub API](https://api.github.com/repos/NangoHQ/nango), [LICENSE](https://raw.githubusercontent.com/NangoHQ/nango/master/LICENSE), [releases](https://api.github.com/repos/NangoHQ/nango/releases?per_page=3)
- Composio: 31,386 stars, MIT license, last push 2026-11-30. The repo's README presents it as a hosted service (API key from a dashboard, hosted MCP endpoint) and does not say the backend is self-hostable. The Python SDK installs with `pip install composio` and needs Python 3.11 or later. — [GitHub API](https://api.github.com/repos/ComposioHQ/composio), [README](https://github.com/ComposioHQ/composio)
- Pipedream: 11,803 stars. The license is the "Pipedream Source Available License v1.0", which allows use and modification but excludes commercial use, especially a competing online service. Pipedream Connect is free in development mode and needs a paid plan in production. Pricing figures conflict across sources (one says $2 per external user beyond 100 users). Pipedream's docs say Workflows will shut down on 2027-03-31, and Connect is not affected. I found no sign of a self-hostable Connect. — [LICENSE](https://raw.githubusercontent.com/PipedreamHQ/pipedream/master/LICENSE), [GitHub API](https://api.github.com/repos/PipedreamHQ/pipedream), [pricing search results](https://pipedream.com/docs/pricing)
- Activepieces: 25,803 stars, last push 2026-11-30, releases 0.93.0 (2026-11-08) and 0.94.0 (2026-11-25), so roughly every 2 to 3 weeks. Most of the repo is MIT. `packages/ee/` and `packages/server/api/src/app/ee` are under a separate EE license whose terms I did not read. It is a self-hostable workflow automation tool with about 400 MCP servers ("pieces"). — [LICENSE](https://raw.githubusercontent.com/activepieces/activepieces/main/LICENSE), [GitHub API](https://api.github.com/repos/activepieces/activepieces), [releases](https://api.github.com/repos/activepieces/activepieces/releases?per_page=3)
- Airbyte: 22,464 stars, last push 2026-11-30. The repo-root LICENSE is Elastic License 2.0. I did not confirm how the connectors are licensed. The releases endpoint returned v2.0.0 (2025-10-15), v1.8.0 and v1.7.0, which may be a stale or truncated listing. Airbyte declarative streams use `DeclarativeStream` with a `retriever` made of a requester, paginator, record selector and partition router. Shared parts go in `definitions` and are reused through `$ref`. — [GitHub API](https://api.github.com/repos/airbytehq/airbyte), [LICENSE](https://raw.githubusercontent.com/airbytehq/airbyte/master/LICENSE), [YAML overview](https://docs.airbyte.com/platform/connector-development/config-based/understanding-the-yaml-file/yaml-overview)
- MCP Python SDK: 25,016 stars, MIT, Python 3.11 or later. Transports are stdio, Streamable HTTP and SSE. The README mentions a "v2" with an `MCPServer` class. Releases are v2.3.0 (2026-10-02), v2.2.0 (2026-09-07) and v1.30.0 (2026-09-07), with the last push on 2026-11-17. A v2 migration guide exists. — [GitHub API](https://api.github.com/repos/modelcontextprotocol/python-sdk), [README](https://github.com/modelcontextprotocol/python-sdk), [releases](https://api.github.com/repos/modelcontextprotocol/python-sdk/releases?per_page=3)

### Inferences
- Fit for one user, with multi-user later:
  - MCP SDK: best fit. You write each connector as a few tools and keep tokens in your own MongoDB.
  - Composio: fast and wide, but a third party handles your credentials and the backend may be hosted only.
  - Nango: good OAuth and token refresh, but self-hosting is a separate Postgres-backed service. ELv2 is fine for internal use, and the hosted-service clause matters only if you resell it.
  - Pipedream Connect: paid in production and not self-hostable, as far as I found.
  - Activepieces and Airbyte: oversized for a personal read-only connector system.
- Airbyte's manifest is a good model for declarative HTTP reads, but its runtime is heavy. You would copy the shape of the YAML and skip the framework.

### Gaps
- Nango self-hosting terms: the docs URL returned 404, so free versus paid features are unverified.
- Composio backend self-hosting and pricing: not stated in the README.
- Activepieces EE license terms and Airbyte connector licensing: not read.
- The Airbyte release list looked stale, and the current Airbyte version is unverified.
- Whether the MCP SDK supports OAuth, `readOnlyHint` annotations, or mounting in FastAPI: the README fetch did not cover them. Check py.sdk.modelcontextprotocol.io.

## Is there a lightweight manifest pattern a personal app could copy?

### Takeaway
Yes. The Agent Skills `SKILL.md` format is a widely adopted, minimal frontmatter standard: `name`, `description`, and optional `license`, `compatibility`, `metadata` and `allowed-tools`. It has no auth or tool-schema fields, so a connector manifest should extend it through `metadata`, or sit next to it as a YAML file.

### Cited Findings
- SKILL.md requires YAML frontmatter with `name` (max 64 characters, lowercase letters, digits and hyphens, matching the directory name) and `description` (max 1024 characters, saying what the skill does and when to use it). Optional fields are `license`, `compatibility` (max 500 characters), `metadata` (a string-to-string map) and `allowed-tools` (space-separated, experimental). The Markdown body holds the instructions, so it can carry an output template or prompt. Optional `scripts/`, `references/` and `assets/` directories exist. Loading is progressive: about 100 tokens of metadata at startup, the body on activation (under 5000 tokens recommended), and other files only on demand. — [Agent Skills specification](https://agentskills.io/specification)
- Airbyte's declarative manifest is a YAML with streams, retriever, requester, record selector, `definitions` and `$ref`. It is richer than needed here. — [Airbyte YAML overview](https://docs.airbyte.com/platform/connector-development/config-based/understanding-the-yaml-file/yaml-overview)
- I did not retrieve OpenAPI or MCP tool-descriptor sources in this pass.

### Inferences
Smallest viable connector manifest (my design, not a standard). One file per connector, stored in the repo or as a MongoDB document:
```yaml
name: github-readonly          # SKILL.md-style slug, unique
description: Read my repos and issues. Use when asked about GitHub activity.
auth:
  type: oauth2                 # oauth2 | api_key | none
  scopes: [repo:read]          # read-only scopes only
  secret_ref: conn_github      # pointer to the encrypted credential, never the secret itself
tools:                         # whitelist; every tool is read-only
  - name: list_issues
    method: GET
    url: https://api.github.com/repos/{repo}/issues
    params: {repo: string}
    read_only: true
output_template: "Summarize as bullets: title, status, link."
```
It reuses the `name`/`description` conventions from SKILL.md. It adds `auth`, `tools` and `output_template`. Optional fields such as `license` and `metadata` can follow the Skills spec, and a `SKILL.md` body can hold the prompt. Tools can later be exposed through the MCP SDK without changing the manifest.

### Gaps
- No evidence that a single dominant "connector manifest" standard exists beyond Airbyte's (data sync) and SKILL.md (instructions).
- OpenAPI plus tool descriptions was not researched.

## Security lessons for storing connector credentials

### Takeaway
Encrypt tokens at rest with keys kept outside the database, request read-only scopes, never log tokens, and revoke them on disconnect. Plan for per-user keys before adding other users.

### Cited Findings
- Server-side apps holding tokens should encrypt them at rest and keep the data store off the public internet. — [Google OAuth best practices](https://developers.google.com/identity/protocols/oauth2/resources/best-practices)
- Keep encryption keys (AES-256) outside the database, in an environment variable or a secrets manager, and rotate them periodically. The source is a vendor blog. — [Pleo token storage guide](https://developers.pleo.io/docs/current/integration-design/auth/oauth/token-lifecycle/integration-design-auth-oauth-secure-token-storage.md)
- Envelope encryption wraps a per-record data key with a per-tenant key-encryption key. This is multi-tenant guidance from a search summary; the primary source was not opened. — [WorkOS](https://workos.com/blog/multi-tenant-oauth-beyond-token-isolation)
- Rotating refresh tokens on every use lets you detect reuse. One source attributes this to RFC 9700, which I did not verify. — [Okta](https://www.okta.com/en-au/blog/product-innovation/5-tips-to-help-secure-oauth-and-openid-connect-tokens/)
- Do not log tokens, and revoke and delete them when no longer needed. — [Google OAuth best practices](https://developers.google.com/identity/protocols/oauth2/resources/best-practices)

### Inferences
- For FastAPI plus MongoDB Atlas, a reasonable approach is to store ciphertext in a separate `connections` collection keyed by `user_id`. Keep the master key in the host's environment or a KMS, and keep the manifest's `secret_ref` as a pointer only.
- Read-only scopes plus a tool whitelist limit the damage if a token or the prompt flow is compromised.

### Gaps
- No authoritative standard for key management was found; this advice comes from vendor and community sources.
- MongoDB Atlas client-side field-level encryption was not researched.
