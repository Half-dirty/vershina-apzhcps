from datetime import date, datetime, timedelta
from unittest.mock import patch
import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from club import queries, services
from club.forms import PeriodForm
from club.models import AscentGroup, Climber, Event, Membership, Mountain

@pytest.fixture
def data(db, django_user_model):
    user = django_user_model.objects.create_user('tester', password='Temporary-test-Password-18')
    mountain = Mountain.objects.create(name='Учебная вершина',height=1200,country='Россия',region='Учебный район')
    climber = Climber.objects.create(full_name='Тестовый участник',address='Вымышленный адрес')
    start = timezone.make_aware(datetime(2026,7,1,9))
    group = AscentGroup.objects.create(name='Тестовая группа',mountain=mountain,started_at=start)
    return user,mountain,climber,group

def test_date_bounds_include_whole_last_day():
    start,stop=queries.date_bounds(date(2026,7,1),date(2026,7,1))
    assert (stop-start).total_seconds()==86400

def test_reversed_period_is_rejected():
    with pytest.raises(ValueError):queries.date_bounds(date(2026,7,2),date(2026,7,1))

def test_period_form_rejects_reversed_dates():
    assert not PeriodForm({'first':'2026-07-02','last':'2026-07-01'}).is_valid()

def test_create_mountain(data):
    user,*_=data
    result=services.save_mountain(user=user,data={'name':'Новая','height':500,'country':'Россия','region':'Район'})
    assert result.pk and result.height==500

def test_invalid_height_fires_hook_and_persists_no_mountain(data):
    user,*_=data
    with pytest.raises(services.ActionRejected):
        services.save_mountain(user=user,data={'name':'Неверная','height':0,'country':'Россия','region':'Район'})
    assert not Mountain.objects.filter(name='Неверная').exists()
    assert Event.objects.get().code=='INVALID_INPUT'

def test_unused_mountain_can_be_updated(data):
    user,*_=data
    mountain=Mountain.objects.create(name='Свободная',height=200,country='Россия',region='Район')
    services.save_mountain(user=user,pk=mountain.pk,data={'name':'Обновлённая','height':300,'country':'Россия','region':'Район'})
    mountain.refresh_from_db()
    assert mountain.name=='Обновлённая'

def test_used_mountain_cannot_be_updated_and_hook_is_called(data):
    user,mountain,_,_=data
    with patch('club.services.user_action_rejected.send',wraps=services.user_action_rejected.send) as hook:
        with pytest.raises(services.ActionRejected,match='нельзя'):
            services.save_mountain(user=user,pk=mountain.pk,data={'name':'Нельзя','height':5,'country':'X','region':'X'})
        hook.assert_called_once()
    mountain.refresh_from_db()
    assert mountain.name=='Учебная вершина'
    assert Event.objects.get().code=='MOUNTAIN_IN_USE'

def test_add_member(data):
    user,_,climber,group=data
    services.add_member(user=user,group_pk=group.pk,climber=climber)
    assert list(group.members.all())==[climber]

def test_duplicate_member_rejected(data):
    user,_,climber,group=data
    services.add_member(user=user,group_pk=group.pk,climber=climber)
    with pytest.raises(services.ActionRejected):services.add_member(user=user,group_pk=group.pk,climber=climber)
    assert group.members.count()==1
    assert Event.objects.get().code=='DUPLICATE_MEMBER'

def test_membership_unique_constraint(data):
    _,_,climber,group=data
    Membership.objects.create(group=group,climber=climber)
    with pytest.raises(IntegrityError),transaction.atomic():Membership.objects.create(group=group,climber=climber)

def test_empty_group_cannot_finish(data):
    user,_,_,group=data
    with pytest.raises(services.ActionRejected):services.finish_group(user=user,group_pk=group.pk,ended_at=group.started_at+timedelta(days=1))
    group.refresh_from_db()
    assert group.ended_at is None

def test_invalid_finish_date_rolls_back(data):
    user,_,climber,group=data
    services.add_member(user=user,group_pk=group.pk,climber=climber)
    with pytest.raises(services.ActionRejected):services.finish_group(user=user,group_pk=group.pk,ended_at=group.started_at-timedelta(seconds=1))
    group.refresh_from_db()
    assert group.ended_at is None
    assert Event.objects.get().code=='INVALID_DATES'

def test_finish_freezes_membership(data):
    user,_,climber,group=data
    services.add_member(user=user,group_pk=group.pk,climber=climber)
    services.finish_group(user=user,group_pk=group.pk,ended_at=group.started_at+timedelta(hours=4))
    other=Climber.objects.create(full_name='Второй',address='Вымышленный адрес')
    with pytest.raises(services.ActionRejected):services.add_member(user=user,group_pk=group.pk,climber=other)
    assert group.members.count()==1

def test_f4_people_unique_across_overlapping_ascents(data):
    _,mountain,climber,group=data
    Membership.objects.create(group=group,climber=climber)
    second=AscentGroup.objects.create(name='Повтор',mountain=mountain,started_at=group.started_at+timedelta(days=1))
    Membership.objects.create(group=second,climber=climber)
    assert list(queries.climbers_in_period(date(2026,7,1),date(2026,7,3)))==[climber]

def test_overlap_includes_end_boundary_and_excludes_next_day(data):
    _,mountain,_,group=data
    group.ended_at=timezone.make_aware(datetime(2026,7,3,0));group.save()
    future=AscentGroup.objects.create(name='Следующий день',mountain=mountain,started_at=timezone.make_aware(datetime(2026,7,4)))
    found=queries.overlapping_groups(date(2026,7,3),date(2026,7,3))
    assert group in found and future not in found

def test_f6_repeated_ascents_and_zero_pairs(data):
    _,mountain,climber,group=data
    group.ended_at=group.started_at+timedelta(hours=1);group.save()
    second=AscentGroup.objects.create(name='Повтор',mountain=mountain,started_at=group.started_at,ended_at=group.ended_at)
    for item in [group,second]:Membership.objects.create(group=item,climber=climber)
    unused=Mountain.objects.create(name='Без восхождений',height=100,country='X',region='X')
    result={(p.pk,m.pk):c for p,m,c in queries.climber_mountain_counts()}
    assert result[climber.pk,mountain.pk]==2 and result[climber.pk,unused.pk]==0

def test_f9_unique_people_and_empty_mountain(data):
    _,mountain,climber,group=data
    group.ended_at=group.started_at+timedelta(hours=1);group.save()
    second=AscentGroup.objects.create(name='Повтор',mountain=mountain,started_at=group.started_at,ended_at=group.ended_at)
    for item in [group,second]:Membership.objects.create(group=item,climber=climber)
    unused=Mountain.objects.create(name='Без восхождений',height=100,country='X',region='X')
    result={m.pk:m.people for m in queries.mountain_totals()}
    assert result[mountain.pk]==1 and result[unused.pk]==0

def test_active_ascent_not_in_completed_statistics(data):
    _,mountain,climber,group=data
    Membership.objects.create(group=group,climber=climber)
    assert queries.mountain_totals().get(pk=mountain.pk).people==0

@pytest.mark.parametrize('route',['home','mountains','climbers','groups','group_new','reports','journal'])
def test_pages_require_login(client,route):
    response=client.get(reverse(route))
    assert response.status_code==302 and '/login/' in response.url

def test_unauthorized_post_cannot_create_record(client,db):
    response=client.post(reverse('mountain_new'),{'name':'X','height':20,'country':'X','region':'X'})
    assert response.status_code==302 and Mountain.objects.count()==0

def test_server_rejects_direct_update_of_used_mountain(client,data):
    user,mountain,_,_=data
    client.force_login(user)
    response=client.post(reverse('mountain_edit',args=[mountain.pk]),{'name':'Hacked','height':1,'country':'X','region':'X'})
    mountain.refresh_from_db()
    assert response.status_code==200 and mountain.name!='Hacked'
    assert Event.objects.get().code=='MOUNTAIN_IN_USE'

def test_invalid_form_records_hook_event(client,data):
    user,*_=data;client.force_login(user)
    response=client.post(reverse('mountain_new'),{'name':'','height':0,'country':'X','region':'X'})
    assert response.status_code==200 and Event.objects.get().code=='INVALID_INPUT'

def test_f1_history_chronological(client,data):
    user,mountain,_,group=data;client.force_login(user)
    AscentGroup.objects.create(name='Раннее',mountain=mountain,started_at=group.started_at-timedelta(days=2))
    response=client.get(reverse('groups'),{'mountain':mountain.pk})
    assert [g.name for g in response.context['items']]==['Раннее','Тестовая группа']

@pytest.mark.parametrize('route',['home','mountains','climbers','groups','reports','journal','group_new','climber_new','mountain_new'])
def test_pages_render_for_authenticated_user(client,data,route):
    user,*_=data;client.force_login(user)
    assert client.get(reverse(route)).status_code==200

def test_create_group_through_http(client,data):
    user,mountain,_,_=data;client.force_login(user)
    response=client.post(reverse('group_new'),{'name':'Новая группа','mountain':mountain.pk,'started_at':'2026-08-01T09:00'})
    assert response.status_code==302 and AscentGroup.objects.filter(name='Новая группа').exists()

def test_health_reports_environment_and_database(client,db):
    assert client.get('/health/').json()['status']=='ok'

def test_logout_requires_post(client,data):
    user,*_=data;client.force_login(user)
    assert client.get(reverse('logout')).status_code==405
    assert client.post(reverse('logout')).status_code==302

def test_csrf_protection(data):
    from django.test import Client
    user,*_=data
    client=Client(enforce_csrf_checks=True);client.force_login(user)
    assert client.post(reverse('climber_new'),{'full_name':'X','address':'X'}).status_code==403

