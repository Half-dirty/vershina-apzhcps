from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from . import forms, queries, services
from .hooks import user_action_rejected
from .models import AscentGroup, Climber, Event, Mountain

def health(request):
    with connection.cursor() as cursor:
        cursor.execute('SELECT 1')
        cursor.fetchone()
    return JsonResponse({'project': 'vershina', 'status': 'ok', 'environment': settings.APP_ENV, 'version': settings.APP_VERSION, 'database': connection.vendor})

@login_required
def home(request):
    return render(request, 'club/home.html', {
        'mountains': Mountain.objects.count(), 'climbers': Climber.objects.count(),
        'groups': AscentGroup.objects.count(), 'active': AscentGroup.objects.filter(ended_at__isnull=True).count(),
    })

def rejection(request, form, error):
    form.add_error(None, error.message)

def invalid_form_hook(request, form):
    user_action_rejected.send(sender=type(form), user=request.user, code='INVALID_INPUT',
                              object_ref='', message='Отклонена форма: некорректные значения полей.')

@login_required
def mountains(request):
    return render(request, 'club/mountains.html', {'items': queries.mountain_totals()})

@login_required
def edit_mountain(request, pk=None):
    obj = get_object_or_404(Mountain, pk=pk) if pk else None
    form = forms.MountainForm(request.POST if request.method == 'POST' else None, instance=obj)
    if request.method == 'POST':
        if form.is_valid():
            try:
                services.save_mountain(data=form.cleaned_data, pk=pk, user=request.user)
            except services.ActionRejected as error:
                rejection(request, form, error)
            else:
                messages.success(request, 'Вершина сохранена.')
                return redirect('mountains')
        else:
            invalid_form_hook(request, form)
    return render(request, 'club/form.html', {'form': form, 'title': 'Изменить вершину' if pk else 'Новая вершина'})

@login_required
def climbers(request):
    return render(request, 'club/climbers.html', {'items': Climber.objects.all()})

@login_required
def edit_climber(request, pk=None):
    obj = get_object_or_404(Climber, pk=pk) if pk else None
    form = forms.ClimberForm(request.POST if request.method == 'POST' else None, instance=obj)
    if request.method == 'POST':
        if form.is_valid():
            try:
                services.save_climber(data=form.cleaned_data, pk=pk, user=request.user)
            except services.ActionRejected as error:
                rejection(request, form, error)
            else:
                messages.success(request, 'Карточка альпиниста сохранена.')
                return redirect('climbers')
        else:
            invalid_form_hook(request, form)
    return render(request, 'club/form.html', {'form': form, 'title': 'Карточка альпиниста'})

@login_required
def groups(request):
    items = AscentGroup.objects.select_related('mountain').prefetch_related('members')
    mountain = request.GET.get('mountain', '')
    mountain_error = ''
    has_period = bool(request.GET.get('first') or request.GET.get('last'))
    form = forms.PeriodForm(request.GET if has_period else None)
    if form.is_bound:
        if form.is_valid():
            try:
                items = queries.overlapping_groups(form.cleaned_data['first'], form.cleaned_data['last']).prefetch_related('members')
            except (OverflowError, ValueError):
                form.add_error('last', 'Указанная граница периода не поддерживается.')
        if form.errors:
            items = items.none()
            invalid_form_hook(request, form)
    if mountain:
        selection = forms.MountainFilterForm({'mountain': mountain})
        if selection.is_valid():
            items = items.filter(mountain_id=selection.cleaned_data['mountain'])
        else:
            mountain_error = 'Некорректно выбрана вершина. Откройте список всех вершин.'
            items = items.none()
            invalid_form_hook(request, selection)
    return render(request, 'club/groups.html', {'items': items, 'selected_mountain': mountain,
                                              'period_form': form, 'mountain_error': mountain_error})

@login_required
def new_group(request):
    form = forms.GroupForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST':
        if form.is_valid():
            try:
                group = services.create_group(data=form.cleaned_data, user=request.user)
            except services.ActionRejected as error:
                rejection(request, form, error)
            else:
                return redirect('group', pk=group.pk)
        else:
            invalid_form_hook(request, form)
    return render(request, 'club/form.html', {'form': form, 'title': 'Новое восхождение'})

@login_required
def group_detail(request, pk):
    group = get_object_or_404(AscentGroup.objects.select_related('mountain'), pk=pk)
    member_form, finish_form = forms.MemberForm(), forms.FinishForm()
    note_form = forms.GroupNoteForm(initial={'note':group.note or ''})
    if request.method == 'POST':
        if request.POST.get('action') == 'note':
            note_form = forms.GroupNoteForm(request.POST)
            form = note_form
            operation = lambda: services.save_group_note(group_pk=pk, note=form.cleaned_data['note'], user=request.user)
        elif request.POST.get('action') == 'member':
            member_form = forms.MemberForm(request.POST)
            form = member_form
            operation = lambda: services.add_member(group_pk=pk, climber=form.cleaned_data['climber'], user=request.user)
        else:
            finish_form = forms.FinishForm(request.POST)
            form = finish_form
            operation = lambda: services.finish_group(group_pk=pk, ended_at=form.cleaned_data['ended_at'], user=request.user)
        if form.is_valid():
            try:
                operation()
            except services.ActionRejected as error:
                rejection(request, form, error)
            else:
                messages.success(request, 'Изменение сохранено.')
                return redirect('group', pk=pk)
        else:
            invalid_form_hook(request, form)
    return render(request, 'club/group.html', {'group': group, 'member_form': member_form,
                                             'finish_form': finish_form, 'note_form':note_form})

@login_required
def reports(request):
    form = forms.PeriodForm(request.GET or None)
    people = None
    if form.is_bound:
        if form.is_valid():
            people = queries.climbers_in_period(form.cleaned_data['first'], form.cleaned_data['last'])
        else:
            invalid_form_hook(request, form)
    return render(request, 'club/reports.html', {
        'form': form, 'people': people, 'counts': queries.climber_mountain_counts(),
        'totals': queries.mountain_totals(),
    })

@login_required
def journal(request):
    return render(request, 'club/journal.html', {'items': Event.objects.select_related('user')[:100]})
