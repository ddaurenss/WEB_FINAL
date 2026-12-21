# Render deployment

The repository root contains a Render Blueprint (`render.yaml`) for the Next.js web service, FastAPI service, and PostgreSQL database. All three are configured in Singapore. The API and web services receive their public URLs from Render at deploy time; the web client converts the API URL to `wss://` for live counters.

On an empty database, `SEED_CATALOG=true` adds the sample catalog and bundled video clips. It does not create demo student accounts. Set it to `false` before the first deploy if you want an empty catalog.

## Deploy

1. In the Render Dashboard, choose **New → Blueprint** and connect `ddaurenss/WEB_FINAL` on branch `main`.
2. Review the three resources and confirm the Blueprint. Render generates `ADMIN_PASSWORD` for the administrator account `admin@example.com`. Find the generated value in the API service's **Environment** settings.
3. Wait for the API, database, and web services to report **Live**. Open the web service URL and test registration, login, course viewing, and a live counter update.

## Free plan limits

The Blueprint uses free plans. Free web services can sleep after inactivity. With MEDIA_STORAGE=database, uploaded videos and posters are stored in PostgreSQL in 1 MiB chunks. Range requests read the requested chunks. The local Compose default remains filesystem storage.

Free Render Postgres has a 1 GB limit and expires 30 days after creation. Render does not back up free databases. Export a backup before expiry and keep it outside Render. Restoring it requires a new, empty database. See [Render free limits](https://render.com/docs/free) and [backup guidance](https://render.com/docs/postgresql-backups).

If the existing service is managed outside the Blueprint, set MEDIA_STORAGE=database in the API environment before deploying. Previously uploaded files that existed only on an ephemeral filesystem cannot be recovered after that filesystem is lost.

No production secrets belong in this repository. Render generates `SECRET_KEY` and `ADMIN_PASSWORD` during Blueprint setup.
