"""LR8 first schema change: optional organizational note, roster unchanged."""
from datetime import datetime,timedelta
import pytest
from django.urls import reverse
from django.utils import timezone
from club.models import AscentGroup,Climber,Event,Membership,Mountain

@pytest.fixture
def group(db,client,django_user_model):
    client.force_login(django_user_model.objects.create_user('schema-tester'))
    mountain=Mountain.objects.create(name='Гора заметки',height=1000,country='Россия',region='Район')
    return AscentGroup.objects.create(name='Группа заметки',mountain=mountain,
        started_at=timezone.make_aware(datetime(2026,7,1,9)))

def test_note_saves_for_open_group(client,group):
    response=client.post(reverse('group',args=[group.pk]),{'action':'note','note':'Сбор у клуба в 08:00.'})
    group.refresh_from_db()
    assert response.status_code==302 and group.note=='Сбор у клуба в 08:00.'
    assert group.ended_at is None and group.members.count()==0

def test_note_is_optional_and_editable_for_closed_group(client,group):
    assert group.note is None
    person=Climber.objects.create(full_name='Учебный участник',address='Учебный адрес')
    Membership.objects.create(group=group,climber=person)
    group.ended_at=group.started_at+timedelta(days=1);group.save()
    response=client.post(reverse('group',args=[group.pk]),{'action':'note','note':'Отчёт о выходе принят.'})
    group.refresh_from_db()
    assert response.status_code==302 and group.note=='Отчёт о выходе принят.'
    assert list(group.members.all())==[person] and group.ended_at is not None

def test_note_can_be_cleared(client,group):
    group.note='Ранняя заметка';group.save()
    response=client.post(reverse('group',args=[group.pk]),{'action':'note','note':''})
    group.refresh_from_db()
    assert response.status_code==302 and group.note is None

def test_invalid_note_keeps_existing_data_and_records_rejection(client,group):
    group.note='Сохранённая заметка';group.save()
    response=client.post(reverse('group',args=[group.pk]),{'action':'note','note':'я'*1001})
    group.refresh_from_db()
    assert response.status_code==200 and response.context['note_form'].errors
    assert group.note=='Сохранённая заметка' and Event.objects.get().code=='INVALID_INPUT'
