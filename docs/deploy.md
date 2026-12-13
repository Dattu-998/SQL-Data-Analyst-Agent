# Deploying

Three pieces, all on free plans:

| Piece | Where | What |
|---|---|---|
| Database | Supabase (Singapore) | The `shop` schema in the project's `postgres` database; roles `shop_owner` and `agent_ro` |
| API | Render (Singapore) | FastAPI, from `render.yaml` |
| Web app | Vercel | The static `web/` folder; `web/config.js` points it at the API |

## 1. Database (Supabase)

1. Create a project and note its reference (`<ref>`) and the **Session pooler** host from
   *Connect* (IPv4; Render cannot reach the IPv6-only direct host).
2. Create the roles and the schema as `postgres`:
   ```powershell
   psql "host=<pooler-host> port=5432 dbname=postgres user=postgres.<ref> sslmode=require" `
     -v owner_pw=<owner password> -v agent_pw=<agent password> -f db/supabase_setup.sql
   ```
3. Load the data as `shop_owner` and check the agent role cannot write (expected fingerprint
   `56ba4b4dbec0088f4bf826410136d2c5`), with these env settings:
   `PG_HOST=<pooler-host> PG_PORT=5432 PG_DATABASE=postgres PG_SSLMODE=require PG_USER_SUFFIX=.<ref>`
   ```powershell
   .\.venv\Scripts\python scripts\rebuild_db.py
   .\.venv\Scripts\python scripts\check_env.py
   ```

`agent_ro` is read-only on the server (`default_transaction_read_only`), has a 5 s statement
timeout and can only read schema `shop`. The `shop` schema is not exposed through Supabase's REST
API. Free projects pause after a week without activity; restore them from the dashboard.

## 2. API (Render)

1. Render dashboard: **New → Blueprint**, pick this repository. Render reads `render.yaml`: one free
   web service, `sql-analyst-agent-api`, built from `requirements.lock`.
2. Enter the two secrets it asks for: `AGENT_RO_PASSWORD` and `LLM_API_KEY` (a Groq key). The owner
   password is never needed on the server.
3. Check `https://<service>.onrender.com/health` and `/docs`.

`CORS_ORIGINS` must hold the Vercel URL; `ASK_LIMIT_PER_HOUR` (20) caps questions per address,
so the public page cannot use up the LLM quota. The free service sleeps after 15 minutes idle.

## 3. Web app (Vercel)

1. Vercel: **Add New → Project**, import this repository, set **Root Directory** to `web`,
   framework **Other**, no build command.
2. If the Render URL differs from the one in `web/config.js`, change it there and push.
3. If the Vercel URL differs from `CORS_ORIGINS` on Render, change it there.
