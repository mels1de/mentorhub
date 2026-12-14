# 0026 — Captcha on public forms

**Context.** Registration, login and the lead form are open to anyone, so bots can create
accounts, try leaked passwords and make us send emails. Rate limits per IP (ADR-0012) slow
down one address, but not many addresses at once.

**Decision.**
1. **Two providers behind the `CaptchaVerifier` port**: reCAPTCHA v3 (score) and Cloudflare
   Turnstile (pass/fail). `CAPTCHA_PROVIDER` picks one; `disabled` is the default, so local
   work and tests need no keys. A provider without keys stops the app at startup.
2. **The token travels in the `X-Captcha-Token` header** and is checked by a route
   dependency, `captcha("login")`. Request schemas and services don't know about it. It runs
   after the rate limit, so a flood is stopped before it costs a call to the vendor.
3. **The token must match the form.** The provider returns the action the token was issued
   for; a token from the lead form can't be used to log in. With reCAPTCHA the score must
   also reach `CAPTCHA_MIN_SCORE` (0.5, Google's suggested start).
4. **Fail open when the vendor is down** (timeout of 3 s, 429, 5xx): the request goes
   through, a warning is logged, rate limits still apply. A wrong secret is our mistake, not
   an outage: it is logged as an error and answered with 502.
5. **The browser asks the API which captcha to use** (`GET /captcha/config`) instead of
   reading build-time variables, so one frontend image works in every environment. A blocked
   script doesn't block the form: the request goes out without a token and the API answers
   `403 captcha_failed` with an explanation.
6. **The visitor's IP is not sent to the vendor.** It is optional in both APIs and is
   personal data.

**Alternatives.**
- *Token in the request body*: every form schema would carry a field its service ignores.
- *Fail closed*: stricter, but an outage at Google would lock all users out of login.
- *reCAPTCHA v2 checkbox*: interrupts everyone to stop a few.

**Consequences.** reCAPTCHA v3 has no second chance: a person with a low score is refused,
while Turnstile can show them an interactive check. Asking for an email code instead of
refusing would be the next step. Turnstile's published test keys accept everyone and never
return the action, so the action check is skipped for them, and production refuses to start
with them. Both vendors set their own cookies or read browser signals, which the privacy
policy has to mention.
