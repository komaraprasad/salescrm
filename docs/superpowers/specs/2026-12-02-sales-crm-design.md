# Sales CRM: Design

Date: 2026-12-02. Status: approved by the user in chat ("going with your decision").

## Intent
An internal sales CRM for a sales team. The manager gave the Odoo CRM app-tour video as the feature reference, said it must hold up to 2 lakh (200,000) records, and mentioned roles. He also mentioned "RAG" while talking about the data; the intent is unconfirmed (see Open items).

## Goals
- Hold 200,000 contacts with fast search, filter and import.
- Role-based access: Admin, Sales Head, SDE, BDE.
- Data accuracy first: no duplicates, validated fields, audit trail.
- Zero software cost (free and open-source components only).

## Non-goals (v1)
Email sync, quotations, VoIP, marketing automation, AI features, deployment/hosting.

## Anti-goals
Silent data corruption on import, a BDE seeing other users' data, losing records on delete.

## Approaches considered
- A. Adopt Odoo Community plus a custom module: matches the video and is Python, but is a large ERP with a steep learning curve.
- B. Adapt EspoCRM: fastest, no-code customisation, but PHP and not our own tool.
- C. Build our own: chosen. The user said "own tool building". Stack: Django + PostgreSQL. FastAPI + React was rejected as more code and more bug surface for the same result.

## Decisions (the author's calls; the user delegated them)
- Contacts: one flat table with all 20 fields from the manager's list, so imports match the sheet column-for-column. Fields: Account Name, Company, First Name, Last Name, Email, Alt Email, Phone, Mobile, Alternate Mobile, LinkedIn URL, Designation, Company Website, Location, Company LinkedIn URL, Currency, Comment, Sales Exec, Sales Manager, IST, Campaign.
- Account Name and Company stay as separate fields.
- IST: an auto-filled date and time in India time.
- Sales Exec = owner (a user). Sales Manager is filled from the owner's manager.
- Roles: Admin (CEO/CBO) full control. Sales Head sees all data, reassigns, imports, exports, views reports. SDE and BDE see and edit only their own contacts and deals; no export or delete. Deletes are soft and Admin-only. SDE and BDE are treated the same in v1.
- Features: Kanban deal pipeline, activity log (notes, calls, tasks), assignment, reports (win/loss, leads per campaign, unattended leads, leads per exec), CSV/Excel import and export with a rejected/duplicate rows report, audit log.
- Accuracy: reject duplicates by email; validate emails; normalise phone numbers and LinkedIn URLs; dropdowns for Campaign, Currency, Location.
- Notes and activity text are stored so that vector search can be added later without a rebuild.
- RAG is not used for storage. Structured data lives in PostgreSQL.

## Constraints
Python, Windows 11 development, free tools, no live external requests, hosting undecided (run locally first).

## Testing
Generate 200,000 fake contacts. Measure import, search and filter times. Test each role's visibility and permissions, duplicate rejection and validation. Report what passed and what could not be verified.

## Open items (not blocking v1)
- Does "RAG" mean asking plain-English questions about the data, and is it for v1 or later? If wanted: exact database queries for structured questions, vector search for notes.
- Exact role permissions may be refined by the manager.
- Hosting and budget.
- Odoo video was read through its description only, not the video itself.

## Left to the builder
Project layout, UI styling, exact Kanban stage names, report layouts.
