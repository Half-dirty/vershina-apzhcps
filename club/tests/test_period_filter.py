"""HTTP-level acceptance checks for F7 added in LR5."""
from datetime import datetime, timedelta
import pytest
from django.urls import reverse
from django.utils import timezone
from club.models import AscentGroup, Event, Mountain

@pytest.fixture
def history(db, client, django_user_model):
    user=django_user_model.objects.create_user('period-tester')
    client.force_login(user)
    mountain=Mountain.objects.create(name='Гора периода',height=1200,country='Россия',region='Район')
    other=Mountain.objects.create(name='Другая гора',height=1500,country='Россия',region='Район')
    boundary=timezone.make_aware(datetime(2026,7,3))
    closed=AscentGroup.objects.create(name='Граничное завершение',mountain=mountain,
        started_at=boundary-timedelta(days=2),ended_at=boundary)
    opened=AscentGroup.objects.create(name='Открытая группа',mountain=mountain,started_at=boundary-timedelta(days=1))
    future=AscentGroup.objects.create(name='За границей периода',mountain=mountain,started_at=boundary+timedelta(days=1))
    elsewhere=AscentGroup.objects.create(name='Другая вершина',mountain=other,started_at=boundary)
    return mountain,closed,opened,future,elsewhere

def test_f7_inclusive_day_and_open_ascent(client,history):
    _,closed,opened,future,elsewhere=history
    response=client.get(reverse('groups'),{'first':'2026-07-03','last':'2026-07-03'})
    assert response.status_code==200
    assert list(response.context['items'])==[closed,opened,elsewhere]
    assert future not in response.context['items']

def test_f7_period_intersects_selected_mountain(client,history):
    mountain,closed,opened,_,_=history
    response=client.get(reverse('groups'),{'mountain':mountain.pk,'first':'2026-07-03','last':'2026-07-03'})
    assert list(response.context['items'])==[closed,opened]
    assert response.context['selected_mountain']==str(mountain.pk)
    assert b'name="mountain"' in response.content

@pytest.mark.parametrize('values',[
    {'first':'2026-07-04','last':'2026-07-03'},
    {'first':'2026-07-03'},
    {'first':'2026-07-03','last':'not-a-date'},
    {'first':'9999-12-31','last':'9999-12-31'},
])
def test_f7_invalid_period_does_not_show_unfiltered_history(client,history,values):
    response=client.get(reverse('groups'),values)
    assert response.status_code==200 and response.context['period_form'].errors
    assert not response.context['items'].exists()
    assert Event.objects.get().code=='INVALID_INPUT'

def test_f7_blank_period_restores_full_history(client,history):
    response=client.get(reverse('groups'),{'first':'','last':''})
    assert not response.context['period_form'].is_bound
    assert response.context['items'].count()==4

def test_f7_empty_result_has_clear_message(client,history):
    response=client.get(reverse('groups'),{'first':'2020-01-01','last':'2020-01-01'})
    assert not response.context['items'].exists()
    assert 'За выбранный период восхождений не найдено.' in response.content.decode()

@pytest.mark.parametrize('mountain',['²','999999999999999999999999999999','-1','mountain'])
def test_invalid_mountain_filter_returns_form_error(client,history,mountain):
    response=client.get(reverse('groups'),{'mountain':mountain})
    assert response.status_code==200 and response.context['mountain_error']
    assert not response.context['items'].exists()
    assert Event.objects.get().code=='INVALID_INPUT'

def test_f4_last_calendar_date_is_rejected_without_server_error(client,history):
    response=client.get(reverse('reports'),{'first':'9999-12-31','last':'9999-12-31'})
    assert response.status_code==200 and response.context['form'].errors
    assert response.context['people'] is None
    assert Event.objects.get().code=='INVALID_INPUT'
