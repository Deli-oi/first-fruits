# Open-source and hosted options for fruits

Checked 2026-11-30 (see `reports/Fruit connector design research.md` for sources and gaps).

| Option | License | Maturity | Decision |
|---|---|---|---|
| MCP Python SDK | MIT | 2.x, v2.3.0 (2026-10-02), ~25k stars | Use (likely). Read the 2.x migration guide and pin the version first |
| google-genai SDK | Apache-2.0 | Its MCP helper is labeled experimental | Use for the later Gemini loop; do not use the MCP helper. Pin below 3.0.0 |
| n8n | Sustainable Use License (source-available) | ~212k stars, weekly releases | Reference only: copy the ideas (one manifest, separate credential type with a test), not the code |
| Nango | Elastic License 2.0 | ~13k stars | Reference only. Bars offering it as a hosted service, which matters if other people join. Self-hosting terms unverified |
| Composio | MIT repo, hosted backend | ~31k stars | Reject: a third party would hold the credentials |
| Activepieces | Mostly MIT, enterprise folders separate | ~26k stars | Reject: oversized |
| Airbyte | Elastic License 2.0 (repo root) | ~22k stars | Reference only: its declarative YAML manifest is a good shape to borrow |
| Pipedream | Source-available, no commercial use | ~12k stars | Reject: Workflows shut down 2027-03-31 |
| Agent Skills `SKILL.md` frontmatter | Open spec | Widely used | Reference: reuse the `name` and `description` conventions |
