"""HTTP acceptance of the second, additive LR8 schema change."""
import pytest
from django.urls import reverse
from club.models import Climber, Event

@pytest.fixture
def person(db, client, django_user_model):
    client.force_login(django_user_model.objects.create_user('phone-tester'))
    return Climber.objects.create(full_name='Учебный альпинист', address='Учебный адрес')

def test_phone_optional_existing_record(client, person):
    response=client.get(reverse('climbers'))
    assert person.phone is None and response.status_code==200
    assert 'Телефон' in response.content.decode()

def test_phone_saved_without_replacing_person(client, person):
    response=client.post(reverse('climber_edit',args=[person.pk]),
        {'full_name':person.full_name,'address':person.address,'phone':'+7 (000) 000-00-00'})
    person.refresh_from_db()
    assert response.status_code==302 and person.phone=='+7 (000) 000-00-00'
    assert Climber.objects.count()==1 and person.full_name=='Учебный альпинист'
    assert person.address=='Учебный адрес'

def test_phone_cleared_to_null(client, person):
    person.phone='+7 (000) 000-00-00';person.save()
    response=client.post(reverse('climber_edit',args=[person.pk]),
        {'full_name':person.full_name,'address':person.address,'phone':''})
    person.refresh_from_db()
    assert response.status_code==302 and person.phone is None

def test_invalid_phone_preserves_record_and_logs_rejection(client, person):
    response=client.post(reverse('climber_edit',args=[person.pk]),
        {'full_name':'Нежелательная правка','address':person.address,'phone':'not-a-phone'})
    person.refresh_from_db()
    assert response.status_code==200 and response.context['form'].errors
    assert person.phone is None and person.full_name=='Учебный альпинист'
    assert Event.objects.get().code=='INVALID_INPUT'
