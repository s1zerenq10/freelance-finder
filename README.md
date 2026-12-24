# Freelance Finder — Render package

## Deploy on Render
1. Upload this folder to a GitHub repository.
2. In Render choose **New → Blueprint** and select that repository.
3. Render reads `render.yaml` and deploys the web service.
4. Open the generated `onrender.com` address.

## Included
- FastAPI server and health endpoint.
- SQLite storage and API for settings and manually added listings.
- Duplicate protection.
- Re-evaluation of saved listings via `POST /api/jobs/refresh`.
- Original responsive Freelance Finder interface.

## Important
The six sources currently open search pages; they do not automatically import listings.
The refresh endpoint re-evaluates listings already stored in the database. Automatic
collection requires a permitted API, RSS feed, partner integration, or export for each source.

SQLite on a free hosted instance may be reset when the service is redeployed or its
filesystem is replaced. For durable storage on Render, attach a persistent disk and set
`DATABASE_PATH` to a path on that disk (for example `/var/data/freelance_finder.db`).
