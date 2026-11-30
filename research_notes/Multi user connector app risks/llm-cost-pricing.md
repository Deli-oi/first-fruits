# LLM cost of a daily personalized briefing, cost controls, market price points, break-even

Research date: 2026-11-30. Fetches went through a summarizing tool (quotes relayed). The Gemini pricing page showed no "last updated" date but lists price changes effective 2026-12-01 and 2027-01-01. Only the first 100k of 118k characters of the pricing page were read. Prior research on function calling and models (gemini-limits.md) is not repeated.

## 1. Gemini API paid pricing, free tier, rate limits

### Takeaway
Flash-Lite tier is cheapest viable: gemini-3.5-flash-lite is $0.30 in / $2.50 out per 1M tokens. The mid tier (gemini-3.8-flash and gemini-3.6-flash) is $0.75/$3.75 through 2026-12-31 and doubles to $1.50/$7.50 from 2027-01-01. Batch is a flat 50% discount. Free-tier data IS used to improve Google products; paid-tier data is not. This matters for any app handling users' email and calendar.

### Cited Findings
Prices per 1M tokens, Standard tier, from [AI Studio pricing](https://aistudio.google.com/docs/pricing) (moved from ai.google.dev, 301; fetched 2026-11-30, undated page):
- gemini-3.8-flash: input $0.75 (to 12/31/26) then $1.50; output incl. thinking $3.75 then $7.50; cached input $0.075 then $0.15; cache storage $0.50 then $1.00 per 1M tokens per hour.
- gemini-3.6-flash ("previous generation"): same prices as 3.8 Flash.
- gemini-3.5-flash-lite: input $0.30; output $2.50; cached $0.03; storage $1.00/1M/hr. Context caching not available on the free tier.
- gemini-3.1-flash-lite: input $0.25 (text/image/video), $0.50 audio; output $1.50; cached $0.025; storage $1.00.
- gemini-2.5-flash-lite: $0.10 in / $0.40 out / $0.01 cached (text). gemini-2.5-flash ($0.30/$2.50) is deprecated and routes to 3.5 Flash-Lite from 2026-12-01.
- Batch tier: 3.8 and 3.6 Flash $0.375 in / $1.875 out (then $0.75/$3.75 in 2027); 3.5 Flash-Lite $0.15 / $1.25; 3.1 Flash-Lite $0.125 / $0.75; 2.5 Flash-Lite $0.05 / $0.20. That is exactly 50% of standard.
- No "gemini-3.5-flash" (non-Lite) entry was visible on the page. Existing names confirmed: 3.8 Flash, 3.6 Flash, 3.5 Flash-Lite, 3.1 Flash-Lite. The brief's "gemini-3.5-flash" is NOT confirmed to exist.
- Free tier: all the above flash and flash-lite models are "free of charge" on the free tier, and free-tier content is used to improve Google products ("Yes (free) / No (paid)") — same pricing page.
- Tiers: Free (active project or trial); Tier 1 = billing linked, $250 billing cap; Tier 2 = $100 cumulative paid plus 3 days; Tier 3 = $1,000 cumulative plus 30 days — [rate limits](https://aistudio.google.com/docs/rate-limits).
- Batch API: 100 concurrent requests, 2GB input file; enqueued-token caps Tier 1: 3M (3.8/3.6 Flash), 10M (3.5 Flash-Lite) — same page.
- Grounding with Google Search on Gemini 3+ defaults to 1,500 RPD per project (extra cost if used) — same page.

### Inferences
- Pricing change on 2027-01-01 means the 2027 model costs (doubled mid-tier) are the planning numbers. Model 3.6/3.8 Flash at the 2027 price.
- Tier 1 batch cap of 10M tokens for Flash-Lite is ~1,300 users' daily input (7.5k each), enough for a small app.
- Because paid-tier data is not used for training, any app processing real user email should be on a billed project from day one, never the free tier.

### Gaps
- Per-model free-tier RPM/TPM/RPD for flash models: not published on the rate-limit page (only "Gemini Decision 1" shown). Check aistudio.google.com/rate-limit with the project.
- Minimum token size for context caching and implicit-cache discount: not seen; not verified.
- Final 18k characters of the pricing page not read.

## 2. Worked cost model: one daily briefing per user

### Takeaway
Roughly 7.5k input and 1.3k output tokens per user per day. Cost is about $0.0055/day ($0.17/month) on Flash-Lite and about $0.021-0.029/day ($0.63-0.86/month) on 3.8 Flash at 2027 prices. Batch halves it. Caching a small static prefix saves under 10%. LLM cost is small compared with fixed costs and payment fees.

### Cited Findings
Prices from the Section 1 source. All token counts below are ASSUMPTIONS (my estimates, not sourced).

Input assumptions (tokens):
- System prompt + schema/instructions: 1,500
- 20 calendar events x ~40 = 800
- 30 emails, subject + ~150-char snippet, x ~60 = 1,800
- Bible reading (~1,000 words at ~1.35 tokens/word, assumed) = 1,350
- 1,500-word article at ~1.35 = 2,000 (assumed; 1.3-1.4 tokens/word English)
- Total input = 1,500 + 800 + 1,800 + 1,350 + 2,000 = 7,450, rounded to 7,500.

Output assumptions: briefing text ~700 tokens; 8 quiz questions with options and answers ~600; total 1,300. For the mid model, add 1,000 thinking tokens (billed as output) as a variant.

Arithmetic (cost = tokens x price / 1,000,000), one call/day, 30-day month:
- A. Flash-Lite 3.5 standard: in 7,500 x 0.30 = $0.00225; out 1,300 x 2.50 = $0.00325; total $0.00550/day = $0.165/month.
- B. Flash-Lite batch (50%): $0.00275/day = $0.083/month.
- C. Flash-Lite with 1,500-token cached prefix: saving 1,500 x (0.30 - 0.03)/1e6 = $0.000405; total $0.00510/day = $0.153/month (storage on a 1,500-token prefix is negligible, but only worthwhile if prefix meets the minimum cache size, unverified).
- D. 3.8 Flash at 2027 price, no thinking: in 7,500 x 1.50 = $0.01125; out 1,300 x 7.50 = $0.00975; total $0.0210/day = $0.63/month.
- E. 3.8 Flash 2027 with 1,000 thinking tokens: out 2,300 x 7.50 = $0.01725; total $0.0285/day = $0.855/month.
- F. Same as E at current (to 12/31/26) price: 0.005625 + 2,300 x 3.75/1e6 (0.008625) = $0.01425/day = $0.43/month.
- G. E with batch: $0.01425/day = $0.43/month.
- H. E with 1,500 cached prefix: saving 1,500 x (1.50 - 0.15)/1e6 = $0.002025; total $0.02648/day = $0.79/month.
- Sensitivity, include ~500-token bodies for 30 emails (+15,000 input): Flash-Lite +$0.0045/day (+$0.135/mo); 3.8 Flash 2027 +$0.0225/day (+$0.675/mo).
- Shared content: Bible reading and article (3,350 tokens) are the same for all users, so they could be summarized and quizzed ONCE per day and reused. Per-user input then falls to ~4,100 (prompt + calendar + email). Inference, no source needed; cost of the shared part is amortized to near zero beyond a few users.

### Inferences
- Realistic planning range: $0.15-$0.90 per user per month on LLM alone. Even with 3x headroom the LLM is under $2.70/user/month.
- A two-stage design (Flash-Lite classifies/summarizes each email, 3.8 Flash composes) would land between A and E, about $0.3-0.5/month.
- Caching is a minor lever here because the per-user content dominates the prompt; batch (50%) and model choice are the big levers. Batch has latency (hours); a pre-morning overnight job fits.

### Gaps
- Real token counts: need to measure with the Gemini countTokens API on sample data.
- Minimum cacheable size and whether implicit caching applies: not verified.

## 3. Cost-control techniques

### Takeaway
No fetched source documents specific apps' routing practices. The techniques below come from the pricing page structure plus general engineering practice; treat them as recommendations, not as documented industry facts.

### Cited Findings
- Platform levers confirmed on the pricing page: cached-input price is 10% of standard input for 3.8/3.6 Flash and 3.5 Flash-Lite; batch is 50% of standard; Flash-Lite is 0.40x the 2027 input price of 3.8 Flash and 0.33x the output price ([pricing](https://aistudio.google.com/docs/pricing)).
- Fyxer reportedly repriced and imposes email-volume overage rules, indicating the vendor passes through volume-based cost — [dailyaifixs](https://dailyaifixs.com/blog/fyxer-ai-pricing-2026-the-email-overage-catch) (search snippet only; not fetched, low confidence). A Sacra page titled "Platform AI squeezes Fyxer margins" exists but was paywalled; no margin figure obtained.

### Inferences
- Route: small model first for per-item email and event summarization, mid model only for the final compose or when the user opts for "deep" mode.
- Limit input: send subject + first 150-300 chars only; cap at N emails; skip promo/Category labels before any LLM call.
- Skip unchanged days: hash the input set (events + new email IDs); if unchanged, reuse yesterday's output or skip delivery on weekends.
- Incremental: store per-email summaries (keyed by message ID) so each email is summarized once.
- Shared daily content (Bible, article, quiz) generated once for all users.
- Per-user daily token budget and monthly cap in the app, with hard fail to a cheaper model; billed project spend cap (Tier 1 billing cap $250 is itself an upper bound).
- Batch overnight; cache static system prompt.

### Gaps
- No documented case studies of routing/caching savings from real briefing apps found.

## 4. Comparable product prices

### Takeaway
Consumer/prosumer AI assistants run about $16-50/month; senior-focused services run $15-65/month plus device fees. A $5-15/month price is below most comparables, and LLM costs of under $1/user/month leave a wide gross margin. I found no public margin or churn figures and no public "we set it up for you" fee for software briefing apps, except ElliQ's hardware enrollment fee.

### Cited Findings
All figures are from search snippets; vendor pages were not fetched. Sources disagree and prices changed in 2026.
- Fyxer: Free (400 credits/mo), Pro $37/user/mo billed yearly ($49 monthly), Team $64 ($99 monthly), per sources dated Oct-Nov 2026; repriced Sept 2026. Earlier structure was Starter $30 / Professional $50 monthly ($22.50 / $37.50 annual) — [Usecarly](https://www.usecarly.com/blog/fyxer-ai-pricing/), [eesel](https://www.eesel.ai/blog/fyxer-ai-pricing), [dragapp](https://www.dragapp.com/blog/fyxer-pricing/). Conflict noted; verify on vendor page.
- Sunsama: about $20-25/mo monthly, $16-20/mo annual; no free plan, 14-day trial — [Capterra](https://www.capterra.com/p/145616/Sunsama/pricing/), [Morgen](https://www.morgen.so/it/blog-posts/sunsama-pricing).
- Motion: $19 (Pro AI) / $29 (Business AI) per seat annual; monthly figures $29-49; 7-day trial — [Lindy blog](https://www.lindy.ai/blog/motion-app-pricing), [Costbench](https://www.costbench.com/compare/superhuman-vs-motion/). Inconsistent across sources.
- Superhuman: roughly $25-30/mo (Starter ~$30 monthly, $25 annual); sources range $10-40 — [Costbench](https://costbench.com/compare/motion-vs-superhuman/).
- Lindy: $49.99/mo, 7-day trial (vendor's own blog, unconfirmed independently) — [Lindy](https://www.lindy.ai/blog/motion-app-pricing).
- ElliQ (senior companion device): one-time enrollment $249.99 covering shipping, install support, account setup, warranty, plus monthly subscription roughly $40-60 depending on plan — [ElliQ](https://elliq.com/products/lease-initiation), [ElliQ annual](https://elliq.com/products/annual-subscription).
- Care.coach: about $50-65/mo, with a ~$250-300 one-time device fee on one option — [care.coach](https://www.care.coach/pricing).
- Alexa Together: $19.99/mo; AloneAssist $14.99/mo (founder-reported, rivals $19-29.99); Renee $24.99/mo with $99.99 activation fee (2022, may be stale) — [seniorliving.org](https://www.seniorliving.org/?p=235281), [Fortune 2022](https://fortune.com/well/2022/10/07/renee-ai-driven-personal-health-assistant/).
- Clara: not found in results; not researched further.

### Inferences
- The only public assisted-onboarding fees are device-bundled (ElliQ $249.99, Renee $99.99, Care.coach ~$250-300). A one-time human setup fee of $50-100 for a software service is consistent with that range but is NOT a documented market price.
- A $9-15/month senior briefing sits at the low end of the market, near Alexa Together and AloneAssist.

### Gaps
- Gross margin, churn, and conversion figures for any comparable: not found (Sacra paywalled).
- Clara, Gmail-summary apps, senior concierge services' setup fees: not found.
- Vendor pricing pages not directly read.

## 5. Break-even

### Takeaway
At about $95/month fixed cost (assumed), a solo developer breaks even at roughly 11-12 paying users at $10/month, 22-26 at $5/month, and about 6 at $20/month, if Google's Tier 2 security assessment (~$540/yr, vendor-reported) is all that is required. If a Tier 3 assessment (~$4,500) were required, the break-even roughly quadruples.

### Cited Findings
- Railway: Hobby $5/mo, Pro $20/mo; the fee is also credit toward usage — [Railway docs](https://docs.railway.com/pricing/plans). Whether Pro is per seat is unclear across Railway pages.
- Google restricted-scope apps (e.g., Gmail) must pass an annual security assessment and renew yearly — [Google support](https://support.google.com/cloud/answer/13465431).
- CASA Tier 2 about $540 per app (basic plan); Tier 3 about $4,500 — vendor claim from [Switchlabs](https://www.switchlabs.dev/post/casa-tier-2-tier-3-security-review-providers-pricing-and-the-cheapest-option); not confirmed by Google. Whether Gmail scopes trigger Tier 2 in every case is anecdotal.
- MongoDB Atlas pricing: not found.

### Inferences (all assumptions)
Fixed monthly cost assumption: Railway Pro $20 + Atlas $30 (ASSUMED placeholder, unverified; free M0 would be $0) + CASA Tier 2 $540/12 = $45 = $95/mo. Payment fee assumed 2.9% + $0.30 per charge (Stripe standard rate from memory, unsourced). LLM per user: $0.165 (A, Flash-Lite) or $0.855 (E, 3.8 Flash 2027).
- $5/mo: net per user = 5 - 0.445 - 0.165 = $4.39 (Lite); 95/4.39 = 21.6, so 22 users. Mid: 5 - 0.445 - 0.855 = $3.70; 95/3.70 = 25.7, so 26.
- $10/mo: fee $0.59; Lite net $9.245, 95/9.245 = 10.3, so 11 users. Mid net $8.555, 11.1, so 12.
- $20/mo: fee $0.88; Lite net $18.955, 5.0, so 6. Mid net $18.27, 5.2, so 6.
- With a Tier 3 assessment ($4,500/12 = $375): fixed $425; at $10 Lite 425/9.245 = 46 users; at $20 Lite 425/18.955 = 22.4, so 23.
- Free users cost real LLM money ($0.165-0.86/mo each): at 10 free per paying user the LLM spend alone is $1.65-8.55 per paying user, so keep the free tier limited or on Flash-Lite and batch.
- Gross margin on LLM + payment fee: 87-92% at $10/mo (Lite: (10-0.59-0.165)/10 = 92.4%; mid: 85.6%).

### Gaps
- Atlas cost, actual hosting load, email/OAuth verification (brand verification) costs, legal/privacy review, support time: not researched or included.
- Whether Google will require Tier 2 or Tier 3 for this specific design: not determinable from sources.
