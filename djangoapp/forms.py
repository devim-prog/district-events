
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils import timezone
from django.utils.dateparse import parse_date

from .models import EventFile, EventPost, Event, EventBooking


class SignupForm(UserCreationForm):

    email = forms.EmailField()

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']


# BASIC FILE UPLOAD FORM
class EventFileForm(forms.ModelForm):

    class Meta:
        model = EventFile
        fields = ['title', 'file']


# DISTRICT MEMORIES: EVENT POST FORM
class EventPostForm(forms.ModelForm):

    event_name = forms.ChoiceField(
        choices=[],
        widget=forms.Select()
    )

    class Meta:
        model = EventPost
        fields = ['event_name', 'event_date', 'location', 'caption']

        widgets = {
            'event_date': forms.DateInput(attrs={
                'type': 'date',
                'readonly': 'readonly'
            }),
            'caption': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Share your experience...'
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.user = user
        self.selected_booking = None
        self.bookings = []

        # CREATE MEMORY: Show only the user's past bookings
        if user and user.is_authenticated:

            self.bookings = list(
                EventBooking.objects.filter(
                    user=user,
                    date__lt=timezone.localdate()
                ).order_by('-date')
            )

            self.fields['event_name'].choices = [
                ('', 'Select a past booked event')
            ] + [
                (
                    str(booking.id),
                    f"{booking.event} - {booking.date}"
                )
                for booking in self.bookings
            ]

            if not self.bookings:
                self.fields['event_name'].choices = [
                    ('', 'No bookings yet')
                ]

        # EDIT MEMORY: Preserve existing editing functionality
        else:

            events = Event.objects.all().order_by('event_name')

            self.fields['event_name'].choices = [
                ('', 'Select an event'),
            ] + [
                (event.event_name, event.event_name)
                for event in events
            ]

    def clean_event_name(self):

        selected_value = self.cleaned_data.get('event_name')

        # When creating a memory using a past booking
        if self.user and self.user.is_authenticated:

            if not selected_value:
                raise forms.ValidationError(
                    "Please select a past booked event."
                )

            booking = EventBooking.objects.filter(
                id=selected_value,
                user=self.user,
                date__lt=timezone.localdate()
            ).first()

            if not booking:
                raise forms.ValidationError(
                    "Invalid or unavailable booking."
                )

            self.selected_booking = booking

            return booking.event

        # When editing an existing memory
        return selected_value

    def clean_event_date(self):

        event_date = self.cleaned_data.get('event_date')

        if self.user and self.user.is_authenticated:

            if not event_date:
                raise forms.ValidationError(
                    "Please select an event date."
                )

            if event_date >= timezone.localdate():
                raise forms.ValidationError(
                    "You can only share memories of past events."
                )

            if self.selected_booking:

                if event_date != self.selected_booking.date:
                    raise forms.ValidationError(
                        "The date must match your selected booking."
                    )

        return event_date


# WIDGET FOR SELECTING MULTIPLE IMAGES
class MultipleImageInput(forms.ClearableFileInput):
    allow_multiple_selected = True


# FORM FIELD FOR VALIDATING MULTIPLE IMAGES
class MultipleImageField(forms.ImageField):

    widget = MultipleImageInput

    def clean(self, data, initial=None):
        single_file_clean = super().clean

        if isinstance(data, (list, tuple)):
            return [single_file_clean(item, initial) for item in data]

        return single_file_clean(data, initial)


# MULTIPLE PHOTO UPLOAD FORM
class MultiplePhotoForm(forms.Form):

    photos = MultipleImageField(
        widget=MultipleImageInput(attrs={
            'accept': 'image/*'
        })
    )


# ADMIN: EVENT MANAGEMENT FORM
class EventForm(forms.ModelForm):

    schedule = forms.CharField(
        required=False,
        widget=forms.HiddenInput()
    )

    class Meta:
        model = Event

        fields = [
            'event_name',
            'category',
            'schedule',
            'description',
            'location',
            'ticket_price',
            'ticket_capacity',
            'image_url',
            'image',
            'status'
        ]

        widgets = {
            'description': forms.Textarea(attrs={
                'rows': 4
            }),
        }

    def clean_schedule(self):

        schedule = self.cleaned_data.get('schedule', '').strip()

        # Preserve an existing legacy schedule instead of
        # accidentally deleting it during an edit.
        if not schedule and self.instance.pk:
            return self.instance.schedule

        if not schedule:
            raise forms.ValidationError(
                "Please select at least one event date."
            )

        dates = schedule.split(',')
        cleaned_dates = []

        for date_string in dates:

            date_string = date_string.strip()

            parsed_date = parse_date(date_string)

            if not parsed_date:
                raise forms.ValidationError(
                    "Invalid date format. Please select dates using the date picker."
                )

            if date_string != parsed_date.isoformat():
                raise forms.ValidationError(
                    "Dates must be in YYYY-MM-DD format."
                )

            if date_string not in cleaned_dates:
                cleaned_dates.append(date_string)

        cleaned_dates.sort()

        cleaned_schedule = ','.join(cleaned_dates)

        # Existing Event.schedule field is limited to 100 characters.
        if len(cleaned_schedule) > 100:
            raise forms.ValidationError(
                "Too many dates selected. The schedule field can currently store "
                "only a limited number of dates."
            )

        return cleaned_schedule
