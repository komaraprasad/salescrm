# SalesCRM: delivery notes

## Summary (for the manager)
A web CRM built in-house (Django + PostgreSQL), modelled on the Odoo CRM tour: contacts list, Kanban deal pipeline,
activity log (notes, calls, tasks), reports, roles. The headline feature is **bulk upload of up to 250,000 contacts per CSV or
Excel file**, with row-level validation, duplicate protection and a downloadable list of rejected rows.

## Demo flow (10 minutes)
Run the commands from the `backend` folder.
1. `python manage.py seed_demo --password <pw>`; log in as `saleshead`.
2. **Contacts**: search, filter by campaign/location/exec, open a contact, add a note/call/task and a deal.
3. **Pipeline**: drag a deal between stages (Won/Lost stamp a close date).
4. **Bulk upload**: download the template, then upload `python scripts/make_fake_contacts.py --count 200000 --out fake_200k.csv`
   (about 1–1.5 minutes). Read the counts, download the rejected/duplicate CSV, upload the same file again to see 0 added.
5. **Reports**: win/loss, leads per campaign and per exec, unattended leads.
6. Log in as `bde1`: only their own contacts and deals; no Export button; `/contacts/<someone else's id>/` returns "Not Found".
7. Log in as `ceo`: **Users & settings** to add users and set roles.

## Cost breakdown
| Item | Cost |
|---|---|
| Django, PostgreSQL, openpyxl, phonenumbers, email-validator, pytest | ₹0 (open source) |
| Hosting | Not decided. Not priced (no quote obtained). Measured needs: ~430 MB RAM peak while importing a 200k-row Excel file; so a small server (2 GB+ RAM, my judgment) should be enough. |
| Per-user licences | none |
| AI / LLM | none (the "Ask your data" feature was built and then removed at the user's request on 2026-12-03) |

## What was tested (measured here, on Linux, Python 3.13, PostgreSQL 16 unless noted)
| Check | Result |
|---|---|
| Automated tests | 70 passed (on SQLite and on PostgreSQL); 1 scale test passed on both |
| Import 200,000-row CSV | 76 s on PostgreSQL (52 s on SQLite). 194,002 added, 1,999 duplicates, 3,999 rejected (sums to 200,000) |
| Same file uploaded again | 0 added, 196,001 duplicates skipped, nothing broken |
| Import 200,000-row Excel (.xlsx) | 80 s, ~430 MB peak memory (all rows were duplicates of earlier data, so write time not included) |
| Real browser upload of 200k file (headless Chrome) | worked; results page and rejected/duplicate CSV download (200,000 rows) worked |
| Export 196k contacts | 13 s, 51 MB file |
| Search / pages with 196k contacts (PostgreSQL) | exact email 1 ms; contact list page ~0.4 s; text search ~0.9 s |
| Role isolation | tested at unit, page and 196k-row scale: a BDE sees only own rows and gets 404 for others' |
| Kanban drag-and-drop | verified in headless Chrome |
| Bugs found and fixed while testing | settings edits that hadn't applied; two simultaneous uploads crashing on the same new campaign/location; demoting an Admin silently reverting |
| **Verified on Windows 11 by 2026-12-02** (SQLite, throwaway databases) | |
| Automated tests | 77 passed, 1 deselected (perf); `manage.py check`: no issues; `makemigrations --check`: no changes detected |
| Scale test (`pytest -m perf`) | passed. Import 200,000 rows 34.0 s: 194,002 added, 1,999 duplicates, 3,999 rejected; re-import 0 added, 196,001 duplicates; exact email 0 ms, first 50 rows 1 ms, list page 13 ms, text search page 208 ms; bde1 sees 64,669 of 194,002 |
| Upload 200,000-row CSV via the upload page (Sales Head, test client) | HTTP 200, 200,000 read, 194,002 added, 1,999 duplicates, 3,999 rejected, 35.9 s |
| Same CSV uploaded again | 0 added, 196,001 duplicates, 3,999 rejected, 23.5 s |
| Upload same data as .xlsx (21 MB) into a fresh database | HTTP 200, 200,000 read, 194,002 added, 1,999 duplicates, 3,999 rejected, 66.9 s; again: 0 added, 52.3 s |
| Roles with 194,002 contacts | BDE list shows 64,669 = own contacts only; BDE opening another user's contact: 404; BDE export: 403; Sales Head export: 200 (194,002 rows, 52.8 MB, 9.6 s) |
| Export → import into a fresh empty database | 194,002 read, 194,002 added, 0 duplicates, 0 rejected; emails and all phone fields identical (0 mismatches) |
| `runserver` pages | /login/, /, /pipeline/, /reports/, /contacts/import/ all HTTP 200 for a logged-in Sales Head; no errors in the server console |
| **"Update existing contacts" mode, verified on Windows 11 by 2026-12-03** (SQLite, throwaway database, importer called directly as Sales Head) | |
| Automated tests | 88 passed, 1 deselected (perf) |
| Import 200,000-row file (default mode) | 64.8 s: 194,002 added, 1,999 duplicates, 3,999 rejected |
| Same file again with update mode | 42.3 s: 0 added, 0 updated, 194,002 unchanged, 1,999 duplicates (repeated inside the file), 3,999 rejected |
| Same file with one column (Designation) changed on every row, update mode | 59.1 s: 194,002 updated, 0 unchanged, 1,999 duplicates, 3,999 rejected; all 194,002 contacts show the new value |
| **"Ask your data"** | built, measured (27/30 on qwen2.5:7b) and then removed at the user's request on 2026-12-03; a copy of its code is in `removed_ask_backup/` next to the project |
| **Current automated tests** | 152 passed, 1 deselected (perf), on Windows 11 with SQLite, 2026-12-17 |

## What was NOT tested
- **Not deployed**: no production run (HTTPS, web server, backups). `DJANGO_DEBUG=0` needs a real `DJANGO_SECRET_KEY`.
  Set DEBUG=False for production. (DEBUG is now off unless `DJANGO_DEBUG=1` is set.)
- **Not load-tested** with many people using it at once.
- **Not tested on browsers other than Chrome**, or on mobile layouts.
- The Odoo video itself: only its written description was available, so some UI details may differ.
- Independent code review by a separate reviewer: not done (self-review only).

## My decisions (change any of them)
- Email is required for every contact (it is the duplicate key). Phone-only leads cannot be imported.
- Every role may bulk upload; SDE/BDE rows always belong to the uploader. (`backend/accounts/roles.py::can_import`)
- Duplicates are skipped by default. An optional "Update existing contacts" tick updates matched contacts instead (filled-in cells only; SDE/BDE only their own contacts). Missing campaign/location rows are rejected unless the uploader is Admin/Sales Head and ticks "create".
- SDE and BDE have identical permissions. Delete is soft and Admin-only.
- Phones without a country code are treated as +91 (`DEFAULT_PHONE_REGION`).
- "Unattended" = no activity logged and older than 3 days (`UNATTENDED_DAYS`).
- Upload runs inside the request (no background queue). A 200k file takes ~1–1.5 minutes with the page open; a reverse proxy in front must allow long requests (e.g. 5 minutes).

## Open questions for the manager
1. "RAG": did he mean asking plain-English questions about the data? An "Ask your data" page was built and then removed on request; it can be restored from `removed_ask_backup/` if wanted.
2. Exact role permissions (can SDE/BDE see teammates' contacts? who may export?).
3. Should re-uploading update existing contacts instead of skipping them? Built as an opt-in tick on the upload page (default still skips); confirm this fits.
4. Hosting and budget.
