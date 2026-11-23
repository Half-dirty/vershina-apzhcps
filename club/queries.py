from datetime import datetime, time, timedelta
from django.db.models import Count, Q
from django.utils import timezone
from .models import AscentGroup, Climber, Mountain

def date_bounds(first, last):
    if first > last:
        raise ValueError('Начальная дата не может быть позже конечной.')
    start = timezone.make_aware(datetime.combine(first, time.min))
    stop = timezone.make_aware(datetime.combine(last + timedelta(days=1), time.min))
    return start, stop

def overlapping_groups(first, last):
    start, stop = date_bounds(first, last)
    return AscentGroup.objects.filter(started_at__lt=stop).filter(
        Q(ended_at__isnull=True) | Q(ended_at__gte=start)
    ).select_related('mountain').order_by('started_at', 'pk')

def climbers_in_period(first, last):
    return Climber.objects.filter(ascents__in=overlapping_groups(first, last)).distinct()

def mountain_totals():
    return Mountain.objects.annotate(
        people=Count('ascents__members', filter=Q(ascents__ended_at__isnull=False), distinct=True)
    )

def climber_mountain_counts():
    # Include zero counts so each climber/mountain pair is represented.
    counts = {
        (row['members'], row['mountain_id']): row['total']
        for row in AscentGroup.objects.filter(ended_at__isnull=False).values('members', 'mountain_id')
        .annotate(total=Count('id')) if row['members'] is not None
    }
    mountains = list(Mountain.objects.all())
    return [(climber, mountain, counts.get((climber.pk, mountain.pk), 0))
            for climber in Climber.objects.all() for mountain in mountains]

