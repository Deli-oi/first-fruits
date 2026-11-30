# Google OAuth verification and security assessment for Gmail and Calendar scopes (as of 2026-11-30)

Note: Google doc pages fetched have no visible dates beyond a 2026 copyright; treat as current. No sources used predate 2025 except where stated.

## Q1. Scope classification and what each tier requires

### Takeaway
Gmail: gmail.readonly and gmail.metadata are RESTRICTED (CASA needed); gmail.send is SENSITIVE (no CASA). Calendar scopes are very likely SENSITIVE, but Google's Calendar auth page does not label them, so confirm in the Cloud Console Data Access page. No Calendar scope was found to be restricted.

### Cited Findings
- Gmail non-sensitive: gmail.labels and some add-on scopes. Sensitive: gmail.send, add-on message.metadata/readonly. Restricted: mail.google.com, gmail.readonly, gmail.compose, gmail.insert, gmail.modify, gmail.metadata, gmail.settings.basic/sharing. — [Google Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)
- Truto agrees gmail.readonly is restricted — [Truto](https://truto.one/google.md); Unipile says gmail.readonly is sensitive and calls gmail.modify ambiguous, contradicting Google — [Unipile](https://www.unipile.com/integrating-google-oauth-2-0-user-authentication-into-your-app/). Trust Google.
- Calendar scopes (calendar, calendar.readonly, calendar.events, calendar.events.readonly, calendar.freebusy) are described on Google's page without any classification label — [Google Calendar auth](https://developers.google.com/workspace/calendar/api/auth). Google's sensitive-scope page cites "reading events stored in Google Calendar" as an example of a sensitive scope — [Google sensitive scope verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification)
- Sensitive scope requirements: unlisted YouTube demo video of the full OAuth flow (app name, client ID in URL bar, what each scope enables), per-scope justification incl. why narrower scope won't work, privacy policy on the same domain as the public homepage and linked from consent screen, matching actual data practices. Review "can take up to 10 days." — [Google](https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification)
- Brand verification: homepage, privacy policy, terms of service links required for External production apps; domains must be authorized domains; brand check usually 2-3 business days if branding changed, automated check often minutes; a passing result is valid 7 days, so publish within that window or re-verify. Branding must be published before data access verification. — [Google restricted scope verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification), [Google verification help](https://support.google.com/cloud/answer/10311615)
- Restricted scopes: everything above plus the Limited Use / additional requirements of the API Services User Data Policy, plus a security assessment if the app stores or transmits restricted data on servers or accesses it via a third-party server. Verification "can take several weeks." — [Google](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification)

### Inferences
- A hosted app that stores Gmail data or tokens server-side triggers the assessment for gmail.readonly/metadata. Using only gmail.send plus Calendar scopes avoids CASA.
- calendar.freebusy is the narrowest Calendar scope; justification is easier but its exact label is unconfirmed.

### Gaps
- Official per-scope label for the five Calendar scopes not found in fetched pages (Google's scopes page content was only partly readable, 36k chars unread). Verify in Cloud Console Data Access.

## Q2. CASA cost, timeline, renewal

### Takeaway
Google says annual reassessment, independent Google-empanelled assessor, no price published. Vendor figures conflict wildly: legacy $15k-$75k vs. self-serve Tier 2 roughly $540-$1,000 lab fees (2026), with 4-8 weeks.

### Cited Findings
- Annual security assessment required; passing yields a Letter of Validation; CASA based on OWASP ASVS; apps assigned AL1 or AL2 by user count, scopes and other signals; revalidated yearly; an app validated at AL2 stays at AL2; level can rise with user growth. Cost not mentioned. — [Google Security Assessment](https://support.google.com/cloud/answer/13465431)
- Must be done by Google-empanelled assessor; reassess at least every 12 months from Letter of Assessment date; adding a restricted scope may need reassessment. — [Google](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification)
- Truto (vendor, sells pre-verified access): $15,000-$75,000 per a search summary of its page; its fetched page instead says "four-figure fee" and "budget four to eight weeks." Internal inconsistency; commercial interest. — [Truto](https://truto.one/google.md)
- Unipile (vendor, "2026", cites Q1 2026 pricing): self-serve Tier 2 about $540-$1,000 lab fees, 4-8 weeks, 4-12+ weeks total incl. Google review; legacy track $15k-$75k and 8-12+ weeks for grandfathered/edge cases. — [Unipile](https://www.unipile.com/integrating-google-oauth-2-0-user-authentication-into-your-app/)
- March 2026 developer forum post cites "$10k+" (secondary). — [Bubble forum](https://forum.bubble.io/t/google-casa-tier-2-certification/332147) (seen only via search snippet)
- Google email reportedly named TAC Security as CASA preferred partner with discounted rate (forum anecdote) — via search results, unverified.
- ADA page says depth depends on assurance level and uses authorized labs; no cost or validity stated. — [ADA CASA](https://www.appdefensealliance.org/standards/casa)

### Inferences
- A realistic solo budget: low four figures per year for Tier 2 lab fee plus engineering time for remediation; a $15k+ figure appears to be outdated or for larger/Tier 3 cases. Treat as unconfirmed.
- Total calendar time from start: roughly 1.5-3 months.

### Gaps
- No Google or ADA official price list; ADA authorized-labs and certify pages not fetched. Tier 2 vs Tier 3 vs AL1/AL2 mapping not confirmed.

## Q3. Limits of Testing and unverified production

### Takeaway
Testing: 100 test users, warning screen, 7-day token expiry. Production unverified: warning screen and a lifetime cap of 100 users that cannot be reset.

### Cited Findings
- Testing (External): up to 100 test users listed; warning before authorizing; authorizations and refresh tokens expire after 7 days; exception only for apps requesting just email/profile/openid. — [Google Manage App Audience](https://support.google.com/cloud/answer/15549945)
- In production: available to any Google Account; unverified app warning if sensitive/restricted scopes requested before verification; unverified apps have a 100-new-user lifetime cap per project, not resettable; cap does not apply once the scopes are approved. — [Google](https://support.google.com/cloud/answer/15549945)
- Verification not required in Testing or for Personal/Internal user types. — [Google](https://support.google.com/cloud/answer/10311615)

### Inferences
- Unverified production is workable for a closed pilot under 100 users, with a scary warning screen, but without 7-day expiry.

### Gaps
- No distinct 2025-2026 policy change confirmed in Google docs; the pages fetched show no change log. Truto mentions new Gmail quotas "later in 2026, following 90 days of notice" (unverified, vendor).

## Q4. Exemptions

### Takeaway
Yes, but narrow: Personal user type, Internal (same Cloud Org) apps, and testing; none fits a hosted app serving other people.

### Cited Findings
- Restricted-scope exceptions listed: personal use, development/testing/staging, service-owned data only, internal use only, domain-wide installation (the last still needs verification for restricted/sensitive scopes). — [Google](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification)
- Personal type: limited to the creating Google Account, skips verification, cap, 7-day expiry and warning; cannot be changed later. Internal: only members of your Cloud Organization (Workspace). — [Google](https://support.google.com/cloud/answer/15549945)

### Inferences
- "Each user installs their own copy" (own Cloud project per user) would fall under Personal, but this was not explicitly addressed by Google as an exemption for distributing the app; likely contrary to the spirit. Flag as unconfirmed.

### Gaps
- No Google statement on small-scale multi-user installs beyond the 100-user cap.
