from django.db import migrations

STATEMENTS = [
    "CREATE EXTENSION IF NOT EXISTS pg_trgm",
    "CREATE INDEX IF NOT EXISTS contact_email_trgm ON contacts_contact USING gin (email gin_trgm_ops)",
    "CREATE INDEX IF NOT EXISTS contact_fname_trgm ON contacts_contact USING gin (first_name gin_trgm_ops)",
    "CREATE INDEX IF NOT EXISTS contact_lname_trgm ON contacts_contact USING gin (last_name gin_trgm_ops)",
    "CREATE INDEX IF NOT EXISTS contact_company_trgm ON contacts_contact USING gin (company gin_trgm_ops)",
]


def forwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return  # SQLite dev/test: plain LIKE search is fine at small sizes
    for sql in STATEMENTS:
        schema_editor.execute(sql)


class Migration(migrations.Migration):
    dependencies = [("contacts", "0001_initial")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
