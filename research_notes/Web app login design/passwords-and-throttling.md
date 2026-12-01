# Password storage and guess throttling for a small Python web app

Research date: 2026-11-30. Pages were fetched live that day. Some figures were summarised by the fetch tool rather than read verbatim, and they are flagged where it matters.

## OWASP Password Storage Cheat Sheet: algorithm order, minimum parameters, scrypt N=2^14 r=8 p=1, Python options, rehash on login

### Takeaway
OWASP ranks Argon2id first, then scrypt, then bcrypt (legacy only), then PBKDF2 (only when FIPS-140 is required). Its primary scrypt minimum is N=2^17, r=8, p=1. The app's N=2^14, r=8, p=1 is therefore below the minimum. OWASP's equivalent-cost list pairs N=2^14 with p=5, so p=1 at N=2^14 is far weaker than the allowed configuration. The simplest fix is to switch to argon2-cffi (MIT, stable) with at least m=19456 KiB, t=2, p=1, and to rehash on login.

### Cited Findings
- Algorithm order: 1) Argon2id, 2) scrypt "when Argon2id is not available", 3) bcrypt "legacy systems only", 4) PBKDF2 "when FIPS-140 compliance is required". The page says newer algorithms should be chosen for new applications. — [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) (fetched 2026-11-30; the page shows no version date)
- Argon2id minimum: m=19456 KiB (19 MiB), t=2, p=1. Equivalent alternatives, all with p=1: 46 MiB with t=1; 12 MiB with t=3; 9 MiB with t=4; 7 MiB with t=5. — [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- scrypt minimum: N=2^17 (128 MiB), r=8 (1024 bytes), p=1. Equivalent alternatives, all with r=8: N=2^16 with p=2; N=2^15 with p=3; N=2^14 with p=5; N=2^13 with p=10. — [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- bcrypt: minimum work factor 10, and enforce a 72-byte maximum password length. — [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- PBKDF2: HMAC-SHA256 600,000 iterations; HMAC-SHA512 220,000; HMAC-SHA1 1,400,000 (legacy, not for new systems). — [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- Upgrading: "The most common approach to upgrading the work factor is to wait until the user next authenticates", and then rehash with the new work factor. Legacy hashes should be replaced with direct hashes of the password at next login. Store the algorithm and work factor with each hash (for example in PHC string format) so mixed hashes can coexist. — [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- Salt: a unique salt per password is required, and most libraries generate it internally. A pepper is optional. It must be kept outside the database (vault or HSM), and if it is compromised, users must be forced to reset passwords. — [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- hashlib.scrypt signature (Python 3.15.2 docs): `hashlib.scrypt(password, *, salt, n, r, p, maxmem=0, dklen=64)`. It was added in Python 3.6. Salt should be about 16 or more bytes from os.urandom(). The docs note OpenSSL 1.1.0 defaults to a 32 MiB memory limit when maxmem is 0. The page gives no recommended n, r, p values and no memory formula. — [Python hashlib docs](https://docs.python.org/3/library/hashlib.html#hashlib.scrypt)
- argon2-cffi: version 25.1.0, released 2025-06-03. License is MIT. Development status is "5 - Production/Stable". It supports Python 3.8 to 3.14, on CPython and PyPy. — [PyPI argon2-cffi](https://pypi.org/project/argon2-cffi/)
- argon2-cffi docs: Argon2id is the recommended type. The `argon2.profiles` module has `RFC_9106_HIGH_MEMORY` (first recommended) and `RFC_9106_LOW_MEMORY` (second recommended). Since 21.2.0 the defaults come from RFC_9106_LOW_MEMORY, which the docs say take roughly 50 ms. Recommended salt is 16 bytes and hash is 16 bytes. — [argon2-cffi parameters](https://argon2-cffi.readthedocs.io/en/stable/parameters.html)
- argon2-cffi `check_needs_rehash(hash)` returns a bool, true if the hash was made with different parameters from the instance. The docs recommend calling it after every successful login, because that is when the cleartext password is available. `verify()` raises `VerifyMismatchError` on mismatch, and also `VerificationError` and `InvalidHashError`. — [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html)
- Alternative wrapper: pwdlib is a younger library built as a passlib replacement, because passlib breaks on Python 3.13+ (removed `crypt` module). This came from a web search summary, so treat it as secondary. — [pwdlib intro](https://polar.sh/frankie567/posts/introducing-pwdlib-a-modern-password-hash-helper-for-python), [PyPI pwdlib](https://pypi.org/project/pwdlib/0.1.0)

### Inferences
- N=2^14, r=8, p=1 uses about 16 MiB (128*N*r bytes = 16 MiB), against 128 MiB for the primary minimum. It matches none of OWASP's listed equivalents, because the N=2^14 equivalent requires p=5. Treat it as below the minimum.
- If the app must stay on hashlib.scrypt with no new dependency, the lowest compliant choice is N=2^17, r=8, p=1 with maxmem raised (about 128 MiB per hash, plus overhead, so set maxmem to roughly 144 MiB or more). Another option is N=2^15, r=8, p=3 (32 MiB, but three times the CPU work). Concurrent logins each allocate that memory, which matters on a small host.
- argon2-cffi's default (RFC 9106 low memory profile) is stronger than OWASP's minimum, so the defaults are a safe choice. The default is about 64 MiB per hash, which is a concern on small hosts. The OWASP minimum of 19 MiB is a lighter alternative via `PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)`. The exact default values were not shown on the docs pages, and the older signature (t=3, m=65536, p=4) may be outdated. Verify with `argon2.PasswordHasher()` or `get_default_parameters()` before relying on it.
- Rehash on login works for scrypt to Argon2id migration too. Store a PHC-style or prefixed hash string, verify with the old algorithm, then write a new Argon2id hash on success.

### Gaps
- OWASP page revision date was not shown. The fetch tool summarised the page rather than quoting it, so confirm exact wording against the live page before quoting in a report.
- argon2-cffi default numeric values were not confirmed from the docs.
- Hash-size and memory formula for hashlib.scrypt were not confirmed in Python docs (the 128*N*r figure is standard scrypt arithmetic, not from a fetched source).

## NIST SP 800-63B-4: length, composition, blocklists, rotation, Unicode, paste

### Takeaway
Single-factor passwords must be at least 15 characters (8 if used only as part of multi-factor). Verifiers should allow at least 64 characters. Composition rules and periodic rotation are banned. Passwords must be checked against a blocklist of common and compromised passwords. Paste and password managers must be allowed, and Unicode should be NFC-normalised.

### Cited Findings
- Source and date: SP 800-63B, part of the SP 800-63-4 suite. The page was timestamped 2025-08-26 and says it supersedes the earlier SP 800-63B. — [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Minimum length: 15 characters when the password is the only authentication factor (Sec. 3.1.1.2). 8 characters when used only within multi-factor authentication. — [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Maximum length: verifiers SHOULD permit at least 64 characters. Each Unicode code point counts as one character. — [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Composition rules (mixtures of character types): SHALL NOT be imposed. Verifiers SHOULD accept all printing ASCII and the space character, and SHOULD accept Unicode. — [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Blocklist: when a password is set or changed, the verifier must compare it against a list of known commonly used, expected, or compromised passwords. The whole password is compared, not substrings. Context-specific words (service name, username) are valid entries. If rejected, the user must pick another and be told why. — [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Rotation: periodic password changes SHALL NOT be required. A change must be forced on evidence of compromise. — [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Unicode: if Unicode is accepted, normalise with NFC before hashing. — [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Paste: verifiers SHALL allow password managers and autofill, SHOULD permit paste, and SHOULD offer an option to show the password while typing. — [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html)
- Storage: passwords must be salted (salt at least 32 bits) and hashed with a suitable password hashing scheme. Cost should be as high as practical and increased over time. A keyed-hash or encryption step with a separately stored secret key is a SHOULD. — [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html)
- OWASP agrees: minimum 8 with MFA and 15 without, maximum at least 64, and block common and breached passwords. — [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)

### Inferences
- A password-only small app should use a 15-character minimum, a maximum of at least 64 (OWASP warns about long-password DoS with some hashes, so cap near 64 to 128 characters at the request layer), no composition rules, no expiry, NFC normalisation, and a blocklist check at registration and password change.
- These normative words were relayed by the fetch tool, which read only the first 100,000 of about 289,000 characters. The sections used appear to be within that portion, but exact clause numbers beyond 3.1.1.2 are unverified.

### Gaps
- Exact minimum blocklist size was not found.
- The remaining 189,000 characters of the NIST page were not read.

## Breached-password checks: HIBP Pwned Passwords, offline lists, Python libraries

### Takeaway
The HIBP Pwned Passwords range API is free, needs no key, has no rate limit, and uses k-anonymity (only the first 5 hex characters of the SHA-1 are sent). It needs no attribution. Offline downloads are also available.

### Cited Findings
- Endpoint: `GET https://api.pwnedpasswords.com/range/{first 5 chars of SHA-1}` returns all matching suffixes with counts. You compare the rest of the hash locally. All 1,048,576 prefixes return HTTP 200. — [HIBP API v3](https://haveibeenpwned.com/API/v3#PwnedPasswords)
- `Add-Padding: true` pads responses to 800 to 1,000 entries (padded entries have count 0). — [HIBP API v3](https://haveibeenpwned.com/API/v3#PwnedPasswords)
- "There is no rate limit on the Pwned Passwords API." No API key or authentication. No licence or attribution is required, though attribution is welcome. — [HIBP API v3](https://haveibeenpwned.com/API/v3#PwnedPasswords)
- Offline: hashes are downloadable as SHA-1 or NTLM, via the `hibp password download` CLI or the open-source Pwned Passwords Downloader. — [HIBP API v3](https://haveibeenpwned.com/API/v3#PwnedPasswords)

### Inferences
- Privacy: only a 5-character prefix leaves the server, so the password and its full hash are not disclosed. Use a short timeout and fail open (or log) if the API is down, and check only at set/change time, not at every login.
- For a tiny app, a local common-password list is an alternative if outbound calls are unwanted, but the full offline set is large.

### Gaps
- Python libraries for HIBP checks (for example `pwnedpasswords`, `zxcvbn`, Django's validators) were not researched or verified. The HIBP page did not state a size for the offline files. The practical approach is a direct `requests`/`urllib` call, which is only a few lines.

## Rate limiting and lockout: OWASP and NIST, per-account versus per-IP, counters, is 5 per 15 min per account and 20 per IP reasonable

### Takeaway
NIST requires an effective rate limit and sets a hard ceiling of no more than 100 consecutive failures per account. OWASP says to key failure counters to the account rather than the source IP, and to use lockout carefully because it can be abused for denial of service. Progressive delays and CAPTCHA after a few failures are favoured over fixed permanent lockout. 5 per 15 minutes per account is well within these rules. 20 per address is a reasonable additional layer.

### Cited Findings
- NIST: verifiers must implement a rate-limiting mechanism that effectively limits failed attempts. Consecutive failures on a single account for a given authenticator must be limited to no more than 100, and agencies may set lower. Optional aids are bot-detection challenges, increasing wait times as failures near the limit, and risk-based controls. A successful login should reset the failure count. — [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html)
- OWASP: account lockout is the most common protection. Rather than fixed durations, "some applications use an exponential lockout". Care must be taken so lockout cannot be used to deny service to other users, and users should still be able to reset a forgotten password while locked. — [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- OWASP: "The counter of failed logins should be associated with the account itself, rather than the source IP address", to stop attackers rotating IPs. — [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- OWASP: CAPTCHA is defence in depth, not preventive. It is friendlier to require it only after a small number of failures. — [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- OWASP: MFA is "by far the best defense" against password attacks, though it may not be practical for every audience. — [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)

### Inferences
- 5 failures per 15 minutes per account is stricter than NIST's 100, so it is compliant. It is a temporary lockout, which limits DoS exposure. With a 15-character-minimum blocklist-checked password, an attacker is held to 480 guesses per day per account, which is ample protection. A fixed lockout does let an attacker keep a victim locked out, so prefer a short delay (for example exponential backoff) or an escalation path (password reset by email) over a hard lock.
- 20 per address per 15 minutes: reasonable as a secondary control, but OWASP says the account counter is the primary one. Shared IPs (school, office, NAT) can cause false positives, so make the IP limit looser than the account limit in aggregate, or key it on IP plus username. This is my judgement. No source gave a specific per-IP number.
- Counters: single instance, in-process memory (a dict with timestamps and a lock) is fine but resets on restart, so a restart clears lockouts. Use a database table when the app has more than one process or instance, and for persistence. For multi-instance, use a shared store (database or Redis) with atomic increments. These storage recommendations are my own reasoning and were not found in a fetched source.
- Count failures only against existing accounts and also against nonexistent usernames (a separate bucket) so the throttle itself does not reveal which accounts exist.

### Gaps
- No authoritative source gave specific per-IP numeric limits, or guidance on in-memory versus database counters. The OWASP Authentication Cheat Sheet figure of "max 2-3 lockouts, then permanent" was reported by the fetch tool and is unverified; I did not include it as a recommendation.

## Timing and enumeration protections for login

### Takeaway
Return the same generic message and status code whether the username does not exist, the password is wrong, or the account is locked, and make the processing path (including the expensive hash) equivalent so response times do not differ.

### Cited Findings
- Generic message: respond with the same generic error (example "Login failed; Invalid user ID or password.") whether the user ID is wrong, the account does not exist, or the account is locked or disabled. — [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- Timing: business logic can create a processing-time discrepancy that reveals valid accounts. Run the same processing path for every attempt so response times stay roughly constant. — [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- Status codes: different HTTP codes (for example 200 versus 403) can leak validity even with identical page text. — [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- Brute-force protection is also effective against enumeration at scale. — [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- argon2-cffi raises `VerifyMismatchError` for a wrong password, and `InvalidHashError` for a malformed hash. — [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html)

### Inferences
- For an unknown username, verify the submitted password against a precomputed dummy hash with the same parameters as real hashes, so the cost matches. Regenerate the dummy when parameters change.
- Do the same for locked accounts, and apply the same response for locked and wrong-password cases.
- Use `hmac.compare_digest` for any secret comparisons (tokens). Argon2 verification already does constant-time comparison internally. I did not confirm this in a fetched source.
- Registration, password reset, and "forgot password" flows also leak existence, and need the same generic wording ("if that account exists, we sent an email"). OWASP's page covers these, but I did not fetch the specific text.

### Gaps
- Constant-time details of argon2-cffi were not verified. The Python `hmac.compare_digest` recommendation was not confirmed in a fetched page (the hashlib docs mention it only in a BLAKE2 example).
