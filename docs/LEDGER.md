# Build ledger — plan: docs/superpowers/plans/2026-12-02-sales-crm.md
Pre-flight: tasks share interfaces via visible_to(), can_*() helpers, normalize_*; consistent so far.
Ruling: no git repo/commits — user rule "never commit unless asked" — none.
Ruling: every role may bulk upload; SDE/BDE rows owned by uploader (user's last message) — plan said Admin/Sales Head only — easy to flip in accounts/roles.can_import.
Ruling: Email is required on every contact (dedupe key) — rows without email go to rejected report — phone-only leads cannot be imported.
Task 1: complete (tests: pytest tests/accounts → 4 passed)
Task 2: complete (tests: test_normalize → 10 passed)
Task 3: complete (tests: test_models → 8 passed)
Task 4: complete (bulk import; 13 tests)
Task 5: complete (export; 4 tests)
Task 6: complete (contact screens + bulk assign/delete; 11 view tests)
Task 7-10: complete (pipeline, activities, audit, reports; tests pass; full suite 67 passed)
Ruling: settings edits by script missed (quote style) — caught by view tests (TemplateDoesNotExist) and fixed.
Task 11: complete (scale test passed on PostgreSQL and SQLite)
Task 12: complete (README, DELIVERY, seed_demo, zip)
Final review: self-review (no subagent used)
Final: fixed lookup-creation race — test_lookup_created_by_someone_else_midway_does_not_crash RED→GREEN
Final: fixed Admin demotion revert — test_demoting_an_admin_actually_demotes RED→GREEN
Final: minor (deferred): no background queue/progress bar for big uploads; trigram search only on PostgreSQL
