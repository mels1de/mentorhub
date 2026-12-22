# Existing solutions

Facts for chapter 1, collected on **22 December 2026**. Most come from the platforms' own
help pages and marketing, and prices change: open each page again before citing it, note the
access date, and prefer the help-centre pages over blogs (some blogs are written by
competitors).

## MentorCruise

- **Model:** long-term mentorship by monthly subscription; each mentor sets a price in USD;
  one 7-day free trial per mentor; cancel any month.
- **Format:** regular video calls (weekly, biweekly or monthly), asynchronous chat between
  calls, or both.
- **Money:** the mentee pays the mentor's price; the platform takes a commission from the
  mentor's side.
- **Also:** an offer for companies (team plans).
- Sources: [How do payments work?](https://help.mentorcruise.com/articles/cost/),
  [For employers](https://mentorcruise.com/teams/info/).

## ADPList

- **Model:** a community of volunteer mentors (claims 40 000+ in 140+ countries; design,
  product, engineering, AI). Its own pages disagree on price: some say free for mentees,
  others that booking needs a paid "ADPList Verified" membership — check before citing.
- **Booking:** browse by expertise, company, location or availability; book a 1:1 session of
  30–60 minutes in the mentor's calendar; video call; review afterwards; book again.
- **Mentors** set their own schedule and can cap sessions for new mentees.
- Sources: [Find a mentor](https://adplist.org/find-a-mentor),
  [How can I book more sessions](https://intercom.help/adplist-community/en/articles/9890952-how-can-i-book-more-sessions),
  [Free mentorship programs](https://adplist.org/guides/free-mentorship-programs).

## Codementor

- **Model:** on-demand help for programmers; live 1:1 sessions by screen share, video or
  text; also longer mentorship and freelance jobs.
- **Money:** billed per minute at the mentor's rate, minimum 15 minutes; help centre lists
  about USD 8–15 per 15 minutes for new mentors and 15–30 for experienced ones, plus a
  service fee per transaction.
- Sources: [How much do sessions cost?](https://support.codementor.io/en/articles/4222721),
  [How does billing work?](https://support.codementor.io/en/articles/4221825).

## Comparison (draft — check every cell before use)

| Aspect | MentorCruise | ADPList | Codementor | MentorHub |
|---|---|---|---|---|
| Relationship | Long-term, monthly | Single sessions, repeatable | On demand, per minute | Single sessions in slots, repeatable |
| Price | Mentor sets, monthly USD | Free / membership (unclear) | Mentor sets, per 15 min + fee | Mentor sets hourly price |
| Booking | Through the subscription | Mentor's calendar | Start a live session | Free slots from working hours, confirmed by the mentor; overlaps impossible |
| Search | Filters by category | Expertise, company, location, availability | Skills | Filters, typo-tolerant text, **map and radius**, **free-text goal in any language (vectors)** |
| AI | To be checked | To be checked (has an `/ai` page) | To be checked | Matching with reasons, cited assistant, learning plan, summaries, moderation — on a **local model** |
| Real time | Chat | — | Live session | Notifications and chat over WebSocket |

## Questions the chapter should answer (the author's analysis)

- Which needs do the three cover well, and which do they leave open?
- What does a mentee lose when search works only with fixed categories and English?
- What are the costs and privacy consequences of AI that runs on an outside service compared
  with a local model?
- Why are single bookable sessions chosen over subscriptions for MentorHub?
