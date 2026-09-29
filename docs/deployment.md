# Deployment guide (free tier)

Architecture: **Neon** (hosted Postgres) <- **GitHub Actions** (daily refresh) and -> **Streamlit Community Cloud** (the app).
Once this is set up the app and the daily refresh run without a local machine. Everything below uses free plans; the
database is about 70 MB (the Neon free plan allows 500 MB). These steps create accounts and hold secrets, so they are
done by hand.

## 1. Put the code on GitHub
1. Create a **private** repository on github.com (private keeps your project safe while you are still learning).
2. In the project folder:
   ```bash
   git add .
   git commit -m "Initial commit"
   git branch -M main
   git remote add origin https://github.com/<you>/<repo>.git
   git push -u origin main
   ```
   `.env` is in `.gitignore`, so your password is not uploaded. Check with `git status` that `.env` is not listed.

## 2. Create the hosted database (Neon)
1. Sign up at neon.tech, create a project, copy the **connection string**
   (looks like `postgresql://user:password@ep-xxx.neon.tech/neondb?sslmode=require`).
2. Load it into your local `.env` **temporarily** (or set it in the terminal) and build the tables + data from scratch:
   ```powershell
   $env:DATABASE_URL = "<paste connection string>"
   python scripts/run_pipeline.py init-db
   python scripts/run_pipeline.py full        # ~15-25 minutes; this also proves the pipeline works off your laptop
   ```
   Unset it afterwards (`Remove-Item Env:DATABASE_URL`) so local runs go back to your local database.
3. In Neon's SQL editor, run `sql/readonly_role.sql` (change the password and database name). This creates a
   read-only user for the public app.

## 3. Automatic daily updates (GitHub Actions)
1. Repository > Settings > Secrets and variables > Actions > **New repository secret**:
   name `DATABASE_URL`, value = the **owner** connection string from Neon.
2. `.github/workflows/daily_refresh.yml` then runs on weekdays at 19:00 IST (prices, indicators, scores) and monthly
   for the full refresh. Test it now: Actions tab > "Refresh data" > **Run workflow**.
3. Check the run is green and that "Data as of" in the app header moves to today.

## 4. Deploy the app (Streamlit Community Cloud)
1. share.streamlit.io > New app > pick your repo, branch `main`, main file `app/dashboard.py`, Python 3.12.
2. Advanced settings > Secrets, paste (using the **read-only** user):
   ```toml
   DATABASE_URL = "postgresql://equity_reader:<password>@ep-xxx.neon.tech/neondb?sslmode=require"
   ```
3. Deploy. You get a public URL like `https://<name>.streamlit.app`.

## Things to know
- **Yahoo Finance from the cloud:** it is an unofficial source and sometimes rate-limits shared cloud IP addresses.
  If a scheduled run fails with empty downloads, re-run it, or run `python scripts/run_pipeline.py daily` from your
  own PC with `DATABASE_URL` set. The pipeline continues past a failed step and exits non-zero, so you will see it.
- **Licence:** Yahoo data is fine for a learning project. A public product would need a licensed data provider.
- **Costs:** all free. Streamlit apps sleep after inactivity and wake in ~30 seconds.
- **Secrets:** never paste passwords in chat, commits or screenshots. If one leaks, reset it in Neon and update the
  GitHub / Streamlit secrets.
- **Docker (optional):** `docker build -t equity-app .` then `docker run -p 8501:8501 -e DATABASE_URL=... equity-app`
  works on any container host (Render, Fly.io, ...).
