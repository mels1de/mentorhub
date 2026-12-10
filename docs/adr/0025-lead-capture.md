# 0025 — Lead capture and follow-up emails

**Context.** People who aren't ready to register should still be able to say what they want
to learn and get mentor suggestions. That is email marketing: it needs recorded consent,
an easy opt-out, campaign attribution and a sequence that never sends twice.

**Decision.**
1. **`POST /leads`, no account**: name, email, goal, `consent: true` (anything else is 422),
   optional `utm_source/medium/campaign` taken from the landing URL. `consent_at` and a
   `consent_version` of the wording are stored (GDPR: proof of what was agreed and when).
   Rate-limited per IP.
2. **One lead per email** (`citext` unique). A repeat submission updates the goal and the
   consent, and the API answers `202 {"status": "received"}` either way, so the form can't
   be used to find out whether an address is known. A fresh consent clears an earlier
   opt-out.
3. **A three-email sequence** on days 0, 3 and 7: welcome with the goal and top-rated
   mentors, then the top mentors and an invitation to register, then a last nudge. The first
   one is staged in the outbox with the lead itself; later ones by a job every 5 minutes
   that claims due leads with one `UPDATE … WHERE id IN (SELECT … FOR UPDATE SKIP LOCKED)
   … RETURNING`, moving `followups_sent` and `next_followup_at` in the same statement
   (pattern of ADR-0021), and stages them in the outbox (ADR-0024).
4. **Unsubscribe link with an HMAC token** (`secret_key`, per lead, compared in constant
   time) in every email. The link opens a page that unsubscribes on a button click, via
   `POST`: mail scanners and link previews open `GET` links on their own.
5. **Admin list and CSV export.** The CSV is streamed row by row; cells starting with
   `= + - @` are prefixed with `'` so spreadsheet apps don't run them as formulas (CSV
   injection).

**Alternatives.**
- *A marketing service (Mailchimp, HubSpot)*: better deliverability and analytics, but
  personal data in a third party and an integration to maintain for three emails.
- *Unsubscribe by GET*: one click for people, but scanners would unsubscribe them silently.
- *Requiring double opt-in*: stronger proof of consent; adds a confirmation round-trip
  before the first useful email. A candidate for production.

**Consequences.** Converting a lead into a user (same email registering later) isn't
linked yet. Deliverability (SPF/DKIM, bounces) is a production concern (Phase 7).
