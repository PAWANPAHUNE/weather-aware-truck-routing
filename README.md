# Weather-aware truck routing

Compares up to three truck routes using the forecast **at the time the truck will reach each
point**, applies wind, rain, snow and load rules, and recommends one. React + Django.

Pick origin and destination from a dropdown of common freight cities, or type any city or address
to search.

**Live app:** https://weather-aware-truck-routing-ruddy.vercel.app (the free server can take about a
minute to wake).

## Run locally

Needs Python 3.12+ and Node 22+. No API keys.

```bash
# API on :8000
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
DJANGO_DEBUG=true python manage.py runserver 8000

# Web app on :5173 (second terminal)
cd frontend
npm install
npm run dev
```

Tests: `cd backend && pytest --cov=planner` and `cd frontend && npm test`. Tests never call the network.

## How it works

1. **Routes.** Valhalla truck routing. If fewer than three distinct routes come back, it also tries
   detours through points either side of the midpoint and drops near-duplicates.
2. **Checkpoints.** Every 10, 25 or 50 miles plus the destination. ETAs come from the router's
   per-segment times, not an average speed.
3. **Weather.** Open-Meteo hourly forecast, fetched in batches for a grid of cells and cached.
   If Open-Meteo refuses the server (see Limitations), the browser fetches the same forecasts and
   the server builds the plan from them.
4. **Risk.** Each checkpoint takes its worst condition. Load rules can only raise a level.
   The heatmap colours each corridor cell with the same load-adjusted levels.
5. **Recommendation.** Compared one tier at a time (below).
6. **Heatmap.** All 49 hours (0 to 48) arrive with the plan, so the slider only changes paint
   properties and never refetches.

```
backend/planner/domain/    risk rules, geometry, checkpoints, ranking (pure Python)
backend/planner/clients/   routing, weather and place search
backend/planner/services/  trip planning and heatmap corridor
frontend/src/              React app, MapLibre map
```

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Liveness; the web app calls it on load to wake a sleeping server |
| `GET /api/geocode?q=` | Place suggestions |
| `POST /api/plan` | `origin`, `destination` (`lat`, `lon`), `departure` (ISO 8601 with offset), `load_lb`, `interval_miles`. Answers `409` with `weather_urls` when the browser must fetch the forecasts, then accepts them as `weather` |

## Interpretation of the rules

| Question | Decision |
|---|---|
| Ranges share edges or leave gaps | Half-open bands; a shared edge goes to the higher level. Rain 1.00 and snow 3.0 are still Severe, since No Travel is "greater than" |
| Sustained wind or gusts | Rules apply to **gusts**, the usual hazard for high-sided vehicles. Both are shown |
| Where No Travel ranks | Above everything: fewest No Travel, then Severe, then High miles, then average risk, then travel time |
| "Average risk" | Levels scored 0-4, weighted by miles |
| When average risks tie | Compared in steps of 0.1. Otherwise a slower route can win only because its extra calm miles dilute the same exposure. Values either side of a step boundary still differ |
| Miles per checkpoint | Each covers half the distance to its neighbours, so totals equal route length. Totals can change with the interval |
| Slider hour 0 | The departure time |
| Rain | Open-Meteo `rain` plus `showers` |
| Hourly values | Read from the hour mark following the ETA, since gusts and precipitation describe the preceding hour |

## Limitations

- The public Valhalla server rejects truck trips over about 1,500 km straight-line. Longer trips use
  OSRM **car** routing, and the app says so. Truck height and weight restrictions are not checked there,
  and the load weight is not sent to either router; it affects risk only.
- Long trips use a coarser weather grid to stay within Open-Meteo's free per-minute limit, and the
  app says so. Several large plans within a minute can still hit that limit.
- Free hosting shares one outbound address between many apps, and Open-Meteo's daily quota is
  counted per address. When it is used up, forecasts come through the visitor's browser. The server
  checks their shape and time window but cannot prove they are genuine, so such plans are never
  cached or shared with other visitors.
- Departures must fall within the forecast range (about the next 12 days).
- No hours-of-service breaks: ETAs assume continuous driving.
- Public OpenStreetMap-based services (Valhalla, OSRM, Photon, OpenFreeMap) and Open-Meteo's free
  tier are for light, non-commercial use. Production use needs paid or self-hosted services.

## Deploy

- **API (Render):** create a Blueprint from this repository (`render.yaml`) and set
  `CORS_ALLOWED_ORIGINS` to the web app's address.
- **Web (Vercel):** import the repository, set the root directory to `frontend`, and set
  `VITE_API_URL` to the API address.
