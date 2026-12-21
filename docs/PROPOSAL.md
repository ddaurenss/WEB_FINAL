# Project proposal: Course Catalog

## Scope

Build a course catalog with student registration, admin course and lesson management, protected video playback, learning progress, realtime counters, and AI-assisted course discovery.

## Additional features selected

1. **Similar courses (1 point)** — `GET /courses/{id}/similar` ranks courses by deterministic mock or live embedding similarity. The current course is removed from its own results. It needs no AI provider request in mock mode.
2. **Favorites (1 point)** — a student can save and remove courses, see saved status on catalog/course pages, and visit `/favorites`. A unique database constraint prevents duplicates. API tests cover wrong-role and duplicate scenarios.

This is two basic feature points, sufficient for a three-person team. Confirm or revise if the final team has four members.

## Architecture

Next.js server routes hold the JWT in an httpOnly cookie and forward protected requests to FastAPI. PostgreSQL stores catalog, enrollment, lesson, progress, embedding, and favorite data. Video files use a persistent Compose volume. Mock embeddings provide local search and recommendations without network access. Live AI uses the official OpenAI Python SDK when `AI_MODE=live` and a server-side key is configured.

## Risks and limits

Single API process for in-memory WebSocket fan-out and rate-limit state. Public deployment and shared storage are outside the current local run. The current smoke suite is below the TЗ's 50-check target; team member details and review history must be added by the team.
