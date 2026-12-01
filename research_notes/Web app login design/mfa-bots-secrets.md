# MFA for older users, bot/credential-stuffing protection, and secrets management (research notes, compiled 2026-11-30)

Note: sources were fetched via a summarizing fetch tool, so quotes are as relayed by that tool; verify load-bearing quotes against the originals before citing in a final report.

## 1. MFA options for older non-technical users; what NIST 800-63B-4 and OWASP say about when MFA is warranted

### Takeaway
NIST and OWASP both treat MFA as baseline for anything sensitive. NIST allows single factor only at AAL1 and requires two factors at AAL2. SMS is "restricted" (still allowed with caveats) and email must not be used as an out-of-band authenticator. Older-adult research is qualitative: it shows adoption is blocked by design and availability rather than inability, but I found no hard success-rate figures. For an app that can read someone's email and calendar, MFA (or passkeys with user verification) is warranted. For a low-risk personal briefing app it is optional but should be offered.

### Cited Findings
- NIST SP 800-63B (the 800-63-4 revision, web version dated 26 Aug 2025, supersedes the earlier 800-63B): AAL1 permits single-factor but verifiers should offer multi-factor options; AAL2 requires two distinct factors and must offer at least one phishing-resistant option; AAL3 requires a non-exportable phishing-resistant cryptographic authenticator. Federal agencies must choose at least AAL2 when personal information is made available online. — [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- NIST: PSTN (SMS/voice) out-of-band is "restricted": verifiers must offer alternative authenticator types, and should weigh risk signals such as SIM change or number porting. NIST may change the restricted status. — [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- NIST: "Email SHALL NOT be used for out-of-band authentication." Email confirmation codes used only to validate an address are not affected. Manually entered OTPs are not phishing-resistant. — [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- NIST: Syncable authenticators (the passkey category) have exportable keys; they are barred at AAL3, and NIST recommends enforcing AAL2 requirements on access to the sync fabric. (Appendix B detail was not readable in my fetch.) — [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- NIST recovery: for accounts without identity proofing, recovery requires a saved recovery code, issued recovery code, or recovery contact. Saved codes need at least 64 random bits. Issued codes are valid 10 minutes (text/voice) or 24 hours (email). Subscribers must be able to set at least two recovery addresses, and any new authenticator or recovery event must trigger a notification via an independent channel. — [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- NIST: "recovery contact" is a recognized recovery mechanism, which is the closest official footing for a "trusted-contact approval" design. — [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- NIST: at most 10 consecutive failed activation attempts for an authenticator before disabling (and "allow at least 10 entry attempts" usability guidance); out-of-band secrets expire in 10 minutes; passwords: min 15 chars if single-factor (8 if used only inside MFA), no composition rules, no periodic rotation, blocklist check, paste/password managers allowed. — [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html). Note: the first fetch summary also mentioned a "100 failed attempts" figure; the later passage says 10 for activation attempts. These may refer to different provisions; verify in the original.
- OWASP MFA Cheat Sheet: "Require some form of MFA for all users" and for admin/high-privilege users; login is the most important place; also consider sensitive actions (change password/email, disable MFA). — [OWASP MFA Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- OWASP: prefer phishing-resistant FIDO2/WebAuthn; TOTP is the standard offered option though phishable; SMS is restricted ("Do not use SMS for high-value or PII-handling applications"; if SMS is the only option, document the risk acceptance); email is the weakest and debated as a factor; security questions are not acceptable. — [OWASP MFA Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- OWASP: passkeys count as MFA only with user verification (PIN/biometric); presence-only touch is not a second factor; validate the UV flag server-side. Risk-based MFA can reduce prompt frequency, but risk signals must not be spoofable and fallbacks must not be weaker than the primary method. Recovery: single-use recovery codes, multiple enrolled factors, no bypass, reauthenticate with an enrolled factor, notify out-of-band on factor changes. — [OWASP MFA Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- SMS risk: CISA's 2022 phishing-resistant MFA fact sheet ranks SMS/voice lowest, "vulnerable to phishing, SS7, and SIM swap attacks." — [CISA fact sheet (PDF)](https://cisa.gov/sites/default/files/publications/fact-sheet-implementing-phishing-resistant-mfa-508c.pdf). A Dec 2024 CISA mobile guidance reportedly says not to use SMS as a second factor, but aimed at highly targeted people (secondary report only: [WorkOS summary](https://workos.com/guide/sim-swapping-attack) / search results; primary not fetched). TOTP is immune to SIM swap but not phishing-resistant (same secondary sources).
- Older adults and 2FA: a qualitative study of ten adults aged 60+ (Das et al., think-aloud with hardware tokens) found adoption is held back by a feedback loop (organizations avoid offering 2FA because of low acceptance, so users never get used to it) and that concerns are fixable via design changes, age-friendly instructions, risk communication and assistance. — [Non-Inclusive Online Security: Older Adults' Experience with 2FA (Univ. of Hawaii ScholarSpace)](https://scholarspace.manoa.hawaii.edu/items/3fe2dd1f-e420-4873-83c6-0820daf81580/full) (page itself was blocked in my fetch; details come from a search-result snippet)
- A 2025 Norwegian observational study (Bong and Li, OsloMet) watched older adults perform 2FA to find usability problems; findings not retrieved. — [SciTePress 2025](https://scitepress.org/publishedPapers/2025/132065/pdf/index.html)
- Older adults showed higher mistrust of cloud storage of passwords and cross-device sync in a password-manager study of 26 adults over 60; low password manager adoption and incomplete mental models in Irish older adults (2025). Relevance to passkeys is by analogy only. — [Irish older adults, arXiv 2502.11650](https://arxiv.org/pdf/2502.11650)
- Smartphone authentication: older participants were 2-3 seconds slower and preferred easy-to-remember, low-dexterity schemes. — [Waterloo SOUPS 2016 poster](https://cs.uwaterloo.ca/~uhengart/publications/soups16_poster.pdf)

### Inferences
- Risk tiering: a low-risk briefing app with only its own content maps roughly to AAL1 (password plus breach check plus throttling, MFA offered). An app holding OAuth access to someone's mailbox and calendar is effectively a gateway to an email account (password-reset hub), so treat it as AAL2-equivalent: require a second factor or passkey, at least at enrollment of the Google/Microsoft connection and on new devices.
- For non-technical older users, the likely best-fit ordering is: passkey (device biometric/PIN, no codes to type) as primary, with TOTP or app-based fallback plus printed recovery codes; SMS only as a documented, last-resort fallback; email OTP only as a sign-in link/verification (not a counted second factor under NIST). A trusted-contact (recovery contact) flow suits recovery rather than every login.
- Step-up (risk-based) MFA, requested only on new device or sensitive action, lowers friction while staying within OWASP guidance.

### Gaps
- No quantitative success/completion rates for older adults by method (TOTP vs SMS vs passkey vs hardware key) were found; the Das and Bong/Li full texts were not read.
- No usability study specifically on passkeys with older adults was found.
- No research or standard specifically evaluating trusted-contact approvals as a login second factor (only NIST's recovery-contact concept).
- NIST Appendix B (syncable authenticators at AAL2) and Sec. 3.2.2 throttling were not read; the sp800-63B page was truncated.

## 2. Bot and credential-stuffing protection

### Takeaway
OWASP puts MFA first, then layered defenses: breached-password checks, device fingerprinting, graduated throttling that is not IP-only, and CAPTCHA only for suspicious logins. Turnstile is free, WCAG 2.2 AA (self-declared), and mostly invisible, making it the lowest-friction option for older users. Server-side verification is mandatory.

### Cited Findings
- OWASP: "MFA is by far the best defense against the majority of password-related attacks"; use step-up MFA on risk signals (new device, location, suspected bot). — [OWASP Credential Stuffing Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html)
- OWASP: device fingerprinting mismatch can trigger extra authentication, but client data can be spoofed so use as one layer; let users view device history. — [OWASP CS cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html)
- OWASP: CAPTCHAs "are not perfect" and can be broken by services; show only on suspicious/high-risk logins. IP blocking alone should not be the sole defense; use graduated responses, consider short bursts and long windows, add delays. Check new passwords against breached lists (e.g. Pwned Passwords). Blocking no-JavaScript visitors hurts screen-reader accessibility. — [OWASP CS cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html)
- Cloudflare Turnstile: modes are Managed (checkbox only when risk warrants), Non-interactive, Invisible; uses background checks (proof-of-work etc.), no puzzles for most users; WCAG 2.2 AA claimed; doesn't access form entries. — [Cloudflare Turnstile docs](https://developers.cloudflare.com/turnstile/)
- Turnstile server validation is mandatory ("client-side widget alone does not protect your forms"); tokens valid 300 s, single use, with eventual-consistency caveat on replay detection. — [Turnstile server-side validation](https://developers.cloudflare.com/turnstile/get-started/server-side-validation/)
- Turnstile Free plan: no cost, up to 20 widgets, unlimited challenges. — [Turnstile plans](https://developers.cloudflare.com/turnstile/plans/)
- reCAPTCHA free tier reportedly cut from 1M to 10,000 assessments/month (one vendor dates it April 2026, another early 2025, dates disputed); hCaptcha free tier reported (up to 1M requests/month in one source), Pro reported at $99/month annually. All from vendor/competitor blogs, unverified against official pages. — [reCAPTCHA pricing blog](https://www.phpcaptcha.org/recaptcha-pricing), [Prosopo comparison](https://prosopo.io/blog/best-captcha/)
- Accessibility commentary (competitor-sourced): reCAPTCHA v2 audio/image challenges are hard; hCaptcha claims WCAG 2.2 but critics say its text alternative was removed; Turnstile's accessibility claim is self-declared without a published third-party audit. — [Friendly Captcha on reCAPTCHA accessibility](https://friendlycaptcha.com/insights/recaptcha-accessibility/), [W3C, Inaccessibility of CAPTCHA](https://www.w3.org/TR/turingtest/Overview.html)

### Inferences
- A sensible stack for this app: per-account and per-IP throttling with progressive delay (not hard lockout, which enables denial of service against elderly users), breached-password check, Turnstile in Managed mode on login/signup/reset endpoints, notification email on new-device login, and step-up MFA when risk signals fire.
- Avoid image-puzzle CAPTCHAs for this audience; Turnstile Managed is the lowest friction. Privacy: Cloudflare says it processes only needed data; Google reCAPTCHA is likelier to be a privacy concern (inference; not sourced here).

### Gaps
- No independent study on older adults' CAPTCHA success rates found.
- Pricing figures not verified against official Google/hCaptcha pages.
- OWASP sheet has no concrete throttling numbers.

## 3. Secrets management and Railway

### Takeaway
Keep API keys and tokens out of the repo and the database, and inject them from host-level variables. Note that OWASP itself ranks environment variables as the weakest option versus a secrets manager, so for a small app, Railway variables (sealed for the most sensitive) are a pragmatic, acceptable choice but with the caveats below.

### Cited Findings
- OWASP Secrets Management: env vars are "not recommended unless the other methods are not possible"; prefer a secrets manager or in-memory injection; no secrets in code, config files, images or Docker ENV/ARG; automate rotation, revoke and rotate exposed secrets immediately; never log plaintext secrets; least privilege; separate prod and dev secrets; audit access. — [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- Railway variable types: service, shared (defined once per environment, shared to selected services via reference variables), reference (`${{ shared.KEY }}`), configuration, and Railway-provided. — [Railway variables guide](https://docs.railway.com/guides/variables)
- Railway sealed variables: value passed to builds and deployments but "never visible in the UI nor can it be retrieved via the API"; sealing is one-way; edited only via 3-dot menu, not Raw Editor; not returned by `railway variables` or `railway run`; not copied to PR environments, duplicated environments or services; excluded from sync diffs and integrations. — [Railway variables guide](https://docs.railway.com/guides/variables)
- Railway: variable changes are staged and need deploy to take effect. — [Railway variables guide](https://docs.railway.com/guides/variables)

### Inferences
- Sealed variables fit long-lived keys (encryption master key, OAuth client secret, session secret). Because sealed values aren't in `railway run` or PR environments, local dev and preview environments need separate, lower-privilege values (this also matches OWASP's prod/dev separation).
- Rotation plan: keep a key ID alongside data so a new key can be added without downtime (see section 5), and treat any value that appeared in logs or a repo as burned.

### Gaps
- Railway docs fetched do not say how regular (unsealed) variables appear in build/runtime logs, nor whether Railway keeps variable change history or audit logs. Unverified; check the Railway dashboard or docs search.
- Railway's behavior of showing non-sealed values in the UI to all project members (role-based access) was not confirmed.
- No Railway-native rotation tooling was found.

## 4. Per-user static API bearer tokens vs alternatives

### Takeaway
Long-lived static per-user bearer tokens are discouraged. Prefer sessions or short-lived tokens; if API access is needed, issue scoped, hashed, revocable personal access tokens. A single owner/admin token is defensible only for one trusted operator, stored as a sealed variable.

### Cited Findings
- OWASP REST Security: require API keys per request, but keys issued to third parties "are relatively easy to compromise" and shouldn't be relied on exclusively for sensitive resources; keys must never appear in URLs ("can be captured in web server logs"), use headers; validate `iss`, `aud`, `exp` on JWTs; maintain a denylist (via `jti`) for revoked tokens until expiry. — [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- OWASP MFA: alternate login paths such as APIs and mobile apps need the same protection as the main login; a static token bypasses MFA unless issued only after an MFA-protected login. — [OWASP MFA Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)

### Inferences
- Why avoid: a static token is a bearer secret that never expires, bypasses password, MFA, and device checks, and is easily leaked (logs, shell history, URL). It can't distinguish devices, and revocation is all-or-nothing.
- Alternatives, in order: (1) browser sessions only (HttpOnly, SameSite cookies, with absolute and idle timeouts); (2) short-lived access tokens with refresh rotation; (3) personal access tokens shown once, stored only as a hash (SHA-256 is fine for high-entropy random tokens), with scopes, expiry, last-used timestamp, and user-facing revoke list.
- A single owner admin token is acceptable for one technically capable owner, for automation (cron, webhook), if it is high-entropy, stored as a sealed Railway variable (not in DB), scoped to the minimum endpoints, rate limited, never in URLs, and rotated on a schedule. It should not be given to elderly end users.
- These are my synthesis; no source explicitly addresses "single owner admin token."

### Gaps
- No source fetched that directly lists personal-access-token best practices (e.g. GitHub's or OAuth 2.0 BCP RFC 9700); worth adding.

## 5. Per-user secrets that must live in the database, and how to protect them

### Takeaway
Third-party OAuth refresh tokens and app passwords must be stored (the app needs them offline) and so should be encrypted at rest with envelope encryption, with the master key held outside the database as a Railway variable.

### Cited Findings
- OWASP Cryptographic Storage: a DEK encrypts data and a KEK encrypts the DEK; the encrypted DEK can sit with the data and is useless without the separately stored KEK; store keys separately from data; where the KEK cannot be kept separate, the benefit is limited; use AES with 128-bit minimum (ideally 256) in authenticated modes (GCM/CCM preferred); rotate on compromise or after cryptoperiod and prefer re-encrypting existing data; or tag items with a key ID to keep multiple keys during migration; retain old keys for backups. — [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
- OWASP Secrets Management: don't store keys alongside the secrets they protect unless encrypted (envelope encryption); use AES-256-GCM or ChaCha20-Poly1305. — [OWASP Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)

### Inferences
- Practical design: a per-record (or per-user) random DEK encrypts the token with AES-256-GCM; the DEK is wrapped by a KEK read from a sealed Railway variable (with a `key_id` column to allow rotation). A database dump alone then reveals nothing. Caveat: an attacker who compromises the running app gets both, so also minimize OAuth scopes (read-only mail/calendar), support user disconnect (delete and revoke at provider), and never log tokens.
- Prefer OAuth refresh tokens over app passwords where possible, since they are scoped and revocable by the user from the provider.
- If a managed KMS is wanted later, it would replace the Railway-variable KEK (not researched here).

### Gaps
- No Railway-specific guidance on KMS integration or on backup/restore of the KEK was found; losing the KEK makes stored tokens unrecoverable, so the key must be backed up outside Railway.
- Google OAuth refresh-token policy (e.g. expiry for unverified apps in testing mode) not researched.
