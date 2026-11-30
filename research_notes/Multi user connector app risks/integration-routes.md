# Integration routes for a daily briefing app reading email and calendar (Gmail, Outlook), as of 2026-11-30

Source dates: Google/Nylas/Unipile pages were fetched 2026-11-30 and are mostly undated "live" pages. Dates are noted where the source gave one. Vendor marketing is flagged as such.

## 1. How do established products handle Google verification and the security assessment? Any public cost statements?

### Takeaway
I found no first-party public statement from Superhuman, Shortwave, Spark, Notion Calendar, Reclaim, Motion, Clara, Sunsama or Fyxer on their CASA process or cost. The only data points are Google's own rules, vendor-published ranges, and community reports. Google charges nothing itself, assessors set the price, and the assessment recurs yearly.

### Cited Findings
- Apps that request restricted scopes and can access user data through a third-party server must pass a security assessment by Google-empanelled assessors (CASA framework). Reassessment and reverification are required at least every 12 months after the Letter of Assessment approval date. Restricted-scope verification "can potentially take several weeks". — [Google restricted scope verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification)
- Google does not charge for the assessment; you agree pricing directly with the authorized assessor. — [Google Cloud Help: Security Assessment FAQ](https://support.google.com/cloud/answer/13463817)
- Exemptions include personal use by you or a small group of people you know personally, dev/test projects, and internal-only Workspace apps. — [Google restricted scope verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification)
- Unverified apps requesting sensitive or restricted scopes are capped at 100 new users for the lifetime of the project; the cap cannot be reset. — [Google Cloud Help FAQ](https://support.google.com/cloud/answer/13463817)
- Testing-mode apps (external, Testing status) get refresh tokens that expire 7 days after consent, with up to 100 listed test users. Moving to "In production" removes the 7-day expiry, though some forum posters report stragglers. — [Google Manage App Audience](https://support.google.com/cloud/answer/15549945) and [forum summary](https://groups.google.com/g/google-cloud-dev/c/lBXsDXRwtTQ)
- Cost estimates are secondhand. Nylas cites a Google-referenced range of $15,000 to $75,000 (vendor marketing, undated). A 2024 Google Apps Script thread reports a discounted Tier 2 rate of about $540/year via TAC Security. A May 2026 post estimated at least $675 per app. A March 2026 forum comment claimed "$10k+" with no source. All are unofficial and conflict. — [Nylas blog](https://www.nylas.com/blog/google-oauth-app-verification/), [Apps Script thread](https://groups.google.com/g/google-apps-script-community/c/wlibwqM0hlg)
- Shortwave is listed as holding CASA Tier 2 in a third-party Jotform comparison table (ambiguous, unverified). No source mentioned CASA or verification for Superhuman or Fyxer; comparison pages are marketing. — [Jotform comparison](https://www.jotform.com/ai/agents/shortwave-vs-superhuman/)
- Nylas case study: a customer finished the assessment in about two weeks, but already held SOC 2 Type II (vendor claim). — [Nylas](https://www.nylas.com/blog/google-oauth-app-verification/)

### Inferences
- Established players almost certainly hold verified apps and annual CASA letters, but I could not confirm this per product. Do not cite them as evidence of cost.
- A realistic planning range for a solo developer going direct is roughly $500 to $5,000+/year in assessor fees plus weeks of effort, with large uncertainty. Treat as unverified.

### Gaps
- No public statements found from the named products about cost or approach. Their security/trust pages were not checked.
- No current official Tier 2 price list found.

## 2. Alternative routes: what each offers, setup effort for an older non-technical user, data, cost, risks

### Takeaway
The cheapest way to avoid CASA is to avoid restricted scopes: Calendar via OAuth is "sensitive" (verification only), and email can come via forwarding, or via a vendor's shared verified app. Note that `gmail.metadata` is itself RESTRICTED, so it does not help.

### Cited Findings
**Gmail scope tiers**
- Restricted: gmail.readonly, gmail.metadata (headers and labels, no body), gmail.modify, gmail.compose, gmail.insert, settings scopes, mail.google.com. Sensitive: gmail.send and add-on message scopes. Non-sensitive: gmail.labels and some add-on scopes. — [Google Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)
- Google's Calendar auth page lists scopes (calendar.readonly, calendar.events.readonly, calendar.freebusy, etc.) but does not state sensitivity. Nylas states Calendar is "sensitive" (verification only, no CASA). — [Google Calendar auth](https://developers.google.com/workspace/calendar/api/auth), [Nylas verification guide](https://developer.nylas.com/docs/provider-guides/google/google-verification-security-assessment-guide.md)

**Calendar-only OAuth**
- Needs Google verification (brand and scope review) but not CASA. Under 100 users, an unverified app works with a warning screen; the 100-user cap is permanent. Testing-mode tokens expire in 7 days. — sources above.

**iCal/ICS secret URL**
- User finds "Secret address in iCal format" under calendar settings > Integrate calendar, and pastes it into your app. Don't confuse with the Public address. Workspace admins can hide it. Treat it like a password; "Reset" invalidates it. No Google verification involved. Gives events (read-only) but no email. — [Google Calendar Help](https://support.google.com/calendar/answer/37648), [Brown IT](https://ithelp.brown.edu/kb/articles/add-your-calendar-into-third-party-programs-using-a-secret-address), [NoCal](https://nocal.app/help/google-calendar/find-public-ics-url)
- Not checked: ICS feed refresh latency.

**Email forwarding to a dedicated address**
- Gmail requires the destination address to verify forwarding (confirmation message sent to the destination, so you can read the code); the verification rule dates from 2010. Forwarding applies only to new mail, can be disabled by Workspace admins, and Google lists 20 forwarding filters and 10,000/day for business editions (secondhand). — [Workspace Updates 2010](https://workspaceupdates.googleblog.com/2010/05/gmail-now-requires-verification-of.html?hl=en), [Brown IT](https://ithelp.brown.edu/kb/articles/limits-for-amount-of-mail-sent-in-gmail)
- Setup is manageable for an older user with a helper (a filter, e.g. forward only certain senders or labels, which also limits exposure). You read only what is forwarded.

**IMAP with app passwords**
- Google ended "less secure apps" access on 2025-03-14; password-only IMAP/SMTP/CalDAV/POP stop working, with app passwords as the exception (requires 2-Step Verification). Admins can disable app passwords or force OAuth. Google steers developers to OAuth. I found no confirmation of 2026 changes. — [Google Workspace transition guide](https://knowledge.workspace.google.com/admin/sync/transition-from-less-secure-apps-to-oauth), [Google admin help](https://support.google.com/a/answer/6260879)
- Risk: you hold a full-mailbox credential in plaintext-recoverable form; user setup (enable 2SV, generate 16-char password) is hard for older users; policy could disappear. Also, it is arguably against the spirit of Google's API policy for a multi-user product (not verified, inference).

**Microsoft Graph (Outlook)**
- Multi-tenant app supporting personal Outlook.com accounts needs the "organizations plus personal Microsoft accounts" setting. Mail.Read and Calendars.Read, with offline_access, are the usual scopes. Publisher verification is free but is described as a possible blocker for other-tenant access; I could not confirm whether it is mandatory for personal accounts. — [Nylas Microsoft verification guide](https://developer.nylas.com/docs/provider-guides/microsoft/verification-guide.md), [Microsoft troubleshooting](https://learn.microsoft.com/en-us/entra/identity-platform/troubleshoot-publisher-verification)
- No CASA-equivalent paid assessment was found for Microsoft; consent for many orgs may require admin approval (not confirmed here).

**Google Workspace Marketplace**
- Not researched in depth. Marketplace listing for public apps still requires the same OAuth verification for sensitive/restricted scopes (inference); admin-installed domain-wide apps skip brand verification only. — [Google restricted scope verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification)

**Unified API vendors**
- Unipile: per linked account. 49 EUR ($55)/month covers up to 10 accounts; 11-50 accounts at 5 EUR ($5.50) each; cheaper at volume. Its shared Google OAuth client covers verification and CASA by default; users see "Unipile" on the consent screen; you can switch to your own credentials later but users must re-authorize. — [Unipile pricing](https://www.unipile.com/pricing-api/), [billing docs](https://developer.unipile.com/v2.0/docs/billing)
- Nylas: Free plan 5 email+calendar accounts, $0. Essentials $15/mo (10 accounts), Pro $49/mo monthly or $43/mo annual (25 accounts), overage $1.75 to $2.25 per account. The Shared Google OAuth App is part of the Accelerator add-on, $2,400/year, Pro Annual only (page is inconsistent on Enterprise). Shared app means Nylas has done verification, CASA and renewals; consent screen shows "Nylas"; users must re-authenticate if you switch. — [Nylas pricing](https://www.nylas.com/pricing/), [Nylas guide](https://developer.nylas.com/docs/provider-guides/google/google-verification-security-assessment-guide.md). Nylas also sells an Express Security Review via partner assessors, quote-based, for your own app. — [Nylas](https://www.nylas.com/blog/express-security-review/)
- Composio: managed Gmail app means users consent to Composio's Google app; Composio holds and refreshes tokens, they never reach your server; scopes fixed (observed full `mail.google.com`); consent screen names Composio; shared quota; polling triggers about 40 to 75 seconds; free Hobby plan 100K tool calls/month, with managed-auth up to 20K free then $0.0005/call; a separate page says first 1,000 connected accounts free on managed apps. — [Composio article](https://composio.dev/content/ship-gmail-integration-in-minutes) (vendor)
- Nango: you configure your own Google OAuth credentials, so verification/CASA remain yours. Nango handles token storage/refresh. — [Composio comparison](https://composio.dev/blog/nango-alternatives-ai-agents) (competitor source, treat cautiously)
- Merge: described by competitors as high fixed cost; about $650/month entry from a third-party post; unverified. Merge is aimed at B2B unified categories, not consumer mailboxes (inference).
- Truto claims its per-connection price includes CASA Tier 2 and renewals (competitor marketing). — [Truto](https://truto.one/google/)

### Inferences
- Shared-app vendors (Unipile, Composio, Nylas Accelerator) transfer the Google burden to the vendor, but you inherit: vendor sees full mailbox data, vendor branding on the consent screen, re-consent if you leave, and a data-processing disclosure to your users.
- Older users: easiest are (a) clicking "Sign in with Google" once with the developer present, (b) forwarding filter with helper. Hardest: app passwords and finding secret ICS URLs alone.
- Because the developer sets users up, unverified-app warning screens ("Google hasn't verified this app", click Advanced) are survivable for the first 10 to 50 users but 7-day token expiry in Testing mode is not (inference); the app must be In production to avoid it.

### Gaps
- Marketplace specifics, ICS refresh latency, Microsoft publisher verification requirement for personal accounts, Merge/Nango official pricing, per-product CASA statements: not confirmed.
- Whether the 100-user unverified cap applies to restricted-only or also sensitive-only apps is stated as both in Google's FAQ (it says "restricted or sensitive").

## 3. Which route for an MVP with 10 to 50 developer-assisted users?

### Takeaway
Recommendation (my judgment, not a sourced fact): Calendar through Google OAuth (sensitive scope, unverified under the 100-user cap or verified cheaply) plus email through a developer-guided forwarding filter to a dedicated inbox; add Microsoft Graph for Outlook users. Use Unipile's shared app (about $55 to $275/month at 10 to 50 users) only if full inbox access is truly needed.

### Cited Findings
- 10 to 50 accounts on Unipile: $55 flat up to 10, then $5.50 each for 11-50 (about $270/month at 50). — [Unipile pricing](https://www.unipile.com/pricing-api/)
- Nylas Free covers 5 accounts; Pro Annual $43/month for 25 plus overage, but the shared Google app needs a $2,400/year add-on. — [Nylas pricing](https://www.nylas.com/pricing/)
- Google personal-use exemption covers "a small group of people you know personally". — [Google](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification)

### Inferences
- Own restricted-scope Gmail app: not justified at 50 users (annual CASA plus weeks).
- Forwarding plus calendar OAuth: cheapest, no CASA, and the helper can configure a filter limited to relevant senders (privacy upside). Weakness: new mail only, no history, no labels or threading.
- Whether the personal-use exemption legitimately covers a paid service to older customers is uncertain; confirm with Google before relying on it.
- Unipile shared app is the fastest path to real inbox read, trading cost and third-party data custody.

### Gaps
- No legal or Google-confirmed answer on whether developer-assisted friends-and-family use qualifies for the exemption.
