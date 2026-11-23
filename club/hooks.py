from django.dispatch import Signal, receiver
from .models import Event

user_action_rejected = Signal()

@receiver(user_action_rejected, dispatch_uid='club.audit_rejected_action')
def record_rejected_action(sender, *, user, code, object_ref, message, **kwargs):
    # Called after rollback so the rejection remains in the event journal.
    Event.objects.create(user=user, code=code, object_ref=object_ref, message=message[:300])

