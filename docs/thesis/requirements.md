# Requirements

Numbered so that chapter 3 can state them and chapter 5 can check them. Evidence points to the
tests and documents that show each one is met. Test paths are under `backend/tests/` unless
they start with `frontend/`.

## Functional requirements

| ID | Requirement | Evidence |
|---|---|---|
| FR-01 | A visitor can register as a mentee or mentor and must confirm the e-mail address before signing in | `modules/auth/test_auth_api.py`, `modules/auth/test_email_flows.py` |
| FR-02 | A user can sign in, stay signed in through token refresh, sign out, and reset a forgotten password | `modules/auth/test_refresh_tokens.py`, `modules/auth/test_email_flows.py` |
| FR-03 | A user can turn on two-factor sign-in with a one-time code sent by e-mail | `modules/auth/test_two_factor_api.py`, `modules/auth/test_otp.py` |
| FR-04 | Access depends on the role: mentee, mentor or admin | `modules/users/test_users_api.py`, 403 cases across the API tests |
| FR-05 | A mentor can edit a profile: headline, bio, skills, hourly price, photo, location | `modules/mentors/test_mentors_api.py`, `modules/mentors/test_images.py` |
| FR-06 | An admin manages the skills catalog | `modules/skills/test_skills_api.py` |
| FR-07 | Anyone can browse published mentors with filters (skills, price, rating), full-text search with typo tolerance, sorting and pages | `modules/mentors/test_search_api.py` |
| FR-08 | Anyone can search mentors on a map: by area, within a radius, sorted by distance, near the current position; a mentor's exact address is never shown | `modules/mentors/test_location_api.py`, `modules/geo/test_places_api.py` |
| FR-09 | A mentor sets weekly working hours and exceptions; the system offers only free slots | `modules/availability/test_availability_api.py`, `modules/availability/test_slots.py` |
| FR-10 | A mentee requests a booking; the mentor confirms or declines; either side can cancel; finished sessions are completed automatically | `modules/bookings/test_bookings_api.py`, `modules/bookings/test_states.py`, `modules/bookings/test_maintenance.py` |
| FR-11 | Two bookings can never take the same time of one mentor or one mentee, even when sent at the same moment | `modules/bookings/test_overlap_race.py` |
| FR-12 | Both sides get e-mail reminders before a session, each one only once | `modules/bookings/test_reminder_claims.py`, `modules/bookings/test_booking_emails.py` |
| FR-13 | A mentee can review a completed session; the mentor's rating is updated | `modules/reviews/test_reviews_api.py`, `modules/reviews/test_rating_race.py` |
| FR-14 | Users get in-app notifications per role and event, delivered in real time | `modules/notifications/test_notifications_api.py`, `realtime/test_events_socket.py` |
| FR-15 | A mentee and a mentor can exchange chat messages in real time | `modules/chat/test_chat_api.py` |
| FR-16 | A visitor can leave a contact request without an account; an admin can list and export requests | `modules/leads/test_leads_api.py` |
| FR-17 | A user can describe a goal in their own words and any language and get matching mentors with a reason for each | `modules/ai/test_match_api.py`, [ADR-0028](../adr/0028-ai-search-and-models.md) |
| FR-18 | A user can ask an assistant about the site and get answers from the help articles with cited sources | `modules/ai/test_assistant_api.py`, [ADR-0029](../adr/0029-ai-assistant.md) |
| FR-19 | A user can generate a weekly learning plan for a goal and edit it | `modules/ai/test_plans_api.py`, [ADR-0031](../adr/0031-learning-plan.md) |
| FR-20 | A mentor gets an AI draft of a session summary from private notes and decides whether to share it | `modules/session_notes/test_session_notes.py` |
| FR-21 | Review comments with insults, threats, spam or personal data are hidden until an admin decides | `modules/reviews/test_moderation.py`, [ADR-0032](../adr/0032-ai-pipelines.md) |
| FR-22 | Contact requests get a topic and intent label to help an admin filter them | `modules/leads/test_classification.py` |
| FR-23 | Each role has a dashboard with its own figures | `modules/dashboard/test_dashboard_api.py` |

## Non-functional requirements

| ID | Requirement | Evidence |
|---|---|---|
| NFR-01 | **Security of sessions**: short-lived access tokens, rotated refresh tokens in an HttpOnly cookie, reuse of an old refresh token revokes the whole family | `modules/auth/test_refresh_tokens.py`, [ADR-0005](../adr/0005-auth-tokens.md) |
| NFR-02 | **Abuse protection**: rate limits on sign-in (10/min), registration, codes and e-mails; CAPTCHA on public forms | `core/test_rate_limit.py`, `modules/captcha/test_captcha_guard.py` |
| NFR-03 | **Inactivity sign-out**: the browser warns and then signs the user out after a period without input | `frontend/src/features/auth/__tests__/useInactivityTimer.spec.ts` |
| NFR-04 | **Uniform errors**: every error is an RFC 9457 Problem Details document | `core/test_problem_details.py`, [errors.md](../errors.md) |
| NFR-05 | **Bounded responses**: every list is paginated, at most 100 items per page | `core/test_pagination.py`, `db/test_pagination.py` |
| NFR-06 | **Performance**: keyset pages stay near 0.03 ms at 1 000 000 mentors; map and radius queries use indexes | [measurements.md §1–2](../measurements.md) |
| NFR-07 | **Scalability**: the API is stateless and scales by adding containers; two containers handle about 800 visits/s on the test machine | [measurements.md §4](../measurements.md) |
| NFR-08 | **Reliability of side effects**: e-mails, notifications and AI jobs are written in the same transaction as the change (outbox) and retried | `outbox/test_relay.py`, `outbox/test_booking_outbox.py` |
| NFR-09 | **Works without AI and without paid services**: AI is off by default and runs on a local model when on; the rest of the site keeps working if the model is down | `modules/ai/test_match_api.py::test_turned_off`, `modules/ai/test_plans_api.py`, [ADR-0028](../adr/0028-ai-search-and-models.md) |
| NFR-10 | **AI safety**: the model never decides order or visibility on its own; user text is treated as data; daily limit per user; no prompts in logs | [ADR-0028](../adr/0028-ai-search-and-models.md), [ADR-0032](../adr/0032-ai-pipelines.md) |
| NFR-11 | **Privacy**: no exact mentor addresses in public responses; no tokens, passwords or raw e-mails in logs | `modules/mentors/test_location_api.py` (location rounded), [ADR-0034](../adr/0034-observability.md) |
| NFR-12 | **Observability**: request metrics in Prometheus, dashboards and alerts in Grafana | `api/test_health.py`, [ADR-0034](../adr/0034-observability.md) |
| NFR-13 | **Portability**: the whole system starts with Docker Compose in development and production | [DEVELOPMENT.md](../DEVELOPMENT.md), [DEPLOYMENT.md](../DEPLOYMENT.md) |
| NFR-14 | **Maintainability**: strict typing (mypy strict, TypeScript), lint, automated tests and CI on every pull request | `.github/workflows/`, [ADR-0006](../adr/0006-tooling.md) |
| NFR-15 | **Accessibility and responsiveness**: every control has a label; pages work from 375 px wide | UI pass in PR #64 |

## Out of scope

Planned in the brief but not built: DocuSign e-signature, Kubernetes with autoscaling,
continuous deployment, a public demo server. They belong in the limitations and future work.
