from django.db import migrations

STAGES = [("New", 1, False, False), ("Qualified", 2, False, False), ("Proposal", 3, False, False),
          ("Negotiation", 4, False, False), ("Won", 5, True, False), ("Lost", 6, False, True)]


def seed(apps, schema_editor):
    Stage = apps.get_model("pipeline", "Stage")
    for name, order, won, lost in STAGES:
        Stage.objects.get_or_create(name=name, defaults=dict(order=order, is_won=won, is_lost=lost))


class Migration(migrations.Migration):
    dependencies = [("pipeline", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
