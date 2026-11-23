from datetime import datetime, timedelta
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from club.models import AscentGroup, Climber, Membership, Mountain

class Command(BaseCommand):
    help = 'Create an explicit fictional demo dataset in an empty project database.'

    @transaction.atomic
    def handle(self, *args, **options):
        if Mountain.objects.exists() or Climber.objects.exists() or AscentGroup.objects.exists():
            raise CommandError('Database already has club records. Demo import cancelled; no data overwritten.')
        specs = [
            ('Эльбрус', 5642, 'Россия', 'Кабардино-Балкария'),
            ('Казбек', 5033, 'Грузия', 'Мцхета-Мтианети'),
            ('Белуха', 4509, 'Россия', 'Алтай'),
            ('Монблан', 4808, 'Франция', 'Альпы'),
            ('Арарат', 5137, 'Турция', 'Восточная Анатолия'),
            ('Фишт', 2867, 'Россия', 'Западный Кавказ'),
        ]
        mountains = [Mountain.objects.create(name=n, height=h, country=c, region=r) for n,h,c,r in specs]
        names = ['Алексей Демин','Мария Лесная','Илья Северный','Анна Кедрова','Дмитрий Речной',
                 'Елена Высоцкая','Павел Ветров','Ольга Полевая','Роман Озеров','Софья Горная']
        people = [Climber.objects.create(full_name=n, address=f'Учебный город, Тестовая улица, дом {i+1}') for i,n in enumerate(names)]
        start = timezone.make_aware(datetime(2026, 7, 1, 9))
        for i in range(8):
            group = AscentGroup.objects.create(name=f'Группа {i+1:02}', mountain=mountains[i % 5],
                started_at=start+timedelta(days=i*5), ended_at=(start+timedelta(days=i*5+2)) if i<7 else None)
            indices = [i % 10, (i+1)%10, (i+3)%10]
            if i==5: indices=[0,1,8]  # Repeated Elbrus ascent for the first two climbers.
            Membership.objects.bulk_create([Membership(group=group,climber=people[j]) for j in indices])
        self.stdout.write(self.style.SUCCESS('Created 6 mountains, 10 fictional climbers and 8 ascents.'))

