from django.urls import path

from . import views

app_name = 'notifications'

urlpatterns = [
    path('', views.NotificationInboxView.as_view(), name='inbox'),
    path(
        'go/ticket/<slug:ticket_slug>/',
        views.TicketNotificationRedirectView.as_view(),
        name='ticket_redirect',
    ),
    path('api/vapid-public-key/', views.VapidPublicKeyView.as_view(), name='vapid_public_key'),
    path('api/subscribe/', views.PushSubscribeView.as_view(), name='subscribe'),
    path('api/unsubscribe/', views.PushUnsubscribeView.as_view(), name='unsubscribe'),
    path('api/unread-count/', views.UnreadCountView.as_view(), name='unread_count'),
    path('api/recent/', views.RecentNotificationsView.as_view(), name='recent'),
    path('api/<int:pk>/read/', views.MarkNotificationReadView.as_view(), name='mark_read'),
    path('api/read-all/', views.MarkAllNotificationsReadView.as_view(), name='mark_all_read'),
]
