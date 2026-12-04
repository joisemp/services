from django.conf import settings
from django.db import models


class Notification(models.Model):
    """In-app notification delivered to a single user."""

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='notifications',
        on_delete=models.CASCADE,
    )
    organization = models.ForeignKey(
        'core.Organization',
        related_name='notifications',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=200)
    body = models.CharField(max_length=500, blank=True)
    notification_type = models.CharField(max_length=64, db_index=True)
    click_path = models.CharField(max_length=500, blank=True)
    ticket = models.ForeignKey(
        'ticket_management.Ticket',
        related_name='notifications',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read', '-created_at']),
        ]

    def __str__(self):
        return f'{self.notification_type}: {self.title[:40]} → {self.recipient_id}'


class PushSubscription(models.Model):
    """Browser Web Push subscription (one row per device/browser)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='push_subscriptions',
        on_delete=models.CASCADE,
    )
    endpoint = models.URLField(max_length=500, unique=True)
    p256dh = models.CharField(max_length=255)
    auth = models.CharField(max_length=255)
    user_agent = models.CharField(max_length=512, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f'PushSubscription(user={self.user_id}, endpoint={self.endpoint[:48]}...)'

    def as_webpush_info(self):
        return {
            'endpoint': self.endpoint,
            'keys': {
                'p256dh': self.p256dh,
                'auth': self.auth,
            },
        }
