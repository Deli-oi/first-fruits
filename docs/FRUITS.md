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

## Accounts and signing in

People sign in with an email and a password. The page served by the backend shows a sign-in form to any
window that has no sign-in, and it opens a cookie (`ff_session`, HttpOnly, SameSite=Lax, Secure on https)
that lasts 30 days. Only a hash of the cookie is stored, and passwords are stored as scrypt hashes.

- **The owner** signs in from two Railway variables, like every other setting: `OWNER_EMAIL` and
  `OWNER_PASSWORD` (10 or more characters), and optionally `OWNER_NAME`. The server applies them at every
  start. Changing the password variable and redeploying changes the password and ends older sign-ins.
  A bad value is reported in the log and ignored; it never stops the app. The old `/go/<API_TOKEN>` link
  still works too, so nobody is locked out.
- **Another person** is created by the owner: `POST /admin/users` with `user_id`, `name`, `email` and a first
  `password` (10 or more characters). They can change it from Account. They see only the Fruits screen. Their
  fruits, briefing and connections are theirs alone, and the owner's issue, quiz, tasks and voices answer them
  with 403.
- **Too many wrong guesses:** 5 per email in 15 minutes locks that email, and 20 per address locks the address.
  The count is in memory and resets on a restart.
- **Changing a password** ends every other sign-in of that person. Deleting a person ends all of theirs and
  destroys their connections' key.
- Wrong email and wrong password give the same answer, and both take the same time to check.

## One set of keys for everyone

`GEMINI_API_KEY` and the Fish keys are server settings. Accounts never see or supply a key; they use the
owner's. Where each is spent:

- **Gemini:** only in the 05:40 briefing, one call per fruit that has an ask, plus one for the day note. A person
  can hold at most the four catalog fruits, so at most five calls per person per morning.
- **Fish (Jarvis, Read to me):** only on the owner's routes, which other accounts cannot reach.
- There is no spending cap or per-person budget yet. Watch the Gemini dashboard as people are added.

## Running people

`GET /admin/users` lists people (never their hashes). `POST /admin/users/{id}/token` rotates a person's old
API-style token, which still works as a bearer for scripts. `DELETE /admin/users/{id}` removes a person, their
fruits, briefings and sessions, and destroys their key.

## Not done, or not checked

- **A real morning.** The 05:40 job has not run on Railway yet. Check `fruit_briefings` in Atlas the
  morning after deploying, and that the skip note is empty.
- **The Mongo store against real traffic.** The collections and indexes exist on Atlas (checked), and the
  code is tested against an in-memory copy and not against a live write.
- **Google sign-in with real credentials**, **Gmail over IMAP with a real app password**, and **a real
  calendar link.** Each is tested with the network faked.
- **Google verification.** More than 100 Google users needs brand verification for the Calendar scope.
- **A setup screen for helpers.** The owner creates a person with the admin route; there is no screen for it, no
  password-reset email, and no self-service sign-up.
- **Sign-in in front of the old routes is untested against the real Atlas store** (tested in memory and in a browser).
- **Per-person tasks.** The day note uses the owner's task list only.
- **Legal.** Privacy policy, terms, written authorization for setting up someone's accounts: needs a lawyer.
