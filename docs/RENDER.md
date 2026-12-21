# Render deployment

The repository root contains a Render Blueprint (`render.yaml`) for the Next.js web service, FastAPI service, and PostgreSQL database. All three are configured in Singapore. The API and web services receive their public URLs from Render at deploy time; the web client converts the API URL to `wss://` for live counters.

On an empty database, `SEED_CATALOG=true` adds the sample catalog and bundled video clips. It does not create demo student accounts. Set it to `false` before the first deploy if you want an empty catalog.

## Deploy

1. In the Render Dashboard, choose **New → Blueprint** and connect `ddaurenss/WEB_FINAL` on branch `main`.
2. Review the three resources and confirm the Blueprint. Render generates `ADMIN_PASSWORD` for the administrator account `admin@example.com`. Find the generated value in the API service's **Environment** settings.
3. Wait for the API, database, and web services to report **Live**. Open the web service URL and test registration, login, course viewing, and a live counter update.

## Free plan limits

The Blueprint uses free plans to avoid starting a paid service. Free web services can sleep after inactivity, and the free PostgreSQL database expires after 30 days. Free web services have no persistent disk, so videos uploaded by an administrator can disappear when the API service restarts or redeploys. Seed videos are copied from the application image on API startup. For durable uploads and a long-lived database, upgrade the database and API service and attach a persistent disk to the API before using it as a long-term public site.

No production secrets belong in this repository. Render generates `SECRET_KEY` and `ADMIN_PASSWORD` during Blueprint setup.
