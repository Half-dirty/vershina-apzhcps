from functools import wraps
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from .hooks import user_action_rejected
from .models import AscentGroup, Climber, Membership, Mountain

class ActionRejected(Exception):
    def __init__(self, code, message, object_ref=''):
        self.code, self.message, self.object_ref = code, message, object_ref
        super().__init__(message)

def checked_action(function):
    @wraps(function)
    def run(*args, user, **kwargs):
        try:
            with transaction.atomic():
                return function(*args, **kwargs)
        except (ActionRejected, ValidationError, IntegrityError) as error:
            if isinstance(error, ActionRejected):
                rejection = error
            elif isinstance(error, ValidationError):
                rejection = ActionRejected('INVALID_INPUT', '; '.join(error.messages))
            else:
                rejection = ActionRejected('DATA_CONFLICT', 'Данные уже изменены или запись существует. Обновите страницу.')
            user_action_rejected.send(
                sender=function, user=user, code=rejection.code,
                object_ref=rejection.object_ref, message=rejection.message,
            )
            raise rejection from error
    return run

@checked_action
def save_mountain(*, data, pk=None):
    mountain = Mountain.objects.select_for_update().get(pk=pk) if pk else Mountain()
    if pk and mountain.ascents.exists():
        raise ActionRejected('MOUNTAIN_IN_USE', 'Вершину нельзя изменять: есть связанные восхождения.', f'mountain:{pk}')
    for field in ('name', 'height', 'country', 'region'):
        setattr(mountain, field, data[field])
    mountain.full_clean()
    mountain.save()
    return mountain

@checked_action
def save_climber(*, data, pk=None):
    climber = Climber.objects.select_for_update().get(pk=pk) if pk else Climber()
    climber.full_name, climber.address = data['full_name'], data['address']
    climber.phone = data.get('phone') or None
    climber.full_clean()
    climber.save()
    return climber

@checked_action
def create_group(*, data):
    mountain = Mountain.objects.select_for_update().get(pk=data['mountain'].pk)
    group = AscentGroup(name=data['name'], mountain=mountain, started_at=data['started_at'])
    group.full_clean()
    group.save()
    return group

@checked_action
def save_group_note(*, group_pk, note):
    group = AscentGroup.objects.select_for_update().get(pk=group_pk)
    group.note = note or None
    group.full_clean()
    group.save(update_fields=['note'])
    return group

@checked_action
def add_member(*, group_pk, climber):
    group = AscentGroup.objects.select_for_update().get(pk=group_pk)
    if group.ended_at:
        raise ActionRejected('GROUP_CLOSED', 'Состав завершённого восхождения зафиксирован.', f'group:{group.pk}')
    if Membership.objects.filter(group=group, climber=climber).exists():
        raise ActionRejected('DUPLICATE_MEMBER', 'Этот альпинист уже включён в группу.', f'group:{group.pk}')
    return Membership.objects.create(group=group, climber=climber)

@checked_action
def finish_group(*, group_pk, ended_at):
    group = AscentGroup.objects.select_for_update().get(pk=group_pk)
    if group.ended_at:
        raise ActionRejected('GROUP_CLOSED', 'Восхождение уже завершено.', f'group:{group.pk}')
    if ended_at < group.started_at:
        raise ActionRejected('INVALID_DATES', 'Завершение не может быть раньше начала.', f'group:{group.pk}')
    if not group.memberships.exists():
        raise ActionRejected('EMPTY_GROUP', 'Перед завершением добавьте участников.', f'group:{group.pk}')
    group.ended_at = ended_at
    group.full_clean()
    group.save(update_fields=['ended_at'])
    return group
