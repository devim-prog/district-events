
from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Authentication
    path('signup/', views.signup, name='signup'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),

    # Password Reset
    path('password-reset/', auth_views.PasswordResetView.as_view(
        template_name='password_reset.html'
    ), name='password_reset'),

    path('password-reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='password_reset_done.html'
    ), name='password_reset_done'),

    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='password_reset_confirm.html'
    ), name='password_reset_confirm'),

    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='password_reset_complete.html'
    ), name='password_reset_complete'),

    # Dashboards
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('user-dashboard/', views.user_dashboard, name='user_dashboard'),

    # Website Pages
    path('', views.home, name='home'),
    path('events/', views.events, name='events'),
    path('bookings/', views.bookings, name='bookings'),
    path('booking-success/', views.booking_success, name='booking_success'),
    path('my-bookings/', views.my_bookings, name='my_bookings'),

    # AJAX - Live Event Search
    path('ajax/event-search/', views.ajax_event_search, name='ajax_event_search'),

    # Booking CRUD
    path('booking-list/', views.booking_list, name='booking_list'),
    path('update-booking/<int:id>/', views.update_booking, name='update_booking'),
    path('delete-booking/<int:id>/', views.delete_booking, name='delete_booking'),

    # ADMIN: EVENT MANAGEMENT
    path('manage-events/', views.manage_events, name='manage_events'),
    path('add-event/', views.add_event, name='add_event'),
    path('edit-event/<int:id>/', views.edit_event, name='edit_event'),
    path('delete-event/<int:id>/', views.delete_event, name='delete_event'),

    # Basic File Upload and Download
    path('upload-file/', views.upload_file, name='upload_file'),
    path('file-list/', views.file_list, name='file_list'),
    path('download-file/<int:id>/', views.download_file, name='download_file'),

    # District Memories Gallery
    path('gallery/', views.gallery, name='gallery'),
    path('share-memory/', views.create_post, name='create_post'),

    # Edit and Delete Memories
    path('edit-memory/<int:id>/', views.edit_memory, name='edit_memory'),
    path('delete-memory/<int:id>/', views.delete_memory, name='delete_memory'),

    # Download All Memory Photos as ZIP
    path('download-memory/<int:id>/', views.download_post_photos, name='download_post_photos'),

    # Download Individual Memory Photo
    path('download-photo/<int:photo_id>/', views.download_single_photo, name='download_single_photo'),

    # LAB 7: SESSION AND COOKIE
    path('session-cookie/', views.session_cookie_demo, name='session_cookie_demo'),

    # LAB 7: ACTIVITY DASHBOARDS
    path('my-activity/', views.my_activity, name='my_activity'),
    path('admin-activity/', views.admin_activity, name='admin_activity'),
]
