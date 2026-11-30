# Fruits: plan

Status: Phase 1 (research, vision, ideation). Step 1 of 11 done. Nothing built yet.
Working on `main` (single developer). Not coursework.

## 1. Problem and vision

**Problem.** First Fruits builds the issue and the day plan from a fixed set of sources that are wired
in by hand (`backend/app/sources/`: Gmail, Calendar, Drive, GitHub, USCCB). When the day changes, or a
new source is wanted, the code has to change.

**Vision.** A **fruit** is our word for a connector. Each fruit pulls from one source and carries a
plain-text ask that says how its output is used and formatted. Every fruit feeds the same three
places: the daily issue, the day plan, and the tasks. The issue is pitched to what you are doing
today, and the tasks line up with the day.

**Stakeholders.** Eli, now. Other people later, which is when credentials and permissions matter more.

### Fruits for now

- **Bible fruit (custom).** A script fetches the day's Mass reading (the USCCB code already does this).
  The 05:37 scheduled task then writes a short AI blurb on how to apply it today. The script only
  fetches; the AI part stays in the scheduled task, as it is now.
- **Existing sources as fruits:** Gmail, Calendar, Drive, GitHub, moved onto the fruit shape.
- **Coursework fruit (stub).** Placeholder for an LMS connector or an export of assignment due dates.
  Marked unbuilt. No design work yet.

### Constraints that carry over

- The backend never calls an AI API. Claude Code and Eli's Claude account do the thinking now; a
  Gemini API key that calls fruits itself comes later. A fruit definition must not depend on
  Claude-only features.
- The 05:37 scheduled run cannot answer a permission prompt. So fruits it reads are **read-only**, and
  a failing fruit is skipped and recorded, never allowed to stop the run.
- The end-of-day voice notes may need permission to write, for example to Calendar. That is allowed,
  but only in the evening flow and only with approval.

### Not doing (for now)

- No marketplace.
- No fruit that sends, deletes or edits anything in the morning flow. Writes are limited to the
  evening voice-note flow above, with approval.
- No backend call to Claude.

### Future (wanted, not scheduled)

- A fruit marketplace.
- Other people's fruits, with per-user credentials.
- Gemini API key calling fruits directly.
- A real coursework fruit (LMS connector or due-date export).

## 2. Research

Done 30 Nov 2026. Full report: `reports/Fruit connector design research.md`. Notes behind it are in
`research_notes/Fruit connector design research/`. Reuse options are in `references/open-source.md`.

**Why build this anyway**
- No platform studied (n8n, ChatGPT, Claude, MCP) has a per-connector field for how its output is used
  and formatted. The plain-text `ask` on each fruit is ours to own, and it is cheap: the backend stores
  and returns it.
- All four agree on the rest: tools with typed inputs, advisory read-only hints, and credentials stored
  apart from the connector definition. So a fruit should copy MCP's shape and n8n's separate, testable
  credential type.
- MCP hints are advisory by the spec's own wording. The 05:37 read-only guarantee has to come from our
  runner (load only `mode: read` fruits, read-only scopes), not from labels.
- A manifest in MCP shape plus a small backend loop works for Claude now and a Gemini API key later,
  without relying on the Gemini SDK's experimental MCP helper.

**Unverified, to settle before building:** how scheduled Claude tasks treat "needs approval" tools when
nobody is there (a quick test with one read-only connector would settle it); whether Claude uses MCP
`instructions` and annotations; Gemini function-name and tool-count limits; the `mcp` 2.x migration.
