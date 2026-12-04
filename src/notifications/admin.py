from django.contrib import admin

from .models import Notification, PushSubscription


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'recipient', 'notification_type', 'is_read', 'created_at')
    list_filter = ('is_read', 'notification_type')
    search_fields = ('title', 'body', 'recipient__email')
    raw_id_fields = ('recipient', 'organization', 'ticket')


@admin.register(PushSubscription)
class PushSubscriptionAdmin(admin.ModelAdmin):
    list_display = ('user', 'endpoint', 'updated_at')
    search_fields = ('user__email', 'endpoint')
    raw_id_fields = ('user',)
