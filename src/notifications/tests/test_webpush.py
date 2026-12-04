"""Tests for in-app notifications and Web Push helpers."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Organization, Space
from notifications.models import Notification, PushSubscription
from notifications.services.webpush import collect_recipients, notify_users
from ticket_management.models import Ticket

User = get_user_model()


class CollectRecipientsTests(TestCase):
    def test_filters_and_dedupes(self):
        org = Organization.objects.create(name='Org')
        a = User.objects.create_user(
            phone_number='+15550000001',
            email='a@example.com',
            password='Pass1234!',
            user_type='central_admin',
            organization=org,
        )
        inactive = User.objects.create_user(
            phone_number='+15550000002',
            email='b@example.com',
            password='Pass1234!',
            user_type='central_admin',
            organization=org,
        )
        inactive.is_active = False
        inactive.save(update_fields=['is_active'])

        result = collect_recipients([a, a, inactive, None], exclude_user=None)
        self.assertEqual(result, [a])


@override_settings(
    VAPID_PUBLIC_KEY='BPtestpublickey',
    VAPID_PRIVATE_KEY='testprivatekey',
    VAPID_ADMIN_EMAIL='mailto:test@example.com',
)
class NotifyUsersTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name='Notify Org')
        self.user = User.objects.create_user(
            phone_number='+15550000011',
            email='notify@example.com',
            password='Pass1234!',
            user_type='central_admin',
            organization=self.org,
        )
        self.sub = PushSubscription.objects.create(
            user=self.user,
            endpoint='https://push.example.com/sub/1',
            p256dh='p256dh-key',
            auth='auth-key',
        )

    @patch('notifications.services.webpush.send_web_push')
    def test_creates_notification_and_pushes(self, mock_send):
        mock_send.return_value = {'success': True, 'error': None, 'gone': False}
        result = notify_users(
            [self.user],
            'Hello',
            'World',
            data={'notification_type': 'test', 'click_path': '/notifications/'},
            organization=self.org,
        )
        self.assertEqual(result['created'], 1)
        self.assertEqual(result['success'], 1)
        self.assertEqual(Notification.objects.filter(recipient=self.user).count(), 1)
        mock_send.assert_called_once()

    @patch('notifications.services.webpush.send_web_push')
    def test_removes_gone_subscriptions(self, mock_send):
        mock_send.return_value = {'success': False, 'error': 'gone', 'gone': True}
        notify_users(
            [self.user],
            'Hello',
            'World',
            data={'notification_type': 'test'},
            organization=self.org,
        )
        self.assertFalse(PushSubscription.objects.filter(pk=self.sub.pk).exists())
        self.assertEqual(Notification.objects.count(), 1)


class NotificationApiTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name='API Org')
        self.user = User.objects.create_user(
            phone_number='+15550000021',
            email='api@example.com',
            password='Pass1234!',
            user_type='central_admin',
            organization=self.org,
        )
        self.client.force_login(self.user)

    def test_subscribe_and_unread(self):
        response = self.client.post(
            reverse('notifications:subscribe'),
            data={
                'endpoint': 'https://push.example.com/abc',
                'keys': {'p256dh': 'x', 'auth': 'y'},
            },
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(PushSubscription.objects.filter(user=self.user).exists())

        Notification.objects.create(
            recipient=self.user,
            organization=self.org,
            title='T',
            body='B',
            notification_type='test',
        )
        count = self.client.get(reverse('notifications:unread_count'))
        self.assertEqual(count.json()['count'], 1)

        mark = self.client.post(reverse('notifications:mark_all_read'))
        self.assertEqual(mark.status_code, 200)
        self.assertEqual(
            Notification.objects.filter(recipient=self.user, is_read=False).count(),
            0,
        )

    def test_vapid_public_key(self):
        with self.settings(VAPID_PUBLIC_KEY='BPpublic'):
            response = self.client.get(reverse('notifications:vapid_public_key'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['publicKey'], 'BPpublic')


class TicketCreatedNotificationRowTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name='Signal Org')
        self.space = Space.objects.create(name='Space', org=self.org)
        self.reporter = User.objects.create_user(
            phone_number='+15550000031',
            email='rep@example.com',
            password='Pass1234!',
            user_type='supervisor',
            organization=self.org,
        )
        self.central = User.objects.create_user(
            phone_number='+15550000032',
            email='cen@example.com',
            password='Pass1234!',
            user_type='central_admin',
            organization=self.org,
        )

    @patch('notifications.services.webpush.send_web_push')
    def test_ticket_create_writes_inbox_row(self, mock_send):
        mock_send.return_value = {'success': True, 'error': None, 'gone': False}
        Ticket.objects.create(
            title='Leak',
            description='desc',
            reporter=self.reporter,
            org=self.org,
            space=self.space,
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.central,
                notification_type='ticket_created',
            ).exists()
        )
