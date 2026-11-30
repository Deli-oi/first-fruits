# Security standards for storing connector credentials, and safeguards for older/vulnerable users and assisted setup

Research date: 2026-11-30. Budget-limited (about 15 tool calls). Several sources are search-result summaries rather than full page reads; those are flagged. Pages mostly show no publication date; dates given where visible.

## 1. Token storage: envelope encryption, KMS, rotation, logging, revocation, refresh tokens, scopes

### Takeaway
MongoDB CSFLE already implements envelope encryption: per-key DEKs in a key vault, wrapped by a CMK in AWS/Azure/GCP KMS or KMIP. Per-user DEKs via keyAltNames fit a multi-user app. Rotating the CMK happens in the KMS, and DEKs are rewrapped with rewrapManyDataKey. OWASP says to rotate refresh tokens or sender-constrain them, keep scopes minimal, and never log tokens.

### Cited Findings
- CSFLE has DEKs (encrypt field values, stored in the key vault collection) and CMKs (held in the KMS, encrypt the DEKs). Supported KMS: AWS KMS, Azure Key Vault, Google Cloud KMS, any KMIP-compliant system, and a Local Key Provider. Undated current docs page. — [MongoDB CSFLE key management](https://www.mongodb.com/docs/manual/core/csfle/fundamentals/manage-keys/)
- keyAltNames lets a DEK be chosen at runtime. Needs a partial unique index on keyAltNames in the key vault. The docs example is per-document keys via a JSON-pointer keyId; different documents can use different DEKs under one schema. Alt names can't be used with the deterministic algorithm (use key _id). — same page
- DEK rotation: `rewrapManyDataKey` decrypts selected DEKs and re-encrypts them under a specified CMK. Back up the key vault first. Keep the previous CMK enabled until all DEKs using it are rewrapped. — same page
- Deleting a DEK, or a CMK that still encrypts DEKs, permanently makes the encrypted fields unreadable. — same page
- CMK rotation is done in the KMS (manual or automatic); MongoDB has no visibility into it. A MongoDB forum answer says cloud KMSs pick the right CMK version at decrypt time (forum post, not official docs). The rewrap operation is not atomic and shouldn't run in parallel with other key operations (from search summary of reference pages). — [MongoDB key management](https://www.mongodb.com/docs/manual/core/security-client-side-encryption-key-management/); [forum](https://www.mongodb.com/community/forums/t/how-does-cmk-rotation-work-with-csfle/10357)
- Queryable Encryption: client-side encryption with fully randomized ciphertext that still supports equality, range, prefix, suffix and substring queries; data stays encrypted in transit, at rest, in use, in logs and in backups. The page does not state GA/version or Atlas availability. — [MongoDB Queryable Encryption](https://www.mongodb.com/docs/manual/core/queryable-encryption/)
- Atlas encrypts cluster storage and snapshot volumes at rest with AES-256 by default. Customer-managed keys are supported via AWS KMS, Azure Key Vault, Google Cloud. Atlas has an IP access list, private endpoints, VPC peering. — [MongoDB Atlas security docs (search summary)](https://mongodb.com/docs/atlas/setup-cluster-security)
- OWASP OAuth2 cheat sheet: refresh tokens should be protected by sender-constraining (DPoP or mTLS) or by refresh token rotation (new token on each use, old invalidated immediately, to detect replay). Use refresh tokens only to get access tokens with identical or narrower scope. Limit tokens to minimum privileges and audience-restrict them. Use Authorization Code + PKCE for all client types. Page has no date, cites RFC 9700 (OAuth Security BCP). The page does not cover revocation or storage. — [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- Note: rotation and sender-constraining apply to the authorization server issuing tokens. As a client holding third-party tokens (Google etc.) you cannot enforce them; you can only store tokens safely and use the provider's revoke endpoint.
- OWASP Secrets Management cheat sheet: cover the lifecycle (creation, storage, access control, rotation, revocation, expiration, auditing); centralize; least privilege per secret; prefer dynamic/expiring secrets (from search summary, not full read). — [OWASP Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- OWASP Logging cheat sheet: never log (remove, mask, hash or encrypt) access tokens, passwords, session IDs, DB connection strings, encryption keys, bank/card data, sensitive PII. Do log authn/authz failures, access to sensitive data, key use or rotation, data export, config changes, admin access, suspicious business logic like exceeding limits. Tamper protection: detect modification, copy logs to read-only storage, separate write-only DB account for logs, monitor access to logs, detect when logging stops, keep to the retention period. — [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- Google least-privilege and verification: gmail.readonly is classed Restricted. Restricted scopes require verification and, if data is stored or transmitted on servers, a security assessment by a Google-approved third-party assessor (CASA framework), redone at least every 12 months. Verification can take several weeks. Unverified apps are capped at 100 new users. IMAP/SMTP requires the full mail.google.com scope. — [Google restricted scope verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification); [Google verification FAQ](https://support.google.com/cloud/answer/13463817)
- Google says minimum scopes are expected; you can revoke an overly broad token so users re-consent with narrower scopes. Track which scopes each user enabled if using incremental authorization. — [Google minimum scopes](https://support.google.com/cloud/answer/13807380); [Google Cloud blog on revocation](https://cloud.google.com/blog/products/application-development/increased-account-security-via-oauth-2-0-token-revocation)

### Inferences
- Recommended design: one DEK per user (keyAltName = user id), CMK in a cloud KMS (AWS KMS is simplest), explicit encryption of token fields with the randomized algorithm (you never query by token). Queryable Encryption is probably unnecessary for tokens since they are never searched. Verify driver support (PyMongo `pymongo[encryption]`) before committing.
- Per-user DEKs make "delete my data" cryptographically strong (crypto-shredding: delete the DEK) but also mean key vault backups are critical. Back up the key vault separately.
- Disconnect/deletion flow (general practice, reasoned from the revocation docs above): call the provider revoke endpoint, delete the ciphertext, delete or shred the DEK if account deleted, write an audit event without token values.
- Gmail with a server-side stored refresh token triggers the restricted-scope security assessment (annual, third party). That is a significant cost and timeline for a solo developer; consider whether a non-restricted path (user-forwarded email, app passwords for IMAP, or a narrower scope) avoids it. App passwords have no scopes at all, so they are higher risk: treat as passwords, encrypt identically, and prefer OAuth.

### Gaps
- Official OWASP pages on Secrets, Cryptographic Storage, and REST/Authorization were not read in full.
- No source read on RFC 7009 revocation behavior per provider (Google, Microsoft), nor refresh-token expiry rules (e.g., Google testing-mode 7-day expiry, 6-month inactivity).
- Queryable Encryption GA version and Atlas compatibility were not confirmed.
- Not verified: Atlas Backup encryption and Atlas audit logging availability by tier (M10+ for auditing is commonly stated but not confirmed here).

## 2. Operational security for a solo developer

### Takeaway
Use OWASP logging guidance as the baseline: log each read of a user's connected account as an audit event (who, when, which connector, no tokens or content), store it write-only and tamper-evident, and alert on anomalies. Atlas gives default encryption at rest, IP allow-listing and private networking.

### Cited Findings
- OWASP lists "access to sensitive data" and "encryption activities such as key use or rotation" as events to log, plus excessive use and limit-exceeding attempts. — [OWASP Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- OWASP: a DB-based log should use a separate account limited to writing logs; detect when logging stops; copy to read-only storage. — same
- Atlas: default AES-256 at-rest encryption incl. snapshots, IP access list, private endpoints. — [MongoDB Atlas](https://mongodb.com/docs/atlas/setup-cluster-security)
- Atlas has a SOC 2 guidance page covering backups and retention (content truncated in search). — [Atlas SOC 2 guidance](https://www.mongodb.com/docs/atlas/architecture/current/compliance/soc2/)

### Inferences
- Practical minimum (general practice, not sourced here): audit collection written by a separate DB user with insert-only role; a user-visible "activity" page reading the same log; per-user and per-IP rate limits on FastAPI (e.g., slowapi); alerts on key-use spikes; Atlas alerts; encrypted backups with restore tests; a one-page incident runbook (revoke all tokens, rotate CMK/DEKs, notify users, rotate DB credentials).
- A customer questionnaire would likely ask: where secrets are stored and who can access them, encryption at rest/in transit, key management and rotation, logging and retention, breach notification process, subprocessor list (Atlas, KMS provider, host), data deletion on request, backup policy, MFA for admin accounts, vulnerability patching. (Inference from standard questionnaires; no questionnaire source read.)

### Gaps
- No NIST (SP 800-53/61/63B) or SOC 2 / CAIQ questionnaire source was read.
- No source on breach-notification law timing (state laws, FTC Health Breach Notification Rule if health data is involved).
- No source on incident-response basics (NIST SP 800-61).

## 3. Older and vulnerable users: consent, delegated access, scam risk, accessibility

### Takeaway
Government guidance centers on trusted contacts and fiduciaries that the older adult chooses, with elder-exploitation red flags watched for. Design the app so a helper never acts invisibly: the older adult consents in plain language, can see and revoke access anytime, and gets activity visibility. WCAG 2.2 gives concrete accessibility numbers.

### Cited Findings
- CFPB 2021 advisory on trusted contacts for financial institutions (voluntary): notes GLBA permits sharing information with persons acting in a fiduciary or representative capacity. I could not read the PDF (binary); this is from a search summary. — [CFPB trusted contacts advisory](https://files.consumerfinance.gov/f/documents/cfpb_trusted-contacts-fis_2021-11.pdf)
- CFPB March 2016 advisory and report for financial institutions on preventing elder financial exploitation (non-binding benchmarks); recommends honoring powers of attorney absent a state-law basis to refuse, and training front-line staff to spot behavioral and transactional red flags. — [CFPB advisory](https://www.consumerfinance.gov/about-us/newsroom/cfpb-issues-advisory-and-report-for-financial-institutions-on-preventing-elder-financial-abuse)
- CFPB Office for Older Americans publishes plain-language "Managing Someone Else's Money" guides for four fiduciary types; about 22 million people 60+ have named someone in a power of attorney. Current status of these guides under recent CFPB changes was not confirmed. — [CFPB guides](https://www.consumerfinance.gov/about-us/newsroom/cfpb-releases-guides-for-managing-someone-elses-money)
- DOJ separates financial abuse (by someone known) from financial fraud (by a stranger). OCC suggests legal safeguards like a durable power of attorney and account limits. — [DOJ elder justice](https://www.justice.gov/elderjustice/financial/faq.html); [OCC](https://occ.treas.gov/topics/consumers-and-communities/consumer-protection/fraud-resources/elder-financial-exploitation.html)
- FTC: consumers 60+ were five times more likely than 18-59 to be tech-support-scam victims; scammers ask for remote access to the device. FTC Pass It On materials (dated May 11, 2026 alert) are designed for family and caregivers to share. Report via ReportFraud.ftc.gov. — [FTC tech support scams](https://www.ftc.gov/techsupportscams); [FTC alert May 2026](https://consumer.ftc.gov/consumer-alerts/2026/05/month-pass-it-help-someone-you-know-avoid-scam). FTC's Dec 2025 older adults report exists but was not read: [FTC report](https://www.ftc.gov/system/files/ftc_gov/pdf/P144400-OlderAdultsReportDec2025.pdf)
- Apple model: Legacy Contact (post-death, access key plus death certificate checked by Apple, removable by the user at any time) and Recovery Contact (living recovery help) are separate mechanisms. — [Apple Legacy Contact](https://support.apple.com/102631); [Apple request access](https://support.apple.com/102678)
- WCAG 2.2 (W3C Recommendation, 5 Oct 2023): says it also helps older people; 1.4.4 resize text to 200% (AA); 2.5.8 target size minimum 24x24 CSS px (AA); focus indicator criteria benefit older users. — [WCAG 2.2](https://www.w3.org/TR/2023/REC-WCAG22-20231005/); [What's New in WCAG 2.2](https://w3.org/WAI/standards-guidelines/wcag/new-in-22/)

### Inferences
- Consent: a short plain-language screen listing exactly what is read, from which account, who sees it, and how to stop, with a stored consent record (timestamp, text version, who was present). (Design reasoning; no source read on consent-record standards.)
- Anti-coercion measures: the older adult is the account owner and can always see and revoke helper access; periodic "still okay?" reminders; helper actions are read-only; notify the owner of any new helper or connection by a channel the helper does not control. Reasoned from CFPB red-flag framing and the Apple model; no source specifically tests these.
- Because the product reads (not moves) money or data, the scam risk is mostly social engineering of the setup flow (fake "support" asking to connect an account) and a helper abusing visibility. Show a warning that the company never asks users to connect accounts by phone.
- Target 18px+ base text, 44px touch targets (above the 24px WCAG minimum; the 44 figure is a common guideline not sourced here), and plain-language reading level.

### Gaps
- No FTC or CFPB page specifically addressing software/apps that let helpers act for older adults; closest are the fiduciary guides and trusted-contact advisory.
- AARP/NCOA guidance was not retrieved. W3C's older-user guidance found is a 2010 outdated draft based on WCAG 2.0.
- No source on power-of-attorney patterns in consumer apps (e.g., bank "authorized user" or Medicare/MyChart proxy access) was read.
- No source on state-level elder-abuse mandated reporting obligations for software vendors.

## 4. Assisted setup by a helper

### Takeaway
I found no authoritative source documenting how caregiver or family-organizer products do assisted setup. The supported principles are OAuth's design (the user authenticates at the provider and only a token comes back) and FTC warnings about handing remote access to third parties. The detailed recommended flow below is inference.

### Cited Findings
- OAuth Authorization Code with PKCE is the recommended flow for all client types, meaning credentials are entered at the provider, not in the app. — [OWASP OAuth2](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- FTC identifies requests for remote access to a device as a hallmark of tech-support scams, so remote-control tools should not be part of the helper flow. — [FTC tech support scams](https://www.ftc.gov/techsupportscams)
- Apple's Recovery Contact is added automatically only if already in Family Sharing; otherwise the contact must accept a request, an example of two-sided consent. — [Apple support](https://support.apple.com/102631)

### Inferences
- Safest flow: the older adult signs in at the provider's consent screen themselves, on their own device or side by side with the helper at a shared screen. The helper never types or sees a password or app password, and the token is stored encrypted bound to the older adult's account, not the helper's. The helper gets, at most, a separate read-only role the owner can revoke.
- For app passwords (no OAuth): the owner generates and enters it themselves; helper does not copy it. Prefer OAuth where available.
- Alternative for remote help: a one-time setup link or code the older adult opens on their own device, valid for minutes, single use.
- Log setup events (who started, who completed, from where) and send the owner a confirmation message.

### Gaps
- No product documentation (family organizers, caregiver apps, Cozi, CareZone-type apps) was read; claims about how they do it are not available.
- No evidence on helper-present setup user-testing with older adults.
