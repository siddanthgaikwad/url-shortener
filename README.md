# URL Shortener

Live demo: https://url-shortener-nine-pi-95.vercel.app

Flask URL shortener with a web UI, short-code generation, redirects, click tracking and stats API. Production storage uses MongoDB Atlas so links persist on serverless hosting; SQLite is only a local fallback.

## Features
- Create short URLs from the web UI or `POST /shorten`
- Redirect via `GET /<short_code>` with click tracking
- Stats via `GET /stats/<short_code>`
- Recent links via `GET /api/recent`
- Health check via `GET /health`
- Sample seeded links: `/portfolio`, `/github`, `/linkedin`, `/instastay`, `/jharkhand`

## Tech Stack
Python, Flask, MongoDB Atlas, Vercel

## Environment
`MONGODB_URI`, `MONGODB_DB=url_shortener`
