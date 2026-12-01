# Account recovery, password reset, email verification and transactional email for a small web app

Research date: 2026-11-30. All pages below were fetched on that date unless noted; prices are "as shown on the vendor page on 2026-11-30". Items marked UNCITED are from background knowledge and were not verified in this session.

## 1. Safe reset design (OWASP Forgot Password cheat sheet and NIST SP 800-63B-4)

### Takeaway
Generic response for every request, a long random single-use short-lived token stored only as a hash, rate limiting without account lockout, no auto-login after reset, and an email notice afterwards. NIST 800-63B-4 treats a forgotten-password reset as binding a new authenticator, and gives specific lifetimes for emailed codes (24 hours maximum).

### Cited Findings
- Return the same message for existing and non-existent accounts, and keep response times uniform (async send or identical code path, no early exit) — [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) (fetched 2026-11-30)
- Tokens must come from a cryptographically secure RNG, be "sufficiently long" (no number given), be tied to one user, be single use, and expire after "an appropriate period" (no duration given) — same OWASP page
- OWASP defers token storage to its Password Storage cheat sheet and names no algorithm; it does not explicitly say "store only a hash" in the fetched text — same OWASP page. NIST does require hashing for saved recovery codes (below).
- Rate limit reset requests per account (or CAPTCHA) and rate limit token guessing. Do NOT lock accounts because of forgot-password attempts — same OWASP page
- Do not build the reset link from the Host header (hard-code or validate the domain, use HTTPS). Set `Referrer-Policy: no-referrer` on the reset page — same OWASP page
- Do not change the account until a valid token is presented. Require the new password twice and apply the normal password policy — same OWASP page
- After a reset do not log the user in automatically. Offer or force termination of all existing sessions. After suspected compromise invalidate sessions and outstanding reset links/codes — same OWASP page
- Send a change-notification email that never includes the password. After suspected compromise notify all registered addresses — same OWASP page
- Security questions must not be the sole reset mechanism. When resetting MFA, rely on previously established evidence (e.g. saved recovery codes), not recently changed recovery details — same OWASP page
- NIST SP 800-63B-4 4.2: replacing a forgotten password is treated as binding a new authenticator (4.1.2.1), not account recovery. Every account recovery event must cause a notification to the subscriber — [NIST SP 800-63B-4 events/recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/) (fetched 2026-11-30; the page showed a render timestamp of 26 Aug 2025; the fetch tool summarised the section numbers, so check exact numbering against the original)
- NIST issued recovery codes: at least 6 decimal digits from an approved RBG; maximum validity 24 hours for email, 10 minutes for text/voice, 21 days postal (contiguous US), 30 days postal elsewhere; verification subject to throttling in 3.2.2; a new recovery address must be verified with a confirmation code; at least two recovery addresses must be allowed — same NIST page
- NIST saved recovery codes: at least 64 bits of entropy, stored hashed with an approved one-way function, invalidated after use with a replacement issued; replacement may be requested at any time and triggers a notification — same NIST page
- NIST recovery contacts: trusted associates receive issued recovery codes; windows may be extended by 24 hours; the CSP must let subscribers view and manage contacts and should send an annual reminder — same NIST page
- NIST at AAL2 requires two recovery codes from different methods, or one recovery code plus a bound single-factor authenticator, or repeated identity proofing — same NIST page
- NIST 3.1.3.1: email is barred as an out-of-band authenticator, but codes sent to validate an email address or issued as recovery codes are not authentication and are not affected by that ban — [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) (fetched 2026-11-30)
- Fetched NIST text did not address session handling after recovery; that guidance comes from OWASP.

### Inferences
- For a small app: 32 random bytes (256 bits) base64url, SHA-256 hash stored (a fast hash is adequate for high-entropy random tokens; this is an inference, not stated by OWASP), expiry 15 to 60 minutes (well inside NIST's 24-hour email maximum), single use, delete older tokens when a new one is issued.
- A strict reading of NIST puts a plain emailed reset link at the weak end for AAL2 accounts; for a low-risk app this is normally accepted, but recovery codes saved at signup would add a second independent method.
- Reset should also revoke all sessions and remember-me tokens, and send the notification to the old email if the email was changed recently.

### Gaps
- No exact token length or expiry value in OWASP. The 15 to 60 minute suggestion is my inference, not sourced.
- NIST's session handling after recovery was not found.

## 2. Email verification

### Takeaway
Verification is needed whenever email is the only recovery channel or is used to send anything sensitive. An unverified email means resets can go to the wrong person or be used to claim someone else's address.

### Cited Findings
- NIST requires a new recovery address to be verified by a confirmation code before it is established — [NIST 800-63B-4 events](https://pages.nist.gov/800-63-4/sp800-63b/events/)
- NIST states confirmation codes sent to validate email addresses are not authentication — [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Sending to unvalidated addresses raises bounce and spam-complaint rates; Google requires spam rate below 0.3% in Postmaster Tools — [Google sender guidelines](https://support.google.com/a/answer/81126) (fetched 2026-11-30)

### Inferences
- Use the same single-use hashed-token mechanism as reset, 24-hour expiry. Treat the address as "unverified" and do not send reset links to it until confirmed; changing the address should notify the old address.
- Risks of unverified emails (typos sending reset links to strangers, account pre-hijacking by registering someone else's email, bounces hurting sender reputation) are from background knowledge (UNCITED beyond the Google spam-rate point).

### Gaps
- OWASP's separate Authentication/Registration cheat sheet on email verification was not fetched.

## 3. Helper-assisted or in-person reset

### Takeaway
Best pattern: developer verifies identity, triggers a single-use short-lived reset link that goes to the user (or is opened on the user's device), and the user chooses the password; the helper never sees it. A temporary password is the weaker fallback and must be forced to change on first login.

### Cited Findings
- OneLogin advises sending a reset link so no temporary password is needed, with a link that expires and works once, a separate notification, and never putting a new or temporary password in the notice; if a temporary password is used there must be a way to confirm the user changed it — [OneLogin help-desk best practices](https://www.onelogin.com/learn/help-desk-password-reset-best-practices) (via search snippet, date not shown)
- Zendesk: admins send a reset email whose link lets the user choose the password, and it recommends self-service flows so admins never have access to passwords — [Zendesk](https://support.zendesk.com/hc/en-us/articles/4408831970202-Resetting-user-passwords) (via search snippet)
- Specops: verify the caller before the helpdesk resets; the organisation decides which identity checks are needed — [Specops](https://specopssoft.com/blog/helpdesk-password-reset-best-practices/) (via search snippet)
- Okta: whoever controls the link (e.g. a compromised mailbox) can reset the password — [Okta](https://okta.com/resources/whitepaper/enable-self-service-password-resets) (via search snippet)
- Research on older adults: many delegate password management to family or technical helpers, reducing cognitive load but introducing risk if helpers lack good security practice — [arXiv 2502.11650](https://arxiv.org/html/2502.11650v1) (via search snippet)
- NIST allows recovery contacts (trusted associates receive codes), with a manageable list and annual reminder, and allows application-specific methods such as agent interaction if risk-analysed and documented — [NIST 800-63B-4 events](https://pages.nist.gov/800-63-4/sp800-63b/events/)

### Inferences
- Recommended in-person flow with no email service: admin screen "Generate reset link" produces a one-time URL (token hashed in the DB, 10 to 30 minute expiry) shown as a QR code or opened on the client's own device; client types the new password; all sessions revoked; audit log entry records who issued it.
- Fallback: temporary password generated by the system, shown once, `must_change_password` flag blocking all other actions, short expiry. The helper still sees the credential, so log it and expire it.
- Identity checks for a developer helping a client: in person or a known video call, plus a prior shared secret or recovery code; do not rely on facts available to anyone who knows the person.

### Gaps
- I found no documented recovery designs from specific caregiver or older-adult products (e.g. family-account or caregiver apps). Search returned only general vendor helpdesk guidance and academic papers.

## 4. Transactional email services (prices as of 2026-11-30)

### Takeaway
Railway blocks SMTP on Free, Trial and Hobby plans, so a Railway app on those plans must use an HTTPS email API. Resend is the cheapest convenient start (3,000/month free, 100/day), Railway's own recommended option.

### Cited Findings
- Railway: "SMTP is only available on the Pro plan and above"; it is disabled on Free, Trial and Hobby "to prevent spam and abuse." Railway recommends HTTPS-API transactional services on all plans, calls Resend its recommended approach, and lists SendGrid, Mailgun and Postmark as working on every plan — [Railway outbound networking](https://docs.railway.com/networking/outbound-networking) (fetched 2026-11-30). It does not list particular blocked ports.
- Resend: free 3,000 emails/month, 100/day, 3 domains. Pro $20 for 50,000/month, $35 for 100,000, 10 domains, overage $0.90 per 1,000 ($0.0009 each) — [Resend pricing](https://resend.com/pricing)
- Resend Python: `pip install resend`; `resend.Emails.send({...})`; verify your domain before sending from it (`onboarding@resend.dev` is test-only). The page does not describe SPF/DKIM records — [Resend Python docs](https://resend.com/docs/send-with-python)
- Postmark: free developer plan 100 emails/month, no overage; Basic $15/month (10,000 emails, $1.80 per 1,000 extra), Pro $16.50, Platform $18; no tier between 100 and 10,000 — [Postmark pricing](https://postmarkapp.com/pricing)
- Amazon SES: $0.10 per 1,000 outbound emails à la carte; tiered Essentials $0.16, Pro $0.22, Enterprise $0.23 per 1,000. New AWS customers get up to $200 credits (free plan 6 months, credits used within 12 months). Dedicated IP $24.95/month. Page did not mention sandbox — [AWS SES pricing](https://aws.amazon.com/ses/pricing/)
- SendGrid (Twilio): free plan retired from 28 May 2025; now a one-time 60-day trial (100 emails/day), then paid; Essentials from $19.95/month, Pro from $89.95/month — [Twilio changelog](https://www.twilio.com/en-us/changelog/changes-coming-to-sendgrid-s-free-plans) and [Twilio pricing](https://www.twilio.com/en-us/products/email-api/pricing) (via search summary; the direct pricing URL I tried returned 404)
- Mailgun: free 100 emails/day, 1 custom domain, 1 day of logs; Basic $15/month for 10,000 (extra from $1.80 per 1,000); Foundation $35/month for 50,000 — [Mailgun pricing](https://www.mailgun.com/pricing/)
- Brevo: free 300 emails/day indefinitely, Brevo sticker on free emails; Starter from $9/month, but sources conflict on volume (5,000 per Brevo/Moosend, 20,000 per DEV Community); Brevo's pricing page text did not load, so verify — [Brevo help centre](https://help.brevo.com/hc/en-us/articles/208589409) (via search snippet), [Moosend](https://moosend.com/blog/brevo-pricing/), [DEV](https://dev.to/techsifted/brevo-pricing-2026-every-plan-explained-with-the-hidden-costs-4oe3)
- Gmail/Yahoo rules: all senders need SPF or DKIM, TLS, valid PTR, spam rate under 0.3%; bulk senders (5,000+/day) need SPF and DKIM and DMARC (policy may be `none`) — [Google](https://support.google.com/a/answer/81126). Yahoo's own page was not fetched; vendor blogs agree but are secondary.

### UNCITED (background knowledge, verify before relying)
- Python options: Resend (SDK above); Postmark (`postmarker` package or REST/SMTP `smtp.postmarkapp.com`); SES (`boto3` `sesv2.send_email`, or SMTP); SendGrid (`sendgrid` package, or SMTP `apikey` user); Mailgun (REST via `requests`, or SMTP); Brevo (`brevo-python` SDK, SMTP relay `smtp-relay.brevo.com:587`).
- All services require a verified sending domain with SPF/DKIM DNS records for production; SES starts in a sandbox needing a production-access request; Postmark manually reviews new accounts. Tell the user to check each.
- Deliverability reputation: Postmark and Resend are generally well regarded for transactional mail; free shared IPs are shared with other users.

### Inferences
- Volume for a small app with password resets is tiny, so free tiers cover it: Resend (3,000/month) or Brevo (300/day) free; Postmark's free 100/month is the tightest.
- Because Railway Hobby blocks SMTP, use HTTPS APIs (Resend, Postmark, Mailgun, SendGrid, SES API) rather than SMTP unless on Pro.
- DNS: SPF, DKIM per provider; add a DMARC record `v=DMARC1; p=none; rua=mailto:...` even though not strictly required below 5,000/day.

### Gaps
- Brevo current Starter volume and SMTP availability on free plan not confirmed; Brevo help article returned 403.
- Mailgun/Postmark/SES SPF/DKIM specifics and Python code not verified against vendor docs.
- Postmark and Mailgun pricing pages may omit regional variation. No independent deliverability benchmark found.

## 5. Alternatives to email for recovery

### Takeaway
Saved recovery codes and trusted contacts are both explicitly endorsed by NIST and work with no email service, but I found no usability study of either with older users.

### Cited Findings
- NIST lists saved recovery codes (64+ bits, hashed, replaced after use), recovery contacts and issued codes as supported methods — [NIST 800-63B-4 events](https://pages.nist.gov/800-63-4/sp800-63b/events/)
- A study of adults 60 and over found they did not fully understand the benefits of two-factor authentication — [arXiv 2502.11650](https://arxiv.org/html/2502.11650v1) (via search snippet)
- Older adults showed higher mistrust of cloud-stored passwords, and engaged in more secure practices once motivated — Ray et al., USENIX Security 2021, via search summary (not opened)
- Older adults often delegate password management to family or helpers — same arXiv page as above

### Inferences
- Recovery code shown once at signup, printed on paper (a short code of grouped characters, such as 4 groups of 4) fits older users who keep paper notes, but loss of the paper is the main risk; pair it with the in-person helper reset.
- A trusted contact (family member) is a formalised version of the helper, with the risks in section 3; a code issued to the contact should be single-use and notify the account holder.
- Knowledge-based questions are disliked by older users (2025 USENIX study snippet) and OWASP discourages them as sole method.

### Gaps
- No study found testing recovery codes or trusted contacts with older adults; the search tool said a targeted search was needed and I ran out of budget.
- No product-specific data (Apple legacy/recovery contact, Google recovery contact) fetched in this session.
