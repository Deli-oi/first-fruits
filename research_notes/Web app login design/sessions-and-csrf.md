# Cookie-based login sessions and CSRF for a same-origin SPA with a FastAPI JSON API

Research date: 2026-11-30. Research was cut short by a usage limit, so the JWT-vs-session, ASVS V3 (web frontend), uvicorn docs and "remember me" topics have gaps (noted below). Sources were fetched through a summarising fetch tool, so quotes are as returned by that tool, not read raw.

## 1. Session ID entropy, cookie attributes, opaque server-side sessions vs JWT

### Takeaway
Use an opaque random session token (at least 128 bits from a CSPRNG), stored server-side as a SHA-256 hash, delivered in a `__Host-` cookie with `Secure; HttpOnly; SameSite=Lax` (or Strict), `Path=/`, and no Domain. The sources reviewed contain no pro-JWT guidance for this case, but I did not retrieve a dedicated JWT-vs-sessions source (see Gaps).

### Cited Findings
- OWASP cheat sheet: session identifiers need at least 64 bits of entropy; self-generated IDs should use at least 128 bits from a CSPRNG; for secret verifiers "prefer 160 bits or more". No last-updated date shown on the fetched page. — [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- ASVS v5.0.0 req 7.2.3 (L1): reference tokens must be unique, from a CSPRNG, with at least 128 bits of entropy. — [ASVS v5.0.0 V7](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x16-V7-Session-Management.md)
- NIST SP 800-63-4 (63B, Sec. 5): session secrets must be at least 64 bits from an approved RBG, generated in direct response to an authentication event. — [NIST SP 800-63B-4 Sessions](https://pages.nist.gov/800-63-4/sp800-63b/session/)
- OWASP cookie attributes: Secure and HttpOnly are called mandatory. SameSite must be set explicitly, `Strict` (preferred) or `Lax`; don't rely on browser defaults. `__Host-` is "recommended for session IDs"; leave Domain unset; make Path as restrictive as possible. Example given: `Set-Cookie: __Host-SessionID=<value>; Secure; HttpOnly; SameSite=Strict; Path=/`. — [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- NIST 63B-4 browser cookie requirements: HTTPS only (SHALL), minimum practical hostnames/paths, HttpOnly (should), `__Host-` prefix with `Path=/` (should), SameSite Lax or Strict (should), opaque value with no cleartext personal info (should). "Cookie expiration must not be relied on to enforce timeouts." — [NIST 63B-4 Sessions](https://pages.nist.gov/800-63-4/sp800-63b/session/)
- `__Host-` rule (MDN, page last modified Sep 1 2026): needs Secure, set over HTTPS, no Domain attribute, Path=/. Browsers without prefix support accept the cookie anyway. Max-Age takes precedence over Expires; with neither, it is a session cookie. — [MDN Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- MDN: Secure is ignored on localhost, so `__Host-`/Secure cookies work in local dev over http://localhost (per the page's statement that https requirements are ignored when set by localhost; I did not verify `__Host-` specifically on localhost in each browser). — [MDN Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- Server-side storage: OWASP recommends a public lookup identifier plus a secret verifier stored as a full SHA-256 hash, constant-time comparison. "A fast hash is sufficient for these random verifiers; password hashing algorithms are unnecessary." Don't store the raw verifier alongside its hash; log a salted hash of the ID, not the ID. — [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- OWASP: do not store tokens, session IDs, JWTs, refresh tokens in browser localStorage-type storage. NIST also says secrets should not be stored in HTML5 Local Storage. — [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html); [NIST 63B-4](https://pages.nist.gov/800-63-4/sp800-63b/session/)
- ASVS 7.4.1 (L1): after logout/expiry, further use must be blocked; reference tokens are invalidated on the backend, but self-contained tokens (JWTs) "need a revocation method". — [ASVS v5.0.0 V7](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x16-V7-Session-Management.md)
- ASVS 7.2.1: verify session tokens through a trusted backend. — [ASVS v5.0.0 V7](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x16-V7-Session-Management.md)
- OWASP Session cheat sheet has no dedicated JWT section and points to a separate JWT cheat sheet. — [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)

### Inferences
- Because ASVS ties JWTs to a revocation requirement and the app already needs a database for users, an opaque DB-backed session gives revocation, "sign out everywhere" and an active-sessions list essentially for free; JWTs would need a denylist table anyway, removing their statelessness benefit.
- Hashing: since tokens are random with 128+ bits, plain SHA-256 (no salt/slow hash) is adequate, per OWASP. Store `sha256(token)`, look up by hash.
- If the existing bearer-token API clients must keep working, they can be kept as a separate path, but then CSRF does not apply to them (see section 4) and they should be treated as separate credentials with their own lifetimes.

### Gaps
- OWASP's JSON Web Token cheat sheet URL I tried returned 404 (twice), and a web search hit the usage limit, so no direct JWT-vs-session citation beyond ASVS 7.4.1.
- Did not retrieve ASVS v5 V3 (cookie/CORS/CSP requirements) or the ASVS 4.0.3 cookie requirements.

## 2. Lifetimes, sliding expiry, remember-this-device, NIST reauthentication

### Takeaway
For a low-risk app, NIST AAL1 allows an overall (absolute) reauthentication timeout of up to 30 days with no inactivity timeout required, which supports a long-lived session for older users. OWASP's idle guidance (15-30 min for low-risk) is much stricter and is a conflict you must resolve with a documented decision (ASVS 7.1.1 asks you to document and justify deviations).

### Cited Findings
- NIST SP 800-63B-4 AAL1: overall timeout "SHOULD be no more than 30 days"; inactivity timeout "MAY be applied but is not required". AAL2: 24 h overall, 1 h inactivity (recommended). AAL3: 12 h overall (required), 15 min inactivity (recommended). — [NIST 63B-4 AAL](https://pages.nist.gov/800-63-4/sp800-63b/aal/)
- NIST: session activity resets the inactivity timeout; successful reauthentication resets both; the RP may warn before expiration; when either timeout expires the session SHALL be terminated. — [NIST 63B-4 Sessions](https://pages.nist.gov/800-63-4/sp800-63b/session/)
- NIST: bearer-token session secrets should not persist across application restarts or device reboots; proof-of-possession (device-bound) secrets may, but lifetime limits still apply. — [NIST 63B-4 Sessions](https://pages.nist.gov/800-63-4/sp800-63b/session/)
- OWASP: idle timeout 2-5 min for high-value apps, 15-30 min for low-risk apps; absolute timeout depends on usage, e.g. 4-8 hours for a full-day office worker. Enforce server-side; don't rely on browser closure since session restore can retain session cookies. — [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- OWASP: optionally regenerate the session ID periodically during an active session, with a brief overlap window for the old ID. — [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- ASVS 7.1.1 (L2): document inactivity timeout and absolute lifetime and justify deviations from NIST 63B re-authentication rules. 7.3.1/7.3.2 (L2): enforce inactivity and absolute timeouts based on risk analysis. — [ASVS v5.0.0 V7](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x16-V7-Session-Management.md)
- OWASP Authentication cheat sheet: remembered-device cookies are "risk signals, not substitutes for authentication"; example of requiring MFA only on the first login from a device; and of staying logged in for a day but requiring reauthentication for the profile page. — [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- ASVS 7.5.1 (L2): require full re-authentication before changing email, phone, MFA settings or recovery data. — [ASVS v5.0.0 V7](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x16-V7-Session-Management.md)

### Inferences
- A defensible low-risk design that matches NIST AAL1: absolute lifetime in the range of 30 days (hard cap), idle timeout either omitted or generous (e.g. 7-14 days) with sliding renewal on activity, cookie Max-Age set to match. I chose these numbers as a design suggestion, not from a source; the only sourced numbers are NIST's 30-day AAL1 cap and OWASP's 15-30 min idle for low-risk, and the latter would annoy older users, so the deviation should be recorded per ASVS 7.1.1.
- "Remember this device" can be implemented simply as one longer-lived session (the 30-day variant) selected by a checkbox, rather than a separate token type; shorter session (no Max-Age, or 12-24 h) for those who decline. Require password re-entry (or a fresh login) for sensitive actions (email/password change) regardless of session age.
- Sliding expiry: update `last_seen` at most once per N minutes (e.g. per hour) to avoid a DB write per request; keep the absolute cap non-sliding.

### Gaps
- No source found on typical idle/absolute values chosen for senior-user or consumer low-risk apps; the ranges above are judgement.
- Did not fetch NIST 63B-4 Sec 2.1.3 wording on whether the AAL1 30-day limit applies to "remember me" style persistence beyond the AAL page extract.

## 3. Rotation, fixation, revocation, sign out everywhere, active sessions list

### Takeaway
Issue a brand-new session token at every login and after any privilege/credential change, invalidate the old one, and offer revoke-others on password change plus a visible active-sessions list.

### Cited Findings
- OWASP: the session ID "must be renewed or regenerated by the web application after any privilege level change", including password changes; destroy the old ID to prevent fixation; use a different session ID/cookie name before and after authentication. — [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- ASVS 7.2.4 (L1): issue a new session token on every authentication, including re-authentication, and end the previous token. — [ASVS v5.0.0 V7](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x16-V7-Session-Management.md)
- ASVS 7.4.3 (L2): offer the option to end all other sessions after an authentication factor changes (password reset/change, MFA update). Note: ASVS says "offer the option", not "force". — [ASVS v5.0.0 V7](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x16-V7-Session-Management.md)
- ASVS 7.4.2 (L1): end all active sessions when an account is disabled or deleted. — [ASVS v5.0.0 V7](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x16-V7-Session-Management.md)
- ASVS 7.5.2 (L2): users can view their active sessions and end any or all of them, after re-authenticating with at least one factor. ASVS 7.4.5: administrators can end sessions for a user or all users. ASVS 7.1.2: document the concurrent-session policy. — [ASVS v5.0.0 V7](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x16-V7-Session-Management.md)
- OWASP: recommended to let users view active sessions, receive concurrent-logon alerts and terminate sessions remotely; multiple concurrent logons are a design decision. — [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- OWASP Authentication cheat sheet: require current password for password change; "Invalidate sessions after re-authentication and rotate tokens". It gives no explicit rule on notifying after a password change (only for email changes). — [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- OWASP CSRF cheat sheet: for login CSRF, replace the session after authentication to avoid fixation (and pre-sessions plus tokens in the login form). — [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

### Inferences
- For this app (low risk, older users), the simplest robust choice is: on password change/reset, keep the current (newly rotated) session and delete all others by default; this exceeds ASVS 7.4.3's "offer". On password reset via email link, delete all sessions.
- Active-sessions UI fields supported by the model: created, last seen, coarse device/browser from User-Agent, IP-derived hint, "this device" marker. Store only the hash of the token; show a separate non-secret session row id for revoke actions.
- Since the server never trusts a client-supplied ID at login (ignore any pre-existing session cookie, always mint new), fixation is avoided without pre-session handling; login CSRF is then handled by the Origin check in section 4.

### Gaps
- No source on how many concurrent sessions per account to allow; ASVS only requires documenting.

## 4. CSRF: is SameSite=Lax plus JSON enough?

### Takeaway
Per OWASP, SameSite is defense in depth and "does not replace a proper CSRF defense in most deployments", but it can suffice in narrow deployments with no state-changing GETs, no shared registrable domain with untrusted hosts, and Origin/Referer checks added. For a same-origin JSON SPA the practical stack is: SameSite Lax/Strict, no state change on GET, reject simple content types, verify Origin (and Sec-Fetch-Site), and optionally require a custom header.

### Cited Findings
- OWASP: "SameSite is useful as a defense-in-depth control but it does not replace a proper CSRF defense in most deployments." Narrow exception where SameSite alone gives reasonable defense, provided all hold: no shared registrable domain with hosts you don't control, no state-changing GET endpoints, and Origin/Referer checks as added protection. Otherwise pair with token or double-submit. — [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- Lax vs Strict (OWASP): Strict blocks cookies on cross-site requests including top-level navigations from external links (can break inbound links). Lax sends cookies on cross-site top-level navigations with safe methods. "If any state-changing operation in the application is reachable via a GET request, SameSite=Lax will not stop it." — [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- MDN: Lax cookies are sent cross-site only for top-level navigations with a safe method (not fetch(), subresources, iframes; excludes POST/PUT/DELETE). When Lax is the browser default (not set explicitly), a more permissive version also sends cookies on cross-site POST within two minutes of the cookie being set, so set SameSite explicitly. — [MDN Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- OWASP: "Do not use GET requests for state changing operations." — [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- Origin check (OWASP): if Origin present, it must match the target origin; Referer as fallback, matching full origin (so `example.org.attacker.com` fails). "Missing headers and Origin: null are not evidence of a same-origin request"; reject unless another defense succeeds. — [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- Custom request header: no token needed; browsers preflight requests with custom headers, so a header proves the request passed CORS preflight. Caveat: lax CORS (e.g. regex allowing subdomains) lets a subdomain takeover bypass it. — [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- Content-type: forms can send `application/x-www-form-urlencoded`, `multipart/form-data`, `text/plain` without preflight; "a simple mitigation is for the server or API to disallow these simple content types." — [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- Fetch Metadata: `Sec-Fetch-Site`; by default reject unsafe methods when it is `cross-site`. Origin verification must back it up because older browsers don't send these headers. — [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- XSS can defeat all CSRF mitigations; SameSite does not protect against client-side CSRF originating from same-origin JS. OWASP says to implement at least one mitigation from the Defense in Depth section. — [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- NIST 63B-4: POST/PUT requests must include a session identifier the RP verifies to protect against CSRF (this text, as returned by the fetch tool, reads as a CSRF-token-like requirement; the exact wording should be checked in the source before relying on it). — [NIST 63B-4 Sessions](https://pages.nist.gov/800-63-4/sp800-63b/session/)
- Login CSRF risk: attacker logs the victim into the attacker's account. — [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

### Inferences
- A FastAPI middleware for unsafe methods (POST/PUT/PATCH/DELETE) that (a) requires `Content-Type: application/json` (reject form types), (b) checks `Origin` equals the app's public origin (fallback Referer; reject if both absent unless Sec-Fetch-Site is `same-origin`), and (c) optionally requires a custom header like `X-Requested-With` would satisfy the OWASP "narrow deployment" conditions. This includes the login endpoint (login CSRF).
- Keep all GETs read-only (including logout: use POST, not a GET link). Lax then adds no hole through top-level navigations. If a magic-link or email-confirmation GET is needed, it should only render a page that then performs a POST.
- Choose Lax over Strict if users arrive from emailed links (Strict would show them logged out on first navigation); Strict is acceptable if the SPA shell handles a quick reload. This is a trade-off from the sourced Lax/Strict behaviour, not a sourced recommendation.
- Whether to add a classic CSRF token: the sources say SameSite alone is acceptable only in narrow cases and that tokens are the default recommendation; with Origin + Sec-Fetch-Site + content-type + custom header, the stack is multiple independent layers, but this is my judgement.
- Existing bearer-token requests carry no ambient credential, so are not CSRF-able; the CSRF check should only gate requests authenticated via the cookie.

### Gaps
- Did not retrieve a modern independent source (e.g. web.dev, Chrome docs, PortSwigger) on Lax edge cases, "same-site" vs "same-origin" (sibling subdomain risk), or browser support/dates for Sec-Fetch-Site.
- Did not verify the NIST CSRF sentence directly.

## 5. Same-origin SPA specifics: CORS, CSP, reverse proxy on Railway

### Takeaway
A same-origin SPA needs no CORS at all; remove the `*` wildcard (or lock to an explicit list). `*` cannot carry cookies per the spec, but combining wildcard-like permissive settings with credentials is a real risk if someone later enables credentials or reflects Origin. Behind Railway, trust X-Forwarded-Proto so scheme/redirects are correct and Secure cookies work.

### Cited Findings
- FastAPI docs: `allow_origins=["*"]` excludes anything involving credentials (cookies, Authorization with bearer tokens); `allow_credentials` defaults to False; with `allow_credentials=True`, none of allow_origins, allow_methods, allow_headers can be `["*"]`; all must be explicit. — [FastAPI CORS](https://fastapi.tiangolo.com/tutorial/cors/)
- OWASP CSRF: lax CORS (subdomain regex) can allow a subdomain takeover to bypass the custom-header defense. — [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- OWASP CSP: combined baseline for a same-origin SPA (assembled by the fetch tool from the page's examples, not a single published policy): `default-src 'none'; script-src 'self'; connect-src 'self'; img-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'; form-action 'self';`. Nonce-based `script-src 'nonce-{RANDOM}' 'strict-dynamic'` is the stricter option. CSP is a "second layer" and not a substitute for secure coding. `frame-ancestors` must be a header. — [OWASP CSP Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html)
- Railway edge: `X-Forwarded-Proto` always indicates `https`; `X-Real-IP` carries the client IP; `X-Forwarded-Host` carries original Host; X-Forwarded-For is not mentioned in these docs. Inbound traffic is TLS 1.2+; HTTP on port 80 is 301-redirected to HTTPS, and plain POSTs are converted to GET on redirect. — [Railway Specs and Limits](https://docs.railway.com/networking/public-networking/specs-and-limits)
- FastAPI behind a proxy: the server does not trust forwarded headers by default; `--forwarded-allow-ips="*"` trusts all IPs, to be used only when only the proxy can reach the server. Without trust, generated redirect URLs can use the internal scheme/host. The page text mentions `--proxy-headers` in one place but its examples use `--forwarded-allow-ips`; verify on your version. — [FastAPI Behind a Proxy](https://fastapi.tiangolo.com/advanced/behind-a-proxy/)
- MDN: Secure cookies are only sent over https (except localhost). — [MDN Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

### Inferences
- Current state (`origins *` + bearer token): with `*`, browsers won't send cookies cross-origin, and Starlette's CORSMiddleware doesn't permit credentials with `*`, so cookies are not directly exposed by the current setting. The real risks are (1) someone later adding `allow_credentials=True` plus an echoed/regex origin, and (2) bearer-token endpoints readable cross-origin if tokens leak. For a same-origin SPA the simplest fix is to drop CORSMiddleware entirely in production (or list the dev origin only), which also removes the CORS-preflight dependency that makes the custom-header CSRF defense meaningful.
- The Origin check should compare against the public origin from config (e.g. `https://yourapp.up.railway.app` or custom domain), not against `request.url`, unless forwarded headers are trusted.
- On Railway, the app is only reachable through the Railway edge (that is my understanding but I did not find a doc statement in the pages fetched), so `--forwarded-allow-ips="*"` is acceptable there; a safer approach is to set the cookie's Secure flag unconditionally (do not derive it from the request scheme) so a misconfigured proxy-header trust cannot downgrade it.
- Starlette sets cookies via `response.set_cookie(key, value, max_age, path="/", secure=True, httponly=True, samesite="lax")`; the `__Host-` prefix just requires the name, Secure, Path=/ and no domain. (From general knowledge of Starlette's API, not a fetched source.)
- Local dev over http://localhost: per MDN, Secure is ignored on localhost so the same cookie settings work; if developing against a non-localhost http host, a `__Host-` cookie would be rejected.

### Gaps
- Uvicorn docs fetch failed (DNS error), so the `FORWARDED_ALLOW_IPS` default (believed to be 127.0.0.1) and the Starlette `ProxyHeadersMiddleware` behaviour are unverified.
- No Railway doc found that says the container is reachable only via the proxy.
- ASVS V3 (frontend security) fetch failed due to the usage limit, so cookie/CORS/CSP ASVS IDs are not cited.

## 6. Logging out

### Takeaway
Delete the server-side session row, then clear the cookie with matching attributes; deleting the cookie alone does not invalidate a stolen copy.

### Cited Findings
- OWASP: provide a visible logout reachable from every page; invalidate the session at least server-side; "deleting a cookie alone does not invalidate a stolen copy of the session ID"; all session IDs belonging to the same logical session (including rotations/grace periods) must be revoked together; `Clear-Site-Data` (e.g. `"cache", "cookies", "storage"`) at logout. — [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- OWASP: use `Cache-Control: no-store` on responses containing session identifiers or sensitive session data. — [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- ASVS 7.4.1 (L1) block further use after logout; 7.4.4 (L2) easy, visible logout on every authenticated page. — [ASVS v5.0.0 V7](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x16-V7-Session-Management.md)
- NIST 63B-4: session secrets must be erased/invalidated at logout; should provide an easily accessible logoff. — [NIST 63B-4 Sessions](https://pages.nist.gov/800-63-4/sp800-63b/session/)
- MDN: Max-Age of zero or negative expires the cookie immediately. — [MDN Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

### Inferences
- Implement `POST /logout`: delete the session row by token hash, respond with `Set-Cookie: __Host-session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax` (must match the original name/path/attributes so the browser overwrites it), and optionally `Clear-Site-Data: "cookies"`. The SPA should also drop any in-memory user state and any legacy bearer token in storage. Make logout idempotent (succeed even if the session is already gone).
- Add a periodic purge of expired session rows.

### Gaps
- Clear-Site-Data browser support and its interplay with `__Host-` cookies were not verified.
