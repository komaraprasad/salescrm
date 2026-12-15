from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from contacts.models import Contact
from pipeline.models import Deal

from .services import record_event

SKIP = {"id"}


def _snapshot(obj):
    return {f.attname: getattr(obj, f.attname) for f in obj._meta.concrete_fields if f.attname not in SKIP}


def _jsonable(v):
    return v if v is None or isinstance(v, (int, float, str, bool)) else str(v)


@receiver(pre_save, sender=Contact)
@receiver(pre_save, sender=Deal)
def remember_old(sender, instance, **kw):
    instance._audit_old = None
    if instance.pk:
        old = sender.objects.filter(pk=instance.pk).first()
        instance._audit_old = _snapshot(old) if old else None


@receiver(post_save, sender=Contact)
@receiver(post_save, sender=Deal)
def log_save(sender, instance, created, **kw):
    name = sender.__name__
    if created:
        record_event(None, "create", name, instance.pk, {})
        return
    old, new = instance._audit_old or {}, _snapshot(instance)
    diff = {k: [_jsonable(old.get(k)), _jsonable(v)] for k, v in new.items() if k in old and old[k] != v}
    if not diff:
        return
    action = "delete" if diff.get("deleted_at") and old.get("deleted_at") is None else "update"
    record_event(None, action, name, instance.pk, diff)
