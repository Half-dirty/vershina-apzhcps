from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models

class Mountain(models.Model):
    name = models.CharField('Название', max_length=120)
    height = models.PositiveIntegerField('Высота, м', validators=[MinValueValidator(1)])
    country = models.CharField('Страна', max_length=100)
    region = models.CharField('Район', max_length=160)

    class Meta:
        ordering = ['name', 'pk']
        constraints = [models.CheckConstraint(condition=models.Q(height__gt=0), name='mountain_positive_height')]

    def __str__(self):
        return f'{self.name} ({self.height} м)'

class Climber(models.Model):
    full_name = models.CharField('ФИО', max_length=180)
    address = models.CharField('Адрес', max_length=250)
    phone = models.CharField('Телефон', max_length=30, null=True, blank=True,
        validators=[RegexValidator(r'^\+?[0-9 ()-]{7,30}$', 'Укажите телефон: 7–30 цифр, пробелов, скобок и дефисов; плюс допустим в начале.')])

    class Meta:
        ordering = ['full_name', 'pk']

    def __str__(self):
        return self.full_name

class AscentGroup(models.Model):
    name = models.CharField('Название группы', max_length=140)
    mountain = models.ForeignKey(Mountain, on_delete=models.PROTECT, related_name='ascents', verbose_name='Вершина')
    started_at = models.DateTimeField('Начало восхождения')
    ended_at = models.DateTimeField('Завершение', null=True, blank=True)
    note = models.TextField('Примечание', max_length=1000, null=True, blank=True)
    members = models.ManyToManyField(Climber, through='Membership', related_name='ascents', verbose_name='Участники')

    class Meta:
        ordering = ['started_at', 'pk']
        constraints = [models.CheckConstraint(
            condition=models.Q(ended_at__isnull=True) | models.Q(ended_at__gte=models.F('started_at')),
            name='ascent_end_after_start',
        )]

    def clean(self):
        if self.started_at and self.ended_at and self.ended_at < self.started_at:
            raise ValidationError({'ended_at': 'Завершение не может быть раньше начала.'})

    def __str__(self):
        return self.name

class Membership(models.Model):
    group = models.ForeignKey(AscentGroup, on_delete=models.PROTECT, related_name='memberships')
    climber = models.ForeignKey(Climber, on_delete=models.PROTECT, related_name='memberships')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['group', 'climber'], name='unique_group_climber')]

class Event(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    code = models.CharField(max_length=60)
    object_ref = models.CharField(max_length=100, blank=True)
    message = models.CharField(max_length=300)

    class Meta:
        ordering = ['-created_at', '-pk']
