from datetime import date
from django import forms
from .models import AscentGroup, Climber, Mountain

DATETIME_WIDGET = forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M')

class MountainForm(forms.ModelForm):
    class Meta:
        model = Mountain
        fields = ['name', 'height', 'country', 'region']

class ClimberForm(forms.ModelForm):
    class Meta:
        model = Climber
        fields = ['full_name', 'address', 'phone']

class GroupForm(forms.ModelForm):
    class Meta:
        model = AscentGroup
        fields = ['name', 'mountain', 'started_at']
        widgets = {'started_at': DATETIME_WIDGET}

class MemberForm(forms.Form):
    climber = forms.ModelChoiceField(label='Альпинист', queryset=Climber.objects.all())

class GroupNoteForm(forms.Form):
    note = forms.CharField(label='Примечание', max_length=1000, required=False,
                           widget=forms.Textarea(attrs={'rows':3}))

class FinishForm(forms.Form):
    ended_at = forms.DateTimeField(label='Фактическое завершение', widget=DATETIME_WIDGET)

class PeriodForm(forms.Form):
    first = forms.DateField(label='С даты', widget=forms.DateInput(attrs={'type': 'date'}))
    last = forms.DateField(label='По дату включительно', widget=forms.DateInput(attrs={'type': 'date'}))

    def clean(self):
        data = super().clean()
        if data.get('first') and data.get('last') and data['first'] > data['last']:
            raise forms.ValidationError('Начальная дата не может быть позже конечной.')
        if data.get('last') == date.max:
            self.add_error('last', 'Указанная граница периода не поддерживается.')
        return data

class MountainFilterForm(forms.Form):
    mountain = forms.IntegerField(min_value=1, max_value=9223372036854775807)
