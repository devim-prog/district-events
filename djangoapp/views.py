import io
import os
import zipfile

from functools import wraps

from django.db.models import Q
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import FileResponse, HttpResponse, JsonResponse
from django.utils.dateparse import parse_date

from .models import (
    EventBooking,
    EventFile,
    EventPost,
    EventPhoto,
    ActivityLog,
    Event
)

from .forms import SignupForm, EventFileForm, EventPostForm, MultiplePhotoForm


# ACTIVITY TRACKING
def log_activity(request, page_name):
    if request.user.is_authenticated:
        ActivityLog.objects.create(
            user=request.user,
            page=page_name
        )

# GET VALID DATES STORED FOR AN EVENT
def get_event_dates(event):
    dates = []

    for value in (event.schedule or '').split(','):
        value = value.strip()
        parsed = parse_date(value)

        if parsed and parsed.isoformat() == value:
            dates.append(parsed)

    return sorted(set(dates))


# CHECK TICKETS SOLD FOR A PARTICULAR DATE
def get_tickets_sold(event, booking_date):
    return sum(
        EventBooking.objects.filter(
            event_record=event,
            date=booking_date
        ).values_list('tickets', flat=True)
    )


# CHECK WHETHER AN EVENT IS SOLD OUT
def get_event_sold_out(event):

    event_dates = get_event_dates(event)

    # If dates are configured, mark sold out only if
    # every available date has reached its capacity.
    if event_dates:
        return all(
            get_tickets_sold(event, date) >= event.ticket_capacity
            for date in event_dates
        )

    # Fallback for old events with legacy schedules
    tickets_sold = sum(
        EventBooking.objects.filter(
            event_record=event
        ).values_list('tickets', flat=True)
    )

    return tickets_sold >= event.ticket_capacity


# ROLE-BASED ACCESS CONTROL
def role_required(role):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):

            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            if request.user.groups.filter(name=role).exists():
                return view_func(request, *args, **kwargs)

            return render(request, 'access_denied.html', status=403)

        return wrapper
    return decorator


# SIGNUP
def signup(request):
    if request.method == 'POST':
        form = SignupForm(request.POST)

        if form.is_valid():
            user = form.save()
            user_group, created = Group.objects.get_or_create(name='User')
            user.groups.add(user_group)
            login(request, user)
            return redirect('user_dashboard')

    else:
        form = SignupForm()

    return render(request, 'signup.html', {'form': form})


# LOGIN
def user_login(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():
            user = form.get_user()
            login(request, user)

            if user.is_superuser or user.groups.filter(name='Admin').exists():
                return redirect('admin_dashboard')

            elif user.groups.filter(name='User').exists():
                return redirect('user_dashboard')

            else:
                return render(request, 'access_denied.html', status=403)

    else:
        form = AuthenticationForm()

    return render(request, 'login.html', {'form': form})


# LOGOUT
@login_required
def user_logout(request):
    if request.method == 'POST':
        logout(request)
        return redirect('login')

    return redirect('home')


# ADMIN DASHBOARD
@role_required('Admin')
def admin_dashboard(request):
    log_activity(request, 'Admin Dashboard')
    return render(request, 'admin_dashboard.html')


# USER DASHBOARD
@role_required('User')
def user_dashboard(request):
    log_activity(request, 'User Dashboard')
    return render(request, 'user_dashboard.html')


# HOME PAGE
@login_required
def home(request):
    log_activity(request, 'Home')
    return render(request, 'index.html')



# EVENTS PAGE
@login_required
def events(request):
    log_activity(request, 'Events')

    event_list = Event.objects.all().order_by('event_name')

    for event in event_list:
        event.sold_out = get_event_sold_out(event)

        # Prefer uploaded image, otherwise use image URL
        if event.image:
            event.display_image = event.image.url
        else:
            event.display_image = event.image_url

    return render(request, 'events.html', {
        'events': event_list
    })

# CREATE BOOKING WITH SERVER-SIDE VALIDATION
@login_required
def bookings(request):

    event_list = Event.objects.filter(
        status='Upcoming'
    ).order_by('event_name')

    error = None
    selected_event = None
    form_data = {}

    if request.method == 'POST':

        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        event_id = request.POST.get('event', '')
        tickets_value = request.POST.get('tickets', '')
        date_value = request.POST.get('date', '')
        payment = request.POST.get('payment', '')
        message = request.POST.get('message', '').strip()
        form_data = request.POST.dict()

        # VALIDATE NAME
        if not name or len(name) > 100:
            error = "Please enter a valid name (maximum 100 characters)."

        # VALIDATE EMAIL
        if not error:
            try:
                validate_email(email)
            except ValidationError:
                error = "Please enter a valid email address."

        # VALIDATE EVENT
        if not error:
            if not event_id.isdigit():
                error = "Please select a valid event."
            else:
                selected_event = Event.objects.filter(
                    id=int(event_id), status='Upcoming'
                ).first()

                if not selected_event:
                    error = "The selected event is unavailable."

        # VALIDATE TICKETS
        tickets = None

        if not error:
            try:
                tickets = int(tickets_value)

                if tickets < 1 or tickets > 10:
                    error = "You can book between 1 and 10 tickets."

            except (ValueError, TypeError):
                error = "Please enter a valid number of tickets."

        # VALIDATE DATE
        booking_date = None

        if not error:
            booking_date = parse_date(date_value)

            if not booking_date:
                error = "Please select a valid booking date."

            elif booking_date not in get_event_dates(selected_event):
                error = (
                    "Please select a date offered for this event."
                )

        # VALIDATE PAYMENT METHOD
        if not error and payment not in ['upi', 'card']:
            error = "Please select a valid payment method."

        # VALIDATE TERMS
        if not error and 'terms' not in request.POST:
            error = "Please accept the booking terms."

        # SAVE BOOKING WITH DATE-WISE CAPACITY CHECK
        if not error:
            try:
                with transaction.atomic():

                    locked_event = Event.objects.select_for_update().get(
                        id=selected_event.id
                    )

                    # Recheck date after locking the event
                    if booking_date not in get_event_dates(locked_event):
                        error = (
                            "This date is no longer available for this event."
                        )

                    tickets_sold = get_tickets_sold(
                        locked_event, booking_date
                    )

                    remaining_tickets = (
                        locked_event.ticket_capacity - tickets_sold
                    )

                    if locked_event.status != 'Upcoming':
                        error = "This event is no longer available."

                    elif error:
                        pass

                    elif remaining_tickets <= 0:
                        error = "Sorry, this date is Sold Out."

                    elif tickets > remaining_tickets:
                        error = (
                            f"Only {remaining_tickets} tickets are "
                            "remaining for this date."
                        )

                    else:
                        EventBooking.objects.create(
                            user=request.user,
                            name=name,
                            email=email,
                            event=locked_event.event_name,
                            event_record=locked_event,
                            tickets=tickets,
                            date=booking_date,
                            payment_method=payment,
                            message=message
                        )

                        return redirect('booking_success')

            except Event.DoesNotExist:
                error = "The selected event is unavailable."

    else:
        # PRESELECT EVENT FROM URL
        selected_event_id = request.GET.get('event', '')

        if selected_event_id.isdigit():
            selected_event = Event.objects.filter(
                id=int(selected_event_id), status='Upcoming'
            ).first()

    log_activity(request, 'Book Now')

    return render(request, 'bookings.html', {
        'events': event_list,
        'selected_event': selected_event,
        'error': error,
        'form_data': form_data
    })

# BOOKING SUCCESS
@login_required
def booking_success(request):
    log_activity(request, 'Booking Success')
    return render(request, 'booking_success.html')


# ADMIN: VIEW ALL BOOKINGS
@role_required('Admin')
def booking_list(request):
    log_activity(request, 'Booking List')

    bookings = EventBooking.objects.select_related(
        'event_record'
    ).all()

    return render(request, 'booking_list.html', {
        'bookings': bookings
    })


# ADMIN: UPDATE BOOKING
@role_required('Admin')
def update_booking(request, id):
    booking = get_object_or_404(EventBooking, id=id)

    event_list = Event.objects.all().order_by('event_name')

    if request.method == 'POST':

        booking.name = request.POST.get('name')
        booking.email = request.POST.get('email')

        event_id = request.POST.get('event')

        selected_event = Event.objects.filter(
            id=event_id
        ).first()

        if selected_event:
            booking.event_record = selected_event
            booking.event = selected_event.event_name

        booking.tickets = request.POST.get('tickets')
        booking.date = request.POST.get('date')
        booking.payment_method = request.POST.get('payment')
        booking.message = request.POST.get('message')

        booking.save()

        return redirect('booking_list')

    log_activity(request, 'Update Booking')

    return render(request, 'update_booking.html', {
        'booking': booking,
        'events': event_list
    })


# ADMIN: DELETE BOOKING
@role_required('Admin')
def delete_booking(request, id):
    booking = get_object_or_404(EventBooking, id=id)

    if request.method == 'POST':
        booking.delete()

    return redirect('booking_list')
# LAB 6: BASIC FILE UPLOAD
@login_required
def upload_file(request):
    if request.method == 'POST':
        form = EventFileForm(request.POST, request.FILES)

        if form.is_valid():
            uploaded_file = form.save(commit=False)
            uploaded_file.user = request.user
            uploaded_file.save()
            return redirect('file_list')

    else:
        form = EventFileForm()

    log_activity(request, 'Upload File')

    return render(request, 'upload_file.html', {
        'form': form
    })


# LAB 6: DISPLAY UPLOADED FILES
@login_required
def file_list(request):
    log_activity(request, 'File List')

    # ADMIN CAN VIEW ALL FILES
    if request.user.is_superuser or request.user.groups.filter(name='Admin').exists():

        files = EventFile.objects.all().order_by('-uploaded_at')

    # NORMAL USER CAN VIEW ONLY THEIR OWN FILES
    else:

        files = EventFile.objects.filter(
            user=request.user
        ).order_by('-uploaded_at')

    return render(request, 'file_list.html', {
        'files': files
    })


# LAB 6: DOWNLOAD FILE WITH OWNERSHIP CHECK
@login_required
def download_file(request, id):

    uploaded_file = get_object_or_404(EventFile, id=id)

    # ADMIN CAN DOWNLOAD ANY FILE
    if request.user.is_superuser or request.user.groups.filter(name='Admin').exists():
        pass

    # NORMAL USER CAN DOWNLOAD ONLY THEIR OWN FILES
    elif uploaded_file.user != request.user:
        return render(request, 'access_denied.html', status=403)

    return FileResponse(
        uploaded_file.file.open('rb'),
        as_attachment=True
    )


# DISTRICT MEMORIES: CREATE POST WITH MULTIPLE PHOTOS
@login_required
def create_post(request):

    if request.method == 'POST':
        form = EventPostForm(request.POST, user=request.user)
        photo_form = MultiplePhotoForm(request.POST, request.FILES)

        if form.is_valid() and photo_form.is_valid():

            post = form.save(commit=False)
            post.user = request.user

            post.event_date = form.cleaned_data['event_date']
            post.event_name = form.cleaned_data['event_name']

            post.save()

            photos = request.FILES.getlist('photos')

            for photo in photos:
                EventPhoto.objects.create(
                    post=post,
                    image=photo
                )

            return redirect('gallery')

    else:
        form = EventPostForm(user=request.user)
        photo_form = MultiplePhotoForm()

    log_activity(request, 'Share Memory')

    return render(request, 'create_post.html', {
        'form': form,
        'photo_form': photo_form
    })

# DISTRICT MEMORIES: GALLERY
def gallery(request):

    log_activity(request, 'District Memories Gallery')

    posts = EventPost.objects.select_related(
        'user'
    ).prefetch_related(
        'photos'
    ).order_by('-created_at')

    for post in posts:

        post.gallery_photo_urls = [
            photo.image.url for photo in post.photos.all()
        ]

        # SUPPORT OLDER POSTS WITH A SINGLE PHOTO
        if not post.gallery_photo_urls and post.photo:
            post.gallery_photo_urls = [post.photo.url]

    # CHECK IF THE LOGGED-IN USER IS ADMIN
    can_manage_all_posts = (
        request.user.is_authenticated and (
            request.user.is_superuser or
            request.user.groups.filter(name='Admin').exists()
        )
    )

    return render(request, 'gallery.html', {
        'posts': posts,
        'can_manage_all_posts': can_manage_all_posts
    })


# DISTRICT MEMORIES: DOWNLOAD ALL PHOTOS AS ZIP
def download_post_photos(request, id):

    post = get_object_or_404(EventPost, id=id)

    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:

        photos = post.photos.all()

        if photos.exists():

            for number, photo in enumerate(photos, start=1):

                with photo.image.open('rb') as image_file:
                    filename = os.path.basename(photo.image.name)

                    zip_file.writestr(
                        f"photo_{number}_{filename}",
                        image_file.read()
                    )

        # SUPPORT OLDER POSTS WITH A SINGLE PHOTO
        elif post.photo:

            with post.photo.open('rb') as image_file:
                filename = os.path.basename(post.photo.name)

                zip_file.writestr(
                    filename,
                    image_file.read()
                )

    zip_buffer.seek(0)

    response = HttpResponse(
        zip_buffer.getvalue(),
        content_type='application/zip'
    )

    response['Content-Disposition'] = (
        f'attachment; filename="memory_{post.id}_photos.zip"'
    )

    return response


# DISTRICT MEMORIES: DOWNLOAD INDIVIDUAL PHOTO
def download_single_photo(request, photo_id):

    photo = get_object_or_404(EventPhoto, id=photo_id)

    filename = os.path.basename(photo.image.name)

    return FileResponse(
        photo.image.open('rb'),
        as_attachment=True,
        filename=filename
    )
# LAB 7: SESSION AND COOKIE
def session_cookie_demo(request):

    # SESSION: COUNT VISITS
    if request.method == 'GET':
        visit_count = request.session.get('visit_count', 0)
        visit_count += 1
        request.session['visit_count'] = visit_count

        log_activity(request, 'Session and Cookie Demo')

    # COOKIE: REMEMBER USERNAME
    if request.method == 'POST':

        if 'remember_name' in request.POST:

            username = request.POST.get('username')

            response = redirect('session_cookie_demo')

            if username:
                response.set_cookie(
                    'remembered_name',
                    username,
                    max_age=7 * 24 * 60 * 60
                )

            return response

        # CLEAR COOKIE
        elif 'clear_cookie' in request.POST:

            response = redirect('session_cookie_demo')
            response.delete_cookie('remembered_name')

            return response

    remembered_name = request.COOKIES.get('remembered_name', '')

    return render(request, 'session_cookie.html', {
        'visit_count': request.session.get('visit_count', 0),
        'remembered_name': remembered_name
    })


# MY ACTIVITY: SHOW ONLY THE LOGGED-IN USER'S ACTIVITY
@login_required
def my_activity(request):

    log_activity(request, 'My Activity Dashboard')

    activities = ActivityLog.objects.filter(
        user=request.user
    ).order_by('-visited_at')

    return render(request, 'my_activity.html', {
        'activities': activities
    })


# ADMIN ACTIVITY: SHOW ALL USERS' ACTIVITY
@role_required('Admin')
def admin_activity(request):

    log_activity(request, 'Admin Activity Dashboard')

    activities = ActivityLog.objects.select_related(
        'user'
    ).order_by('-visited_at')

    return render(request, 'admin_activity.html', {
        'activities': activities
    })


# MY BOOKINGS: SHOW ONLY THE LOGGED-IN USER'S BOOKINGS
@login_required
def my_bookings(request):

    log_activity(request, 'My Bookings')

    bookings = EventBooking.objects.filter(
        user=request.user
    ).select_related('event_record').order_by('-id')

    return render(request, 'my_bookings.html', {
        'bookings': bookings
    })


# EDIT DISTRICT MEMORY
@login_required
def edit_memory(request, id):
    post = get_object_or_404(EventPost, id=id)

    # ONLY OWNER, ADMIN GROUP OR SUPERUSER CAN EDIT
    if post.user != request.user and not (
        request.user.is_superuser or
        request.user.groups.filter(name='Admin').exists()
    ):
        return render(request, 'access_denied.html', status=403)

    if request.method == 'POST':
        form = EventPostForm(request.POST, request.FILES, instance=post)

        if form.is_valid():
            form.save()
            return redirect('gallery')

    else:
        form = EventPostForm(instance=post)

    return render(request, 'edit_memory.html', {
        'form': form,
        'post': post
    })


# DELETE DISTRICT MEMORY
@login_required
def delete_memory(request, id):
    post = get_object_or_404(EventPost, id=id)

    # ONLY OWNER, ADMIN GROUP OR SUPERUSER CAN DELETE
    if post.user != request.user and not (
        request.user.is_superuser or
        request.user.groups.filter(name='Admin').exists()
    ):
        return render(request, 'access_denied.html', status=403)

    if request.method == 'POST':
        post.delete()
        return redirect('gallery')

    return render(request, 'delete_memory.html', {
        'post': post
    })



# AJAX: LIVE EVENT SEARCH
def ajax_event_search(request):
    query = request.GET.get('q', '').strip()

    events = Event.objects.filter(status='Upcoming')

    if query:
        events = events.filter(
            Q(event_name__icontains=query) |
            Q(category__icontains=query) |
            Q(location__icontains=query)
        )

    event_data = []

    for event in events:

        # Prefer uploaded image, otherwise use image URL
        if event.image:
            display_image = event.image.url
        else:
            display_image = event.image_url

        event_data.append({
            'id': event.id,
            'event_name': event.event_name,
            'category': event.category,
            'schedule': str(event.schedule),
            'description': event.description,
            'location': event.location,
            'ticket_price': str(event.ticket_price),
            'image_url': display_image,
            'sold_out': get_event_sold_out(event),
        })

    return JsonResponse({'events': event_data})


# ADMIN: MANAGE EVENTS
@role_required('Admin')
def manage_events(request):
    log_activity(request, 'Manage Events')

    event_list = Event.objects.all().order_by('schedule')

    return render(request, 'manage_events.html', {
        'events': event_list
    })



# ADMIN: ADD EVENT
@role_required('Admin')
def add_event(request):
    from .forms import EventForm

    if request.method == 'POST':
        form = EventForm(request.POST, request.FILES)

        if form.is_valid():
            form.save()
            return redirect('manage_events')

    else:
        form = EventForm()

    log_activity(request, 'Add Event')

    return render(request, 'event_form.html', {
        'form': form,
        'title': 'Add New Event'
    })


# ADMIN: EDIT EVENT
@role_required('Admin')
def edit_event(request, id):
    from .forms import EventForm

    event = get_object_or_404(Event, id=id)

    if request.method == 'POST':
        form = EventForm(request.POST, request.FILES, instance=event)

        if form.is_valid():
            form.save()
            return redirect('manage_events')

    else:
        form = EventForm(instance=event)

    log_activity(request, 'Edit Event')

    return render(request, 'event_form.html', {
        'form': form,
        'title': 'Edit Event'
    })

# ADMIN: DELETE EVENT
@role_required('Admin')
def delete_event(request, id):
    event = get_object_or_404(Event, id=id)

    if request.method == 'POST':
        event.delete()
        return redirect('manage_events')

    return render(request, 'delete_event.html', {
        'event': event
    })
