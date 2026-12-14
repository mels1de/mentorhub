# 0027 — Map-based mentor search: PostGIS, MapLibre, approximate locations

**Context.** Some mentees want to meet in person. The catalog needs search by distance and
by the visible map area, combined with the existing filters, without publishing where
mentors live and without a paid maps account.

**Decision.**
1. **Only an approximate point exists.** Coordinates are rounded to 0.01° (about 1 km) when
   they are saved; the exact ones are never stored. Hiding an exact point only in the
   response is not enough: with `radius_km` or distances computed from it, anyone could
   query from three places and triangulate the address. The visitor's own position ("Near
   me") is rounded the same way in the browser, before it reaches a URL or a log.
2. **`latitude` / `longitude` columns plus a generated `geog geography(Point, 4326)`** with
   a GiST index. The index can't drift from the numbers, and reading a profile needs no
   geometry parsing. A CHECK keeps city and coordinates all set or all NULL (online only).
3. **Location is one more filter of `GET /mentors`**:
   - `lat`, `lng`, `radius_km` (≤ 500) → `ST_DWithin` on geography: metres on the globe;
   - `sort=distance` → the `<->` operator, which can read the index in order; every card
     gets `distance_km`; online mentors come last;
   - `bbox=west,south,east,north` → plain comparisons of latitude and longitude on a B-tree
     index. A geography box has great-circle edges: between 80°W and 80°E its 60° north edge
     bulges far to the north and would match mentors outside the screen. `west > east`
     means the area crosses the 180° meridian.
4. **`GET /mentors/map`** returns light markers for all matches (at most 1000, best rated
   first, with a `truncated` flag), because a page of 12 cards is not a map. MapLibre
   clusters them in the browser.
5. **MapLibre GL + OpenFreeMap tiles + Photon geocoder**, all on OpenStreetMap data, no keys
   or billing. The map is a separate chunk (300 kB gzipped) loaded only when opened.
6. **Geocoding goes through our API** (`GET /geo/places`, `Geocoder` port): the vendor sees
   our server, not visitors; answers are cached in Redis for 7 days and rate-limited. The
   search runs on Enter, not on every key, because the public Photon server asks for light
   use. Only towns and districts are offered, never streets.
7. **"Search this area" is a button**, so panning doesn't send a request per move. Place,
   radius and area live in the URL like the other filters.

**Alternatives.**
- *Google Maps* (first plan): familiar and has better autocomplete; needs a billing account,
  two restricted keys and paid quotas. The PostGIS part would be the same.
- *Nominatim*: its policy forbids autocomplete and allows one request per second.
- *Random offset of the point*: if it changes per request, averaging reveals the original.
- *Clustering on the server* (`ST_ClusterDBSCAN`, `ST_SnapToGrid`): needed for hundreds of
  thousands of markers, costs a query per zoom level.

**Consequences.** Mentors in the same 1 km cell share one point; clicking such a cluster
lists them instead of zooming in. The city name comes from the mentor's browser and is
trusted like the headline: it is text on their own profile. The public Photon and tile
servers give no uptime guarantee; production would host Photon itself (`GEOCODER_URL`).
