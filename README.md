# SalesCRM

An internal sales CRM: contacts with **bulk upload (CSV / Excel, up to 250,000 rows per file)**, a Kanban deal pipeline,
activity log, role-based access (Admin, Sales Head, SDE, BDE), export, reports and an audit log.
Django + PostgreSQL (SQLite for quick local trials). All components are free and open source.

## Project layout
```
frontend/    templates/ (HTML pages) and static/ (CSS, pipeline JavaScript)
backend/     manage.py, settings (crm/), the apps (accounts, contacts, pipeline, activities, audit, reports),
             tests/ and scripts/; the local database db.sqlite3 and upload reports (var/) are also here
deploy/      server setup files and deployment guides
docs/        delivery notes and design documents
render.yaml, build.sh    used by Render; they must stay in the top folder
```
Run all `python manage.py ...` and `pytest` commands from the `backend` folder.

## Run it on Windows 11 (VS Code terminal)

```powershell
cd path\to\crm
py -m venv .venv
.venv\Scripts\activate
cd backend
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser          # this user becomes the Admin (CEO/CBO)
$env:DJANGO_DEBUG = "1"                   # local development only; DEBUG is off by default
python manage.py runserver
```
Set DEBUG=False for production.
Open http://127.0.0.1:8000 and log in. Add the other users in **Users & settings** (top bar, Admin only): set *Role* and *Manager*
(SDE/BDE → their Sales Head).

Optional demo data (50 contacts, deals, one user per role; passwords are printed once):
`python manage.py seed_demo` (or `--password <something>` for a local demo).

## Use PostgreSQL (recommended for 200k contacts)
```powershell
$env:DATABASE_URL = "postgres://USER:PASSWORD@localhost:5432/crm"
python manage.py migrate
```
The migrations enable the `pg_trgm` extension for fast text search (the database user needs permission to create extensions, or run `CREATE EXTENSION pg_trgm;` once as a superuser).

## Tests
From the `backend` folder:
```powershell
pytest                       # 152 fast tests; the perf test is skipped (uses SQLite unless DATABASE_URL is set)
pytest -m perf -s            # 200,000-contact scale test (use PostgreSQL)
python scripts\make_fake_contacts.py --count 200000 --out fake_200k.csv   # sample big file to try the upload
```

## Bulk upload rules
- Download the template from **Bulk upload** → *Download CSV template*. Headers are matched by name (order doesn't matter, "Company Linekdin URL" and "Company Linkedin URL" both work).
- **Email is required** and is the duplicate key (case/space-insensitive). By default duplicates are skipped, never overwritten.
- Tick **Update existing contacts instead of skipping them** to update contacts already in the CRM (matched by email):
  - Only cells that are filled in overwrite; blank cells never erase existing data. Email, Sales Manager and IST are never taken from the file (Sales Manager follows the Sales Exec).
  - Each cell is checked exactly as for new rows; a row with any bad cell is rejected and the contact is left untouched.
  - Admin / Sales Head may update any contact. SDE/BDE may update only their own contacts and cannot change Sales Exec; other people's rows are listed as "Belongs to another user".
  - The result shows how many were *updated* and how many matched but had nothing to change (*unchanged*). Deleted contacts are never matched (a new contact is created). If an email appears twice in the file, the first row wins.
- Phones without a country code are treated as India (+91); emails, phones and LinkedIn URLs are validated and cleaned.
- Bad rows never stop good ones. You get counts on screen and a downloadable CSV of rejected + duplicate rows with the reason.
- Sales Exec: Admin / Sales Head can name any user (username, email or full name; blank = unassigned). SDE/BDE uploads are always assigned to the uploader.
  *Sales Manager* is filled automatically from the exec's manager; *IST* is filled with the upload time.
- Text that is too long for a field (e.g. a First Name over 120 characters) rejects only that row, with the reason.
- Campaign / Location / Currency must already exist unless Admin/Sales Head tick "Create campaigns and locations that don't exist yet".

## Roles
| | Admin | Sales Head | SDE / BDE |
|---|---|---|---|
| See contacts & deals | all | all | own only |
| Bulk upload | yes | yes | yes (assigned to self) |
| Export CSV | yes | yes | no |
| Change own password | yes | yes | yes |
| Bulk assign / reassign | yes | yes | no |
| Delete (soft, recoverable in /admin) | yes | no | no |
| Manage users, campaigns | yes | no | no |

Change a rule in one place: `backend/accounts/roles.py`.

After 10 wrong passwords a username is locked for 15 minutes (`backend/accounts/lockout.py`).

## Going live (checklist)
**Free hosting without a card (Render + Neon):** follow [deploy/README-render.md](deploy/README-render.md).
**Free hosting on Oracle Cloud:** follow [deploy/README-oracle.md](deploy/README-oracle.md) (PostgreSQL, nginx, gunicorn, HTTPS and nightly backups, set up by one script).

Set `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`; run behind HTTPS with a real web server (gunicorn/waitress + nginx or similar) and run `collectstatic`/serve `static/`. Not done or tested here.
