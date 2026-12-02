
from django.db import models
from django.contrib.auth.models import User


# EVENT BOOKINGS
class EventBooking(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()

    # Ownership: connects a booking to a registered user
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='event_bookings'
    )

    # Existing field - preserves old booking records
    event = models.CharField(max_length=100)

    # Foreign Key connecting bookings to the Event table
    event_record = models.ForeignKey(
        'Event',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bookings'
    )

    tickets = models.IntegerField()
    date = models.DateField()
    payment_method = models.CharField(max_length=50)
    message = models.TextField(blank=True)

    def __str__(self):
        return self.name


# LAB 6: BASIC FILE UPLOAD
class EventFile(models.Model):
    title = models.CharField(max_length=100)
    file = models.FileField(upload_to='event_files/')

    # Ownership: connects an uploaded file to its uploader
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='uploaded_event_files'
    )

    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


# DISTRICT MEMORIES: EVENT PHOTO GALLERY
class EventPost(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )
    event_name = models.CharField(max_length=200)
    event_date = models.DateField()
    location = models.CharField(max_length=200)
    photo = models.ImageField(
        upload_to='event_photos/',
        blank=True,
        null=True
    )
    caption = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.event_name


# MULTIPLE PHOTOS FOR DISTRICT MEMORIES
class EventPhoto(models.Model):
    post = models.ForeignKey(
        EventPost,
        on_delete=models.CASCADE,
        related_name='photos'
    )
    image = models.ImageField(upload_to='event_photos/')

    def __str__(self):
        return self.post.event_name


# LAB 7: USER ACTIVITY TRACKING
class ActivityLog(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )
    page = models.CharField(max_length=100)
    visited_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.page}"


# EVENT MANAGEMENT
class Event(models.Model):

    CATEGORY_CHOICES = [
        ('Music', 'Music'),
        ('Comedy', 'Comedy'),
        ('Food', 'Food'),
        ('Culture', 'Culture'),
        ('Sports', 'Sports'),
        ('Art', 'Art'),
    ]

    STATUS_CHOICES = [
        ('Upcoming', 'Upcoming'),
        ('Completed', 'Completed'),
        ('Cancelled', 'Cancelled'),
    ]

    event_name = models.CharField(max_length=200, unique=True)

    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES
    )

    schedule = models.CharField(max_length=100)
    description = models.TextField()
    location = models.CharField(max_length=200)

    ticket_price = models.DecimalField(
        max_digits=8,
        decimal_places=2
    )

    # Admin-controlled ticket capacity
    ticket_capacity = models.PositiveIntegerField(default=100)

    # Existing image URL (optional)
    image_url = models.URLField(blank=True)

    # New image upload field
    image = models.ImageField(
        upload_to='event_images/',
        blank=True,
        null=True
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Upcoming'
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ticket_price__gte=0),
                name='event_ticket_price_nonnegative'
            )
        ]

    def __str__(self):
        return self.event_name
