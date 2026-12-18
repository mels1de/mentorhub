# API error types

Every error response is [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) Problem Details
(`Content-Type: application/problem+json`). Domain errors point their `type` at an anchor
below and repeat it as the `code` extension, which clients should switch on. Framework errors
(unknown route, wrong method) use `type: about:blank` and have no `code`.

Every body carries `request_id` (same value as the `X-Request-ID` header); `5xx` responses
never include internal details — search the logs by `request_id` instead.

```json
{
  "type": "https://github.com/mels1de/mentorhub/blob/main/docs/errors.md#not_found",
  "title": "Not Found",
  "status": 404,
  "detail": "Skill 42 not found",
  "instance": "/api/v1/skills/42",
  "code": "skill_not_found",
  "request_id": "01a1a5f4-e53b-7666-8571-610396e2a613"
}
```

Feature modules add their own codes here when they subclass these.

## internal_error
`500`. Unexpected server error. No `detail`.

## service_busy
`503`. Every database connection of the API process was busy for `DB_POOL_TIMEOUT` seconds:
the API is overloaded. Carries `Retry-After`; nothing was changed, so the request is safe to
repeat.

## validation_error
`422`. Request failed schema validation. Extension `errors: [{loc, msg, type}]`; submitted
values are never echoed back.

## invalid_cursor
`422`. The pagination `cursor` is malformed, tampered with, or from another endpoint. Restart
from the first page (omit `cursor`).

## business_rule_violation
`422`. Input is well-formed but breaks a domain rule.

## invalid_link
`422`. An email link (verification, password reset) is unknown, expired, already used, or
replaced by a newer link. Ask for a new email.

## not_authenticated
`401`. Missing or invalid credentials. Carries `WWW-Authenticate: Bearer`.

## invalid_credentials
`401`. Wrong email or password. The same answer for an unknown email, so it can't be used to
find out who is registered.

## invalid_token
`401`. The access token is missing, malformed or expired, or the refresh cookie is missing,
unknown or already used. Clients call `POST /api/v1/auth/refresh` once, then send the user to
the login page.

## refresh_token_reused
`401`. An already-exchanged refresh token was presented again. The whole login session was
revoked because the token may have been stolen; the user has to log in again.

## invalid_otp
`401`. The login code is wrong, or the challenge expired. Extension `attempts_left` when the
code was wrong.

## permission_denied
`403`. Authenticated, but not allowed to do this.

## account_disabled
`403`. The account exists but was deactivated by an admin.

## not_found
`404`. The resource does not exist (or is hidden from this user).

## conflict
`409`. The request conflicts with the current state (duplicate, concurrent change).

## email_not_verified
`422`. The action needs a verified email: enabling 2FA or publishing a mentor profile.

## rate_limited
`429`. Too many requests from this client (or for this account). Carries `Retry-After`
(seconds) and the same value as the `retry_after` extension.

## otp_locked
`429`. Too many wrong login codes; the account can't finish a login until `Retry-After`
seconds have passed.

## email_taken
`409`. Registration with an email that already has an account (case-insensitive).

## skill_not_found
`404`. No such skill, or it is archived and the caller is not an admin.

## skill_exists
`409`. Another skill (possibly archived) already has this name or an equivalent spelling.

## mentor_not_found
`404`. No such published mentor; on `/mentors/me`, the profile has not been created yet.

## mentor_profile_conflict
`409`. Two requests created the same profile at once; reload and retry.

## unknown_skills
`422`. Some skills do not exist or are archived. Extension `skill_ids` lists them.

## invalid_avatar
`422`. The uploaded file is missing, too big, not a JPEG/PNG/WebP image, or changed after it
was uploaded.

## override_out_of_range
`422`. An availability override starts before today or ends more than 365 days ahead, both
counted in the mentor's time zone.

## booking_not_found
`404`. No such booking, or the caller is neither its mentee nor its mentor.

## slot_unavailable
`422`. The requested time is outside the mentor's working hours, less than an hour ahead or
more than 60 days ahead.

## slot_taken
`409`. The mentor already has a pending or confirmed booking that overlaps this time.

## mentee_busy
`409`. The mentee already has a pending or confirmed session at this time.

## booking_state_conflict
`409`. The booking's current status doesn't allow this action (e.g. confirming a cancelled
booking).

## booking_time_rule
`422`. The action is not allowed at this time: confirming or cancelling after the start,
completing before the end.

## notes_not_found
`404`. The mentor has written no notes for this session, or has not shared them yet.

## notes_not_allowed
`422`. Notes can be written only for a completed session.

## notes_shared
`409`. The summary is already shared: change the summary itself, not the notes.

## chat_not_found
`404`. No such chat, or the caller is not one of its two people.

## review_not_found
`404`. No such review, or the booking has no review yet.

## review_exists
`409`. This booking already has a review.

## review_not_allowed
`422`. Only a completed session can be reviewed.

## review_locked
`422`. A review can be changed or deleted only within 7 days of writing it.

## captcha_failed
`403`. The captcha token in `X-Captcha-Token` is missing, expired, already used, issued for
another form, or scored too low. Get a new token and retry.

## chat_not_found
`404`. No such AI conversation, or it belongs to someone else.

## conversation_full
`409`. The AI conversation reached its 50 questions. Start a new one.

## plan_not_found
`404`. No such learning plan, or it belongs to someone else.

## plan_conflict
`409`. Another plan is still being written, or this one is not ready yet.

## ai_disabled
`503`. AI features are turned off on this server (`LLM_PROVIDER`, `EMBEDDINGS_ENABLED`).

## upstream_error
`502`. An external service (storage, email, captcha, maps, LLM) returned an unusable answer.

## upstream_unavailable
`503`. An external service timed out or is down. Safe to retry later.
