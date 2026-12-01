# Web app login design: standards and sign-in methods for older non-technical users

Research date: 2026-11-30. Labels used: [REQ] = normative requirement in a standard; [REC] = recommendation in a standard/guide; [JUDGMENT] = my inference. Caveat: page content was read through a summarising fetch tool, not verbatim, so exact quotes/section numbers should be spot-checked before being quoted in a final report.

## 1. Which authenticator types and assurance levels do the standards describe; password-only vs MFA for low-risk personal data?

### Takeaway
NIST SP 800-63B-4 (final, July 2025) allows a password alone at AAL1 (with a 15-character minimum), and ASVS 5.0 makes MFA (or a combination of single-factor mechanisms) a Level 2 expectation, not Level 1. For a small app with low-risk personal data, password-only (or equivalent single-factor) is defensible at NIST AAL1/ASVS L1, but both standards push toward offering MFA/phishing-resistant options.

### Cited Findings
- NIST SP 800-63-4 is final: CSRC lists it as July 2025, superseding 800-63-3; NIST news item created 15 July 2025, updated 11 Aug 2025. Four volumes (63, 63A, 63B authentication, 63C federation). — [NIST search summary / CSRC](https://csrc.nist.gov/pubs/sp/800/63/4/final); [Implementation Resources](https://pages.nist.gov/800-63-4-Implementation-Resources/)
- 63B-4 page read was stamped 26 Aug 2025. AAL1: single- or multi-factor allowed, verifiers SHOULD offer multi-factor options [REC]. AAL2: two distinct factors; verifiers SHALL offer at least one phishing-resistant option [REQ]. AAL3: phishing-resistant, non-exportable key. — [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Allowed at AAL1: password, look-up secret, out-of-band, single/multi-factor OTP, single/multi-factor cryptographic. Password alone is permitted at AAL1. — [NIST 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Password rules [REQ unless noted]: single-factor passwords min 15 chars; min 8 when used only inside MFA; verifiers SHOULD allow at least 64 chars; SHALL NOT impose composition rules; SHALL NOT require periodic change; SHALL check new passwords against a blocklist of common/compromised values; SHALL allow password managers and autofill; no knowledge-based/security questions; salted hash (salt >= 32 bits); rate-limit failures (generally no more than 100 consecutive failures). — [NIST 800-63B-4 s3.1.1, 3.2.2](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Reauthentication at AAL1: overall timeout SHOULD be no more than 30 days (inactivity optional). — [NIST 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- OWASP ASVS 5.0 V6 (read from the v5.0.0 repo file): 6.2.1 (L1) user-set passwords at least 8 chars, 15+ strongly recommended; 6.2.9 (L2) allow 64+ chars; 6.2.10 (L2) no forced periodic rotation; 6.1.1 and 6.3.1 (L1) rate limiting/anti-automation against credential stuffing and brute force, avoiding malicious lockout; 6.3.3 (L2) access requires MFA or a combination of single-factor mechanisms, at L3 one factor must be hardware-based and phishing-resistant. L2 apps "must force MFA" per section intro. — [ASVS v5.0.0 V6](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x15-V6-Authentication.md)
- ASVS 5.0 L3: 6.3.6 email must not be used as a single- or multi-factor mechanism; 6.3.8 valid users must not be discoverable from failed-auth responses. Passkeys named only as an example in the 6.3 intro. — [ASVS v5.0.0 V6](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x15-V6-Authentication.md)
- OWASP Authentication Cheat Sheet: passwords under 8 chars weak with MFA, under 15 without (citing NIST); allow 64+ chars; no composition rules; screen against breached lists (e.g. Pwned Passwords); avoid periodic rotation; MFA is "by far the best defense" and should be used "wherever possible" though audience may make enforcement impractical; generic login/reset error messages; throttle per account, keep recovery available when locked; no security questions. — [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) (undated page, current at fetch)

### Inferences
- [JUDGMENT] For low-risk personal data, NIST AAL1 and ASVS L1 do not require MFA; the "MFA by default" bar is ASVS L2. "Low risk" is a judgment the app owner must document; if data is sensitive (health, faith/giving records, children), aim for L2-style MFA via passkey or equivalent.
- [JUDGMENT] The ASVS 6.3.3 wording "MFA or a combination of single-factor mechanisms" means a passkey (device-possession plus local biometric/PIN) satisfies it with one gesture, which suits older users better than password + SMS.

### Gaps
- I did not read ASVS 5.0 section-intro level definitions verbatim; the "L2 must force MFA" line is from a summarised fetch.
- NIST 63B-4 text beyond ~200,000 chars (end of document) and Appendix B (syncable authenticators) not fully read.

## 2. Passkeys: platform support in 2026, sync, older-user evidence, Python/FastAPI library

### Takeaway
Passkeys are supported across all current major OS/browser stacks and sync via platform providers, but I found no usability study focused on older adults; the evidence on that group is indirect and mixed. py_webauthn (BSD-3, production/stable, v3.0.1 Sep 2026) is the obvious server library.

### Cited Findings
- passkeys.dev matrix (last updated 21 Sep 2026): synced passkeys from Android 9+, iOS/iPadOS 16+, macOS 13+, ChromeOS 129+; cross-device authentication Android 9+/iOS 16+; Safari autofill UI from 16.1; Chrome/Edge autofill UI 108+; Windows cross-device client from 23H2 and third-party credential managers from 25H2. Table parse was imperfect per the fetch tool. — [passkeys.dev device support](https://passkeys.dev/device-support/)
- NIST: syncable authenticators have inherently exportable keys, so SHALL NOT be used at AAL3, usable at AAL2 or below [REQ]. — [NIST 800-63B-4 s3.1.x / App. B](https://pages.nist.gov/800-63-4/sp800-63b.html)
- NIST: WebAuthn-style authenticators are phishing-resistant via verifier name binding; the document does not use the word "passkey" (that mapping is my inference). — [NIST 800-63B-4 s3.2.5](https://pages.nist.gov/800-63-4/sp800-63b.html)
- OWASP cheat sheet: relying parties should not assume keys are hardware-backed/non-exportable unless verified; passkeys described as often synced. — [OWASP Authentication CS](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- FIDO 2024 Barometer: passkey familiarity 57% (39% in 2022); FIDO says 17% of over-65s abandoned a purchase in the past month over a forgotten password (vs 42% overall), per a translated summary. — [FIDO Barometer 2024 PDF](https://fidoalliance.org/wp-content/uploads/2024/10/Barometer-Report-2024-Oct-29.pdf); [FIDO summary](https://fidoalliance.org/research-findings-consumer-trends-and-attitudes-towards-authentication-methods/)
- Google/Morning Consult 2025 survey as reported by Android Authority: older US users mostly still use passwords and 2FA; younger lean to passkeys and social sign-in. Secondary source. — [Android Authority](https://www.androidauthority.com/google-scams-survey-gen-z-passkey-3563937/)
- Irish older-adult study (arXiv 2502.11650, title "I'm 73, you can't expect me to have multiple passwords"): older adults show mistrust of cloud storage of passwords and cross-device sync; password-manager study, not passkeys. — [arXiv](https://arxiv.org/pdf/2502.11650)
- Regensburg field study on nudges: passkey adoption low; users most likely to switch at account recovery/registration; not age-specific. — [Regensburg PDF](https://epub.uni-regensburg.de/79370/1/3772318.3791425.pdf)
- USENIX SOUPS 2026 (Ramat et al.): passkey UX is inconsistent across websites, adding user cognitive load. — [USENIX](https://www.usenix.org/conference/soups2026/presentation/ramat)
- Authsignal (vendor blog, anecdotal): older users may be more open to passkeys than expected when benefits are explained. Low evidential weight. — [Authsignal](https://authsignal.com/blog/articles/what-issuing-and-verifying-millions-of-passkeys-has-taught-us-at-authsignal)
- Python library: py_webauthn (duo-labs, now with maintainers duolabs and IAmKale on PyPI), package `webauthn`, v3.0.1 released 25 Sep 2026, BSD-3-Clause, Python 3.10+, classifier "5 - Production/Stable", server-side WebAuthn, mypy-typed, ~1.1k GitHub stars, 647 commits; examples directory exists (FastAPI-specific example not confirmed). — [PyPI webauthn](https://pypi.org/project/webauthn/); [GitHub](https://github.com/duo-labs/py_webauthn)

### Inferences
- [JUDGMENT] Hardware/OS coverage is no longer the blocker; the risk is comprehension (what is a passkey, what happens on a new phone, which provider holds it) and recovery. Older users who share a device or switch phones with family help are the high-risk case.
- [JUDGMENT] Framework-agnostic library means FastAPI integration is just two endpoint pairs (registration/authentication options and verify) plus challenge storage; budget a small amount of integration work.

### Gaps
- No peer-reviewed usability study specific to older adults and passkeys found (searches for NN/g and university work returned nothing relevant). NN/g appears not to have a directly relevant article in the index I could reach.
- FIDO 65+ passkey awareness cross-tab not obtained (2025 World Passkey Day report and 2026 "State of Passkeys" report exist but age breakdown not read).
- Android/Chrome sync specifics (Google Password Manager, iCloud Keychain behaviour on non-Apple devices) beyond the matrix not verified; passkeys.dev did not name sync providers in the fetched text.

## 3. Magic links and emailed one-time codes

### Takeaway
They remove passwords and are easy to understand, but they are only as strong as the user's email account, are not phishing-resistant, and links are often consumed by corporate/security link scanners. Emailed codes avoid the scanner problem. NIST bans email as an out-of-band authenticator; OWASP's cheat sheet does not cover magic links as a login method.

### Cited Findings
- NIST 800-63B-4 s3.1.3.2: "Email SHALL NOT be used for out-of-band authentication" [REQ], citing interception and DNS rerouting risks. Emailed codes used to validate an address or for recovery are not authentication and are not covered by the ban. — [NIST 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- NIST: OTPs, out-of-band and manually entered outputs are not phishing-resistant [REQ wording: SHALL NOT be considered]. — [NIST 800-63B-4 s3.2.5](https://pages.nist.gov/800-63-4/sp800-63b.html)
- NIST recovery (s4.2): emailed recovery codes valid max 24 hours, at least six decimal digits, throttled; account recovery SHALL trigger a notification. — [NIST 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- ASVS 5.0: 6.3.6 (L3) email must not be used as an authentication factor; 6.5.1 single-use; 6.5.4 at least 20 bits entropy; 6.5.5 out-of-band requests max 10 minutes; 6.6.2 codes bound to the original request; 6.6.3 (L2) rate limiting on code entry (64-bit entropy suggested). — [ASVS v5.0.0 V6](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x15-V6-Authentication.md)
- OWASP Authentication Cheat Sheet: magic links/email OTP not covered as a login method; only email-change nonces and a generic "if that address is in our database" reset response. — [OWASP Authentication CS](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- Scanner problem: vendor and community reports that Microsoft Safe Links and similar scanners fetch single-use links before the human clicks; mitigations are an interstitial "confirm" button, redeeming only on POST/user action, or sending a code instead. Vendor/user reports, not standards. — [Descope](https://docs.descope.com/flows/use-cases/email-scanner); [Stytch](https://stytch.com/docs/b2b/guides/magic-links/protected-eml); [GuardLayer](https://www.guardlayer.io/blog/supabase-otp-expired-email-link); [Supabase discussion](https://github.com/orgs/supabase/discussions/41618)

### Inferences
- [JUDGMENT] Strict reading: email magic link/code is single-factor "possession of mailbox" and cannot reach AAL2 under NIST. For a low-risk app at AAL1-equivalent it is a recognised practical pattern, but cite it as an engineering tradeoff, not as standards-endorsed.
- [JUDGMENT] If used: prefer short code typed into the same browser session (binds to request, 6.6.2) over a link, or a link that lands on a confirm button; 10-minute expiry, single use, rate-limited, same-device binding.
- [JUDGMENT] Older users often share or forget email credentials; the whole account then falls with the mailbox. Email is also the recovery channel for every other method, so this risk exists regardless.

### Gaps
- Primary data on scanner prevalence not found (only vendor/forum reports).
- Phishing of emailed codes (real-time relay) described by NIST generally; no app-specific study found.

## 4. Social login (Google / Apple)

### Takeaway
Sign in with Google needs only openid/email/profile scopes, not Gmail access. Social login offloads authentication and recovery to a provider but creates dependency, privacy and comprehension tradeoffs, and Apple has a rule linking the two.

### Cited Findings
- Google OpenID Connect: scope must begin with `openid` then `profile`, `email`, or both; basic request `openid email`; `email` adds email and email_verified claims. No Gmail scopes mentioned or needed. — [Google OpenID Connect docs](https://developers.google.com/identity/openid-connect/openid-connect)
- OWASP: OAuth is an authorization framework; use OIDC for authentication; validate ID token issuer, audience, signature, expiry; identify linked accounts by `iss`+`sub`, not email; do not auto-link accounts on matching email; require an authenticated session to add/remove linked identities. — [OWASP Authentication CS](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- Apple (via fetch tool general knowledge, the Apple page itself was only a stub, so verify at Apple's App Review Guidelines 4.8): native iOS apps offering third-party login must offer an equivalent option such as Sign in with Apple; users can hide email behind a private relay address; name/email returned only on first authorization; verify identity token against Apple's published keys. — [Apple Sign in with Apple](https://developer.apple.com/sign-in-with-apple/get-started/) (low confidence on specifics)
- NIST 800-63C-4 covers federation; I did not read it. — [CSRC 63C-4](https://csrc.nist.gov/pubs/sp/800/63/c/4/final)

### Inferences
- [JUDGMENT] Tradeoffs: third-party account lockout/suspension risk; the user's Google/Apple security strength becomes the app's; older users may not remember which provider they used (duplicate accounts); some distrust "Google knowing" what they use; Apple relay emails break matching by email. The "no Gmail scopes" point is useful for reassuring users and for avoiding Google's sensitive/restricted-scope verification, but I could not fetch Google's scope-verification page to confirm that last point (hit a usage limit).
- [JUDGMENT] A web-only app is not bound by Apple rule 4.8, which concerns App Store apps.

### Gaps
- Google's sensitive/restricted scope verification policy not confirmed (fetch failed).
- No study found on older adults' comprehension of social login.
- Apple page content was minimal; guideline 4.8 wording not verified from primary source.

## 5. Evidence on what older adults can manage; most defensible default

### Takeaway
Direct evidence is thin: no passkey-specific older-adult usability study was found. What exists shows older adults are wary of password managers/sync and find 2FA hard when usability is poor, while still forgetting passwords. The most defensible default is a layered one that matches the standards.

### Cited Findings
- Qualitative study of adults 60+: usability remains a challenge for 2FA, and perceived usability is critical for adoption (reported via search summary; paper not opened). — search summary of [core.ac.uk PDF](https://core.ac.uk/download/372717429.pdf) (unverified detail)
- Irish older adults: mistrust of cloud password storage and sync. — [arXiv 2502.11650](https://arxiv.org/pdf/2502.11650)
- Google survey: older users stick with passwords and 2FA. — [Android Authority](https://www.androidauthority.com/google-scams-survey-gen-z-passkey-3563937/)
- NIST: verifiers SHALL allow password managers/paste and SHALL NOT force composition rules or rotation, both of which reduce burden on forgetful users. — [NIST 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Authentication CS: recovery must stay possible even when locked, no security questions. — [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)

### Inferences (all [JUDGMENT])
- Most defensible default: offer two or three paths on one screen and never force a single one: (a) email + long passphrase (15+ chars, allow paste, breach-list check, no rotation, generic errors, rate limiting), which is the fully standards-compliant AAL1 baseline; (b) passkey offered as an optional upgrade after first successful login (on a device that supports it, with plain wording such as "sign in with your fingerprint/face/phone PIN"); (c) Sign in with Google (and Apple if an iOS app) as optional, minimal scopes. Emailed one-time code as a fallback/recovery path, not the sole method, with a code rather than a link.
- Recovery matters more than the sign-in method for this audience: plan a human fallback (support contact/trusted contact) and notification emails; NIST 4.2 describes recovery codes and designated recovery contacts.
- Do not make passkey-only or magic-link-only the sole option until tested with real older users; run a small moderated test (5 to 8 users) as the evidence gap is real.

### Gaps
- No direct comparative study (passwords vs passkeys vs magic link vs social) with older adults located.
