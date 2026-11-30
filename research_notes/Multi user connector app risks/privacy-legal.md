# Privacy and legal standards for a small app that reads others' email/calendar and sends excerpts to an LLM API

Research notes, compiled 2026-11-30. Not legal advice. Source dates are given where known. Web fetch/search tool summaries were used, so quotes are as returned by the tools; verify against the live pages before relying on them. Note: several pages (Google policy page) carry no "last updated" stamp.

## 1. GDPR, CCPA/CPRA and US state laws (applicability, consent, minimization, deletion, policies, DPAs, health data)

### Takeaway
GDPR applies to a US developer only if the app is intentionally offered to people in the EU/EEA/UK (or the developer has an EU establishment); incidental EU access is not enough. CCPA/CPRA has a revenue/volume threshold that a tiny app likely misses, but about 20+ US states now have comprehensive privacy laws with differing, often volume-based, thresholds; Google's own policy and basic regulatory expectations (privacy policy, deletion, minimization) apply regardless of thresholds.

### Cited Findings
- GDPR Art. 3 has two triggers: "establishment" (3(1)) and "targeting" (3(2)); for offering services, the offer must intentionally target people in the EEA, and incidental access is not enough (EDPB Guidelines 3/2018, final Nov 2019; the incidental-access point is from a law-firm commentary) — [EDPB Guidelines 3/2018](https://edpb.europa.eu/sites/edpb/files/files/file1/edpb_guidelines_3_2018_territorial_scope_en.pdf); [Bird & Bird summary (law-firm blog)](https://twobirds.com/insights/2019/global/edpb-publishes-finalised-guidelines-on-territorial-scope)
- Non-EU controllers/processors caught by Art. 3(2) must designate an EU representative; appointing one is not an "establishment"; one representative can serve several non-EU companies — same EDPB guidelines above.
- CCPA revenue threshold is $26,625,000 annual gross revenue effective Jan 1, 2025; adjusted in odd-numbered years (next adjustment expected 2027) — [CPPA, Updated Monetary Thresholds](https://www.cppa.ca.gov/regulations/cpi_adjustment.html)
- CCPA's other prongs: buys/sells/shares personal info of 100,000+ consumers/households (statutory), or derives 50%+ revenue from selling/sharing. One secondary source lists 250,000 for audit/other regulatory triggers; sources conflict and were not reconciled — [Drata (vendor blog)](https://drata.com/learn/ccpa/compliance-software); [Usercentrics (vendor)](https://usercentrics.com/us/knowledge-hub/ccpa-all-you-need-to-know/); [DLA Piper, Sept 2025 (law-firm)](https://www.dlapiper.com/en-be/insights/publications/2025/09/ccpa-2025-updated-regulations)
- CPPA regulations adopted 2025 add risk assessment and cybersecurity-audit duties phased from Jan 1, 2026 — [DLA Piper, Sept 2025 (law-firm)](https://www.dlapiper.com/en-be/insights/publications/2025/09/ccpa-2025-updated-regulations); [Drata](https://drata.com/learn/ccpa/compliance-software)
- State law count in late 2026: sources range from 19-20 (early/mid 2026) to "twenty-four states" (MultiState, Oct 28, 2026). Indiana, Kentucky and Rhode Island took effect Jan 1, 2026; Virginia since Jan 1, 2023; Alabama and Oklahoma take effect 2027; Louisiana and Vermont enacted in 2026 — [MultiState, Oct 2026](https://www.multistate.us/insider/2026/10/28/twenty-four-states-now-have-comprehensive-consumer-privacy-laws); [Baker Donelson (law-firm)](https://bakerdonelson.com/privacy-laws-ring-in-the-new-year-state-requirements-expand-across-the-us-in-2026); [Bloomberg Law news](https://news.bgov.com/us-law-week/indiana-kentucky-and-rhode-island-enforce-new-privacy-laws)
- Example thresholds: Vermont 35,000 consumers (3,000 for sensitive/sold data); Alabama 25,000 consumers or 25% revenue from data sales, with sub-500-employee exemption unless selling data; Delaware lowered its threshold from 35,000 to 10,000 consumers in 2026 — [MultiState, Oct 2026](https://www.multistate.us/insider/2026/10/28/twenty-four-states-now-have-comprehensive-consumer-privacy-laws)
- Trackers for current state-by-state detail: [Mayer Brown tracker (law-firm)](https://www.mayerbrown.com/en/insights/resource-centers/cybersecurity-and-data-privacy-resource-center/state-privacy-law-tracker); [Venable mid-2026 update (law-firm)](https://www.venable.com/insights/publications/2026/07/2026-mid-year-state-privacy-law-update); [BakerHostetler Q2 2026 (law-firm)](https://www.bakerlaw.com/insights/state-privacy-in-brief-q2-2026/)
- Health: the FTC Health Breach Notification Rule (amended 2024, final rule published May 30, 2024) applies to vendors of personal health records/health apps outside HIPAA, and treats unauthorized disclosure as a "breach," not only hacking — [FTC HBNR business guidance](https://www.ftc.gov/business-guidance/resources/health-breach-notification-rule-basics-business); [Federal Register, 2024-05-30](https://www.federalregister.gov/documents/2024/05/30/2024-10855/health-breach-notification-rule)

### Inferences
- A solo app serving a handful of US clients is probably below CCPA's revenue threshold and most state volume thresholds, but a customer business that is itself covered would likely require the developer to sign processor/service-provider terms (CCPA service-provider contract; state "processor" contracts; GDPR Art. 28 DPA). Expect to be asked for a DPA by business customers; have a short one ready.
- Email/calendar contents can contain "sensitive" data (health, etc.) that many state laws treat as requiring opt-in consent; the safe design is explicit user consent at connection, narrow retrieval, and not storing excerpts.
- Health info in email: HIPAA likely does not apply to a general email summarizer unless a customer is a covered entity (then the developer is a business associate and needs a BAA); the FTC HBNR is a weaker possible fit. Needs a lawyer if clients are clinicians or health organizations.
- Standard practice (from regulators' general principles, not individually sourced here): minimize data fetched, store as little as possible, delete on disconnect/request, honor access/deletion requests within the statutory windows (CCPA 45 days, GDPR one month).

### Gaps
- No primary source retrieved for GDPR Art. 28/30/6/7 text, CCPA service-provider contract requirements, or deletion-request deadlines; stated from general knowledge only, so not confirmed.
- Per-state small-business thresholds for Virginia, Colorado, Texas, Indiana, Kentucky and Rhode Island were not retrieved.
- Whether a consent-based "setup service" for individuals (consumers) vs. businesses changes which laws apply was not researched; lawyer needed.
- Which UK/EU-specific rules (UK GDPR, ePrivacy) apply was not researched.

## 2. Sending personal data to Gemini (free vs paid, retention, ZDR, DPA) and comparison with OpenAI/Anthropic

### Takeaway
Use the paid Gemini API (billed Cloud project) at minimum; the free tier lets Google use inputs/outputs to improve products and have humans review them, and Google says not to submit personal data there. For guaranteed zero retention or an enterprise DPA, Google itself points to Vertex AI. OpenAI and Anthropic offer comparable no-training-by-default API terms with 30-day-ish retention and approval-gated ZDR.

### Cited Findings
- Unpaid services: Google uses submitted content and responses to "provide, improve, and develop Google products," human reviewers may see it (disconnected from account/key), and the terms say not to submit sensitive, confidential, or personal information — [Gemini API Additional Terms, Oct 2025 archive](https://ai.google.dev/gemini-api/terms-archive/terms_10_07_25)
- Paid services: Google does not use prompts/responses to improve products; it logs prompts and responses for a limited period solely for detecting Prohibited Use Policy violations and required legal disclosures, possibly cached in any country where Google operates — [Gemini API Additional Terms, Sept 2025 archive](https://ai.google.dev/gemini-api/terms-archive/terms_09_25_25); current terms at [ai.google.dev/terms](https://ai.google.dev/terms)
- Paid status depends on the billing set-up: Gemini API counts as paid only through a Cloud project with active billing; the search reported a March 2026 version of these terms. Services made available to users in the EEA, Switzerland or UK may use only Paid Services — [Gemini API Additional Terms](https://ai.google.dev/terms) (search summary of the March 2026 version; not independently read in full)
- Google's ZDR page for the Gemini API gives no number of days for abuse-monitoring logs; says Grounding with Google Search/Maps retains data 30 days; Live API session state up to 24 hours; Files API files persist until deleted; explicit caching persists for TTL; implicit caching is in-memory with 24h TTL; and says to use Vertex AI for guaranteed zero data retention or enterprise DPAs — [Gemini API ZDR page](https://aistudio.google.com/docs/zdr)
- Vertex AI: prompt logging for abuse monitoring applies to certain customers (those on Cloud Platform terms without invoiced billing); those can request an exception; customers with a Google Cloud Master Agreement are exempt by default; set store=false and disable caching for ZDR; "Advanced AI"/frontier models log up to 30 days with no training — [Vertex AI data governance](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/data-governance); [abuse monitoring](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/abuse-monitoring)
- Vertex AI Service Specific Terms "Training Restriction": Google will not use customer data to train or fine-tune models without permission; applies to all managed Vertex models — [Vertex AI multimodal FAQ](https://cloud.google.com/vertex-ai/generative-ai/docs/multimodal/multimodal-faqs)
- Google Cloud Data Processing Addendum is incorporated into the customer's Google Cloud agreement — [Cloud DPA](https://cloud.google.com/terms/data-processing-addendum/); the DPA is published and accepted via Cloud terms.
- OpenAI API: no training on API data by default since March 1, 2023; abuse-monitoring logs up to 30 days; ZDR/Modified Abuse Monitoring requires prior approval; some endpoints retain data even under ZDR — [OpenAI, Your data](https://developers.openai.com/api/docs/guides/your-data)
- Anthropic API: per its docs, content is not retained by default except for certain "Covered Models" with 30-day retention; retained data is not used for training without express permission; ZDR is not self-serve (via sales); Files API, caching etc. can override ZDR; HIPAA via separate BAA — [Anthropic API and data retention](https://platform.claude.com/docs/en/build-with-claude/api-and-data-retention); [Anthropic privacy center](https://privacy.claude.com/en/articles/8956058-i-need-to-sign-a-hipaa-business-associate-agreement-baa-with-anthropic-how-do-i-do-that). The search summary mentioned model names I could not verify; the retention rule differs by model, so check the current page.

### Inferences
- Pairing with section 3: the Google Limited Use policy, not just provider terms, constrains which provider is acceptable; a provider that does not train on and does not let humans read your data is needed, which favors paid/Vertex tiers.
- If a client is a business wanting a DPA, the Vertex AI (Cloud DPA) path is better documented than the AI Studio-style Gemini API path.
- Fully minimizing retention means avoiding Files API, explicit caching, grounding, and Live API features.

### Gaps
- Exact days of paid Gemini API abuse-monitoring log retention: not stated in the pages retrieved (Vertex "up to 30 days" is for Advanced AI models). A "55 days" figure from memory was not found in any source; do not use it.
- Whether the paid Gemini Developer API is covered by the Cloud DPA: not confirmed; Google directs enterprise-DPA needs to Vertex AI.
- Direct reading of OpenAI/Anthropic DPA pages (signing process) was not done.

## 3. Google API Services User Data Policy (Limited Use) for Gmail data and AI models

### Takeaway
Restricted Gmail scopes allow use of data only for visible, user-facing features; you may not use Google user data to train generalized AI/ML models or sell/transfer it to third parties (apart from narrow exceptions), humans may not read it without documented consent, and you must pass security review. Generative AI summaries are listed as an acceptable productivity use case. Sending excerpts to an LLM API as a service provider to deliver the feature appears allowable if the provider does not train on it and transfer fits an exception, but Google's wording leaves this partly to interpretation.

### Cited Findings
- Policy text (no date shown on page): limit use to providing or improving the user-facing, prominent features; transfers not allowed except listed exceptions (user consent, security, legal compliance, etc.); humans may not read data unless documented explicit consent, security, or legal; prohibited to transfer, sell, or use user data "to create, train, or improve a machine learning or artificial intelligence model" beyond personalization for that specific user; no transfer or sale to advertising platforms, data brokers, or resellers — [Google Workspace API user data and developer policy](https://developers.google.com/workspace/workspace-api-user-data-developer-policy)
- You must publish a privacy policy documenting how the app handles user data; encrypt data in transit and at rest, including OAuth access/refresh tokens; restricted scopes require CASA security assessment, possibly periodic third-party reassessment — same policy page.
- Google's Workspace blog (Feb 2024) states Workspace API developers must commit in their privacy policies not to retain Workspace data to train non-personalized AI/ML models; the restriction covers derived/anonymized/aggregated data and foundation models — [Google Workspace blog](https://workspace.google.com/blog/ai-and-machine-learning/api-policy-protections?hl=en); [Restricted Scopes help](https://support.google.com/cloud/answer/13464325)
- Google's Application Use Cases page lists apps that provide generative AI summaries as an acceptable productivity use — [Application Use Cases](https://support.google.com/cloud/answer/13805798) (reported through a search summary; Chinese-language page excerpt).

### Inferences
- The LLM provider is in effect a third-party recipient/subprocessor. Safest reading: use only a provider/tier contractually barred from training and human review of your data (paid Gemini or Vertex; Anthropic/OpenAI API defaults) and disclose it in the privacy policy and in-app. Google's Gemini free tier would conflict with the training prohibition.
- Abuse-monitoring logging that may be seen by humans at the provider could be read as a human-access issue; ZDR/Vertex exemption reduces that risk. Whether Google's reviewers treat this as a violation is not documented in sources found; confirm during OAuth verification, or ask Google's verification team.
- Using "gmail.readonly"/similar restricted scopes triggers verification plus a CASA assessment, which is a real cost (see Gaps); narrower scopes (e.g., metadata, or per-file access) may avoid it.

### Gaps
- No explicit Google statement that LLM API providers count as "third parties" under the transfer rule or what exceptions cover them was found.
- Cost and timeline of CASA for a solo developer not researched.
- Policy page lacks an effective date.

## 4. Business basics: entity, liability, ToS, insurance, breach notification, "setup service" authorization

### Takeaway
Little was researched with primary sources in this pass. The cited material is limited to health-breach rules; the rest (LLC, E&O/cyber insurance, ToS contents, state breach laws, authorization for acting on a client's accounts) is general knowledge that needs a lawyer and insurance broker.

### Cited Findings
- The FTC Health Breach Notification Rule requires notice to individuals, the FTC, and sometimes media after a breach of unsecured identifiable health information, and covers unauthorized disclosures — [FTC HBNR basics](https://www.ftc.gov/business-guidance/resources/health-breach-notification-rule-basics-business)
- Google's policy requires reporting security incidents and a CASA assessment for restricted scopes — [Restricted Scopes help](https://support.google.com/cloud/answer/13464325) (from search summary; verify).

### Inferences (unsourced, general knowledge; verify with a lawyer)
- A single-member LLC is typical to separate personal and business liability, but does not shield against own negligence and is weaker if the privacy/security promises are breached; cyber and tech E&O policies are standard for software handling client data and are often required by business customers.
- All 50 US states have data-breach notification statutes with differing timelines; contracts with business clients typically require prompt notice. This was not sourced here.
- For a hands-on "setup service" where the developer configures a client's Google account: get written authorization (engagement agreement/consent form) listing exactly which accounts, scopes, and actions are authorized, how long, and how to revoke; do the OAuth consent through the client's own login and never keep the client's passwords; keep a dated record of consent. A formal power of attorney is generally not needed for software configuration and should not be requested, but this is a lawyer question. Access to someone else's account without authorization risks computer-fraud and wiretap-style claims (Stored Communications Act, CFAA); a written scope limits that exposure. Not sourced in this pass.

### Gaps
- No primary or secondary sources retrieved for entity choice, insurance, ToS/privacy-policy contents, state breach-notice deadlines, FTC Act Section 5 expectations, or authorization/agency law for the setup service.
- Lawyer clearly needed for: ToS and privacy policy drafting, DPA/BAA, any health or EU/UK customer, unauthorized-access/consent wording for the setup service, insurance fit.
