# Fruits

A fruit is a per-user connector: one source the app reads for a person, plus a plain-text ask that
says how its output is used. Design and reasons: `PLAN.md`, `docs/DECISIONS.md` ("Fruits: ...").

## Where things are

| Piece | File |
|---|---|
| What a fruit is | `backend/app/fruits/schema.py` |
| Fruits a person can add | `backend/app/fruits/templates.py` |
| Code that fetches each kind | `backend/app/fruits/handlers/` and `registry.py` |
| The morning run (read-only, skip and continue) | `backend/app/fruits/runner.py` |
| Turning output into sections by the ask | `backend/app/fruits/compose.py` |
| The saved briefing and the 05:40 job | `backend/app/fruits/briefing.py`, `schedule.py` |
| Encrypted per-person credentials and the access log | `backend/app/fruits/connections.py` |
| Google Calendar sign-in | `backend/app/fruits/google_oauth.py` |
| Accounts and tokens | `backend/app/fruits/users.py` |
| Routes | `backend/app/fruits/routes.py` |
| The screen | `preview/template.html` (the Fruits view) |
| Gemini | `backend/app/gemini.py` |

## What has to be set before it does real work

| Variable | Why | Status on 30 Nov 2026 |
|---|---|---|
| `GEMINI_API_KEY` | summaries and the Bible blurb. Use a paid-tier key | not set in Railway; briefings hold raw output until it is |
| `TOKEN_ENC_KEY` | encrypts connections | the handover says it is set; not checked from here |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | Google Calendar sign-in. Needs a Google Cloud OAuth client; `GOOGLE_REDIRECT_URI` is `https://<host>/connect/google/callback` | not set; the button says so |

## Adding a new kind of fruit

1. Write a handler with `preflight(manifest)` (return a reason if the source cannot be reached, else
   `None`) and `run(manifest)` returning `FruitOutput`. Read-only, and never log a secret.
2. Add it to `registry.py` and a template to `templates.py`.
3. Add a test with the source faked. Add it to `tests/test_startup.py` if it adds a route or job.

## Running people

The owner token (`API_TOKEN`) is the admin. `POST /admin/users` creates a person and returns their
token once. They get only their own fruits, briefing and connections. `DELETE /admin/users/{id}`
removes them and destroys their key.

## Not done, or not checked

- **A real morning.** The 05:40 job has not run on Railway yet. Check `fruit_briefings` in Atlas the
  morning after deploying, and that the skip note is empty.
- **The Mongo store against real traffic.** The collections and indexes exist on Atlas (checked), and the
  code is tested against an in-memory copy and not against a live write.
- **Google sign-in with real credentials**, **Gmail over IMAP with a real app password**, and **a real
  calendar link.** Each is tested with the network faked.
- **Google verification.** More than 100 Google users needs brand verification for the Calendar scope.
- **A setup screen for helpers.** Today the owner creates a person with the admin route and gives them the
  token; there is no screen for that, and no per-person link like `/go/<token>`.
- **Per-person tasks.** The day note uses the owner's task list only.
- **Legal.** Privacy policy, terms, written authorization for setting up someone's accounts: needs a lawyer.
