# Deploy SalesCRM for free on Render + Neon (no card needed)

You end up with SalesCRM at `https://salescrm-xxxx.onrender.com`, with HTTPS, DEBUG off and a PostgreSQL database
that does not expire. About 30–40 minutes the first time. No credit card is needed for the free plans of
GitHub, Neon and Render (check their sign-up pages; free plans change).

**How it fits together:** your code is on **GitHub** → **Render** builds and runs it (Django + gunicorn) →
the data is in **Neon** (PostgreSQL). Every time you push new code to GitHub, Render redeploys automatically.

**Free-plan limits:**
- The app **sleeps after ~15 minutes without visitors**; the next visit takes 30–60 seconds to wake it, then it is normal.
- **512 MB memory:** 2-lakh-row **CSV** uploads are fine; very large **Excel** files can run out of memory, so upload big
  files as CSV (or split the Excel file).
- Neon free storage is 0.5 GB, enough for well over 2 lakh contacts.

---

## 1. Put the code on GitHub (10 min)
1. Create a free account at https://github.com and a **new private repository** named `salescrm` (leave it empty:
   no README, no .gitignore).
2. Install Git for Windows (https://git-scm.com/download/win) if `git --version` doesn't work in the terminal.
3. In the VS Code terminal, inside the project folder (`crm`), run (replace `<you>`):
   ```powershell
   git init
   git add .
   git commit -m "SalesCRM"
   git branch -M main
   git remote add origin https://github.com/<you>/salescrm.git
   git push -u origin main
   ```
   The project's `.gitignore` keeps your local database, `.venv`, upload reports and `.env` out of GitHub.
   Check on github.com that **`db.sqlite3` is not in the repository** before going on.

## 2. Create the free database on Neon (5 min)
1. Sign up at https://neon.tech (you can use "Continue with GitHub").
2. **Create project:** name `salescrm`, PostgreSQL version: the default, **region: Asia Pacific (Singapore)**.
3. On the project dashboard click **Connect**, keep the database `neondb`, and copy the **connection string**. It looks like
   `postgresql://neondb_owner:...@ep-xxxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`.
   Keep it private: it contains the database password.

## 3. Create the app on Render (10 min + build time)
1. Sign up at https://render.com with **"GitHub"** and allow it to see the `salescrm` repository.
2. **New → Blueprint**, pick the `salescrm` repository. Render reads `render.yaml` from the project.
3. Render asks for the values marked "sync: false". Fill in:
   | Key | Value |
   |---|---|
   | `DATABASE_URL` | the Neon connection string from step 2 |
   | `DJANGO_SUPERUSER_USERNAME` | the first Admin's username, e.g. `Harsh` |
   | `DJANGO_SUPERUSER_PASSWORD` | a strong password (at least 8 characters, not only numbers) |
   | `DJANGO_SUPERUSER_EMAIL` | that person's email (or leave empty) |
4. Click **Apply**. The first build takes a few minutes; the log ends with
   `First Admin 'Harsh' created.` and `Your service is live`.
5. Open the address shown at the top (`https://salescrm-xxxx.onrender.com`) and log in.
6. Optional, for safety: in Render → your service → **Environment**, delete `DJANGO_SUPERUSER_PASSWORD` now that the
   Admin exists (it is only used once).

Then add your team in **Users & settings** (Role + Manager), as on your PC.

---

## Updating the app later
Make the change on your PC, then:
```powershell
git add .
git commit -m "What changed"
git push
```
Render rebuilds and redeploys by itself (migrations run automatically). Watch it under **Events** in Render.

## Copying your existing users from your PC (optional)
Instead of re-creating Harsh, Anish and Prasad, you can copy them (passwords are copied as secure hashes):
```powershell
cd backend
$env:DJANGO_DEBUG = "1"
python manage.py dumpdata accounts.User --indent 2 -o users.json      # from your local database
$env:DATABASE_URL = "<the Neon connection string>"
python manage.py migrate                                               # creates the tables in Neon
python manage.py loaddata users.json                                   # copies the users into Neon
Remove-Item Env:DATABASE_URL; Remove-Item users.json
```
Do this **before** step 3 (or leave the `DJANGO_SUPERUSER_*` fields empty), so the Admin isn't created twice.

## Backups
- Neon keeps a short history of the database on the free plan, so recent mistakes can be undone from the Neon console
  (**Branches → Restore**). Check how many days your plan keeps.
- For your own copy, run on your PC:
  ```powershell
  cd backend
  $env:DJANGO_DEBUG = "1"
  $env:DATABASE_URL = "<the Neon connection string>"
  python manage.py dumpdata --exclude contenttypes --exclude auth.permission --exclude sessions -o backup.json
  Remove-Item Env:DATABASE_URL
  ```
  Keep `backup.json` somewhere safe; it contains all CRM data.

## If something goes wrong
- **Build failed:** open the build log in Render. A database error usually means `DATABASE_URL` was pasted wrongly
  (it must end with `?sslmode=require`).
- **"Bad Request (400)" with your own domain:** add it in Render → Environment as `DJANGO_ALLOWED_HOSTS=yourdomain`
  and `DJANGO_CSRF_TRUSTED_ORIGINS=https://yourdomain`. The `onrender.com` address works without this.
- **Page is slow the first time:** it was asleep; wait up to a minute.
- **Upload of a huge Excel file fails:** save it as CSV and upload that.
