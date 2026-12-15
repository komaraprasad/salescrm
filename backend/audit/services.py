from .middleware import get_current_user
from .models import AuditLog


def record_event(actor, action, model, object_id="", changes=None):
    actor = actor if getattr(actor, "pk", None) else get_current_user()
    AuditLog.objects.create(
        actor=actor if getattr(actor, "pk", None) else None,
        action=action, model=model, object_id=str(object_id), changes=changes or {},
    )
