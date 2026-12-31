# URL Shortener

Live demo: https://sniproute.vercel.app

Flask URL shortener with a web UI, short-code generation, redirects, click tracking and stats API. Production storage uses MongoDB Atlas so links persist on serverless hosting; SQLite is only a local fallback (on Vercel it would live in ephemeral `/tmp`, so it is not used for the live demo).

## Features
- Create short URLs from the web UI or `POST /shorten`
- Redirect via `GET /<short_code>` with click tracking
- Stats via `GET /stats/<short_code>`
- Recent links via `GET /api/recent`
- Health check via `GET /health` (also verifies the configured storage)
- Sample seeded links: `/portfolio`, `/github`, `/linkedin`, `/instastay`, `/jharkhand`

## Tech Stack
Python, Flask, MongoDB Atlas (SQLite fallback locally), Vercel

## Run locally
Requires Python 3.10+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
# open http://localhost:5000
```

Without `MONGODB_URI` it uses SQLite at `SQLITE_PATH` (default `/tmp/urls.db`).
To use MongoDB instead, copy `.env.example` values into your shell/Vercel env:

```bash
export MONGODB_URI='mongodb+srv://<username>:<password>@<cluster>/<database>?retryWrites=true&w=majority'
export MONGODB_DB=url_shortener
```

## Tests
```bash
python -m unittest test_app -v
```
Tests run against a temporary SQLite database; no MongoDB or secrets needed.

## Docker (optional)
```bash
docker compose up --build
# open http://localhost:5000
```
Compose restarts the container `unless-stopped`, health-checks `/health`, and
keeps the SQLite fallback on a named volume. Set `MONGODB_URI` in a local
`.env` (never commit it) to use MongoDB Atlas instead.

## Environment
`MONGODB_URI`, `MONGODB_DB=url_shortener`, optional `SQLITE_PATH`, `PORT` (default 5000)

## Architecture
Single Flask app (`app.py`, storage layer in `db.py`) serving the web UI, redirect route and JSON APIs. Production (Vercel, via `api/index.py` + `vercel.json`) stores links in MongoDB Atlas; locally it falls back to SQLite. Gunicorn serves the Docker image.

## API
- `POST /shorten` — create a short link
- `GET /<short_code>` — redirect (increments click count)
- `GET /stats/<short_code>` — click stats
- `GET /api/recent` — recent links
- `GET /health` — health + storage check

## Limitations
- Sample seeded links (`/portfolio`, `/github`, `/linkedin`, `/instastay`, `/jharkhand`) are demo shortcuts.
- SQLite fallback is for local/Docker use; on serverless hosting it would be ephemeral, so the live demo requires MongoDB Atlas (`MONGODB_URI`).
- No user accounts, link expiry, editing or abuse/rate-limit controls — a portfolio demo, not a public shortening service. Only shorten URLs you trust.

## Author
Gaikwad Siddanth — https://github.com/siddanthgaikwad · https://www.linkedin.com/in/siddanthgaikwad
