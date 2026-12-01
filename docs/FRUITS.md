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

Design and reasons: `reports/Web app login design.md`. In short, a person signs in with an email and a
password and gets a session cookie. There are no per-person API tokens.

**Every key and token is a Railway variable.** `API_TOKEN` (the owner's own token), `GEMINI_API_KEY`, the Fish
keys, `TOKEN_ENC_KEY`, the Google client values, and the owner's `OWNER_EMAIL` and `OWNER_PASSWORD` are all
settings on the server. Nothing the app needs to run is created in the database, and no person is given a key.
The only secrets stored in the database are the ones a person hands over to connect a source (a Google
refresh token, an app password), and those are encrypted with `TOKEN_ENC_KEY`.

| Variable | Purpose |
|---|---|
| `OWNER_EMAIL`, `OWNER_PASSWORD` (15 or more characters), `OWNER_NAME` | The owner's sign-in. Applied at every start; unchanged if already current. Once you have signed in you can delete `OWNER_PASSWORD`, and nothing changes |
| `API_TOKEN` | The owner's token for the GitHub Pages copy, the iOS app and scripts. Never given to anyone else |
| `ENABLE_GO_LINK` | `true` by default. The old `/go/<API_TOKEN>` link puts a credential in a web address; set `false` once you sign in with a password |
| `PUBLIC_ORIGIN` | Only needed if the app is reached under a different address than its own Host |
| `SESSION_DAYS` | How long a sign-in lasts. Default 30 |

**Passwords.** Argon2id at OWASP's minimum cost (19 MiB, 2 passes). At least 15 characters, up to 200, no
other rules and no forced changes (NIST 800-63B-4). A new password is checked against Have I Been Pwned's
leaked-password list by sending only the first 5 characters of its hash; if that service is down, the
password is accepted and the miss is logged. A hash made with weaker settings is upgraded at the next
sign-in.

**The cookie.** `__Host-ff_session`: Secure, HttpOnly, SameSite=Lax, Path=/, no Domain, 30 days. Only a hash
of it is stored. A new one is made at every sign-in. In local development (`DEBUG=true`) it is a plain
`ff_session`, because the `__Host-` rules need https.

**Other sites.** Anything that changes data, and sign-in itself, must come from this site: the browser's
`Origin` has to match this address (or `PUBLIC_ORIGIN`), or the browser must say the request is same-origin,
and a body must be JSON. A request that carries its own `Authorization` header has no cookie to forge and
is exempt. CORS stays open for the GitHub Pages copy, but it never allows credentials.

**Wrong guesses.** 5 wrong tries per email and 20 per address in 15 minutes lock that email or address (the
address comes from Railway's `X-Real-IP`). Each wrong answer is slowed, up to 2 seconds. The counts are in
MongoDB, so a restart does not forget them. Wrong email and wrong password give the same answer and take the
same time.

**Forgotten passwords: the owner's reset link.** In Account, People, the owner makes a one-time link for a
person. It looks like `https://<host>/#reset=<secret>`; the secret is after the `#`, so no server or log sees
it. It works once, for 30 minutes, and only its hash is stored. The person opens it, types a new password
twice, and is then asked to sign in. The owner never learns the password. Using it ends their older
sign-ins. Issuing and using a link are written to the access log.

**People.** In Account, People: add a person (name, email, first password), make a reset link, remove a person.
They see only the Fruits screen. Their fruits, briefing and connections are theirs alone, and the owner's
issue, quiz, tasks and voices answer them with 403.

**Signing out.** Sign out ends this window; Sign out everywhere ends every sign-in of that person.

**Not built yet** (all in the report, in priority order): sign-in codes and password reset by email (needs an
email service, and Railway's cheaper plans block SMTP, so it would use an HTTPS email API such as Resend), a
second step for the owner, passkeys, bot protection, and a list of a person's active sessions.

## One set of keys for everyone

`GEMINI_API_KEY` and the Fish keys are server settings. Accounts never see or supply a key; they use the
owner's. Where each is spent:

- **Gemini:** only in the 05:40 briefing, one call per fruit that has an ask, plus one for the day note. A person
  can hold at most the four catalog fruits, so at most five calls per person per morning.
- **Fish (Jarvis, Read to me):** only on the owner's routes, which other accounts cannot reach.
- There is no spending cap or per-person budget yet. Watch the Gemini dashboard as people are added.

## Running people

`GET /admin/users` lists people (never their hashes). `POST /admin/users/{id}/reset-link` makes a one-time
reset link. `DELETE /admin/users/{id}` removes a person, their fruits, briefings and sessions, and destroys
their key. All three are owner-only, and the People screen uses them.

## Not done, or not checked

- **A real morning.** The 05:40 job has not run on Railway yet. Check `fruit_briefings` in Atlas the
  morning after deploying, and that the skip note is empty.
- **The Mongo store against real traffic.** The collections and indexes exist on Atlas (checked), and the
  code is tested against an in-memory copy and not against a live write.
- **Google sign-in with real credentials**, **Gmail over IMAP with a real app password**, and **a real
  calendar link.** Each is tested with the network faked.
- **Google verification.** More than 100 Google users needs brand verification for the Calendar scope.
- **Self-service sign-up and email.** The owner makes accounts and reset links by hand. Nothing is emailed.
- **Sign-in in front of the old routes is untested against the real Atlas store** (tested in memory and in a browser).
- **Per-person tasks.** The day note uses the owner's task list only.
- **Legal.** Privacy policy, terms, written authorization for setting up someone's accounts: needs a lawyer.
