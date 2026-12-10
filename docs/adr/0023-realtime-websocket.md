# 0023 — Real-time updates: one WebSocket per tab, Redis pub/sub fan-out, ticket auth

**Context.** The unread badge and the bookings list should update when something happens,
not after the next 30-second poll. Several API replicas may run behind a load balancer, and
events are produced in Celery workers, not in the API process that holds the socket.

**Decision.**
1. **`/ws/events`**, server → client only. Messages are hints (`{"type": "notification",
   "kind": …}`), not data: the client refetches through the normal REST API, which already
   handles authorisation, pagination and caching. A `ping` every 25 s keeps proxies from
   closing idle sockets.
2. **Redis pub/sub, channel `user:<id>`.** Whoever produces an event (here the Celery task
   that stores notifications, after its commit) publishes; every API replica subscribed for
   that user forwards it. No sticky sessions, no replica-to-replica calls. The server
   subscribes before `accept()`, so nothing published after the client sees the socket
   open is lost.
3. **Authentication by a single-use ticket.** Browsers can't send headers with
   `new WebSocket()`, and an access token in the URL would land in proxy logs. The client
   calls `POST /api/v1/realtime/ticket` (normal bearer auth) and gets a random ticket valid
   for 30 s, stored hashed in Redis and consumed with `GETDEL` on connect. A missing, forged
   or reused ticket closes the handshake with code 4401.
4. **Client** (`RealtimeConnection.vue`): one socket per tab while logged in; on open and on
   every `notification` it invalidates the notifications and bookings queries (catching up
   on anything missed while offline); on close it reconnects with exponential backoff and
   jitter (1 s … 30 s) and a new ticket; on logout it closes for good.
5. **Polling stays as the fallback**: the badge polls every 30 s only while the socket is
   down (`refetchInterval` depends on the connection state).
6. Measured end to end on the dev stack (Vite proxy → API → Redis ← worker): a booking
   request reached the mentor's open socket ~140 ms after the POST.

**Alternatives.**
- *Server-Sent Events*: simpler and HTTP-only, a good fit for one-way pushes; but the same
  header problem (EventSource can't send them) and HTTP/1.1 connection limits per host.
  WebSockets also serve the chat-like features planned later.
- *Pushing full payloads*: saves a request, but duplicates authorisation and serialisation
  in a second channel.
- *Polling only*: simplest, but up to 30 s late and a request per tab every 30 s.
- *Access token as the first message*: works, but the socket is open unauthenticated until
  then and every replica must handle that state.

**Consequences.** Pub/sub is fire-and-forget: a message published while a tab is
reconnecting is lost, which is why the client refetches on every (re)connect. Each open
socket holds one Redis pub/sub connection on its replica.
