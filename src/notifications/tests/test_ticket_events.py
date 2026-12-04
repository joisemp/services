"""
Tests for ticket lifecycle notification helpers and signal wiring.
"""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from core.models import Organization, Space
from notifications.models import Notification
from notifications.services.ticket_events import (
    notify_ticket_created,
    notify_ticket_assigned,
    ticket_click_path,
)
from ticket_management.models import Ticket, WorkTask, SiteVisit

User = get_user_model()


class TicketEventNotificationTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name='Notify Org')
        self.space = Space.objects.create(name='Notify Space', org=self.org)

        self.reporter = User.objects.create_user(
            phone_number='+17770000001',
            email='reporter@example.com',
            password='Pass1234!',
            user_type='supervisor',
            organization=self.org,
            first_name='Rep',
            last_name='Orter',
        )
        self.central = User.objects.create_user(
            phone_number='+17770000002',
            email='central@example.com',
            password='Pass1234!',
            user_type='central_admin',
            organization=self.org,
            first_name='Cen',
            last_name='Tral',
        )
        self.space_admin = User.objects.create_user(
            phone_number='+17770000003',
            email='spaceadmin@example.com',
            password='Pass1234!',
            user_type='space_admin',
            organization=self.org,
            first_name='Space',
            last_name='Admin',
        )
        self.space_admin.spaces.add(self.space)
        self.assignee = User.objects.create_user(
            phone_number='+17770000004',
            email='assignee@example.com',
            password='Pass1234!',
            user_type='supervisor',
            organization=self.org,
            first_name='As',
            last_name='Signee',
        )

        with patch('ticket_management.signals.notify_ticket_created'):
            self.ticket = Ticket.objects.create(
                title='Leaky faucet',
                description='Water everywhere',
                reporter=self.reporter,
                org=self.org,
                space=self.space,
                status='open',
                priority='high',
            )

    @patch('notifications.services.ticket_events.notify_users')
    def test_notify_ticket_created_recipients(self, mock_notify):
        mock_notify.return_value = {'created': 2, 'success': 0, 'failure': 0, 'invalid_subscriptions': []}
        notify_ticket_created(self.ticket, exclude_user=self.reporter)
        recipients = mock_notify.call_args[0][0]
        recipient_ids = {u.pk for u in recipients}
        self.assertEqual(recipient_ids, {self.central.pk, self.space_admin.pk})
        data = mock_notify.call_args[0][3]
        self.assertEqual(data['click_path'], ticket_click_path(self.ticket))
        self.assertEqual(mock_notify.call_args.kwargs.get('ticket'), self.ticket)

    @patch('notifications.services.ticket_events.notify_users')
    def test_notify_ticket_assigned(self, mock_notify):
        mock_notify.return_value = {'created': 1, 'success': 0, 'failure': 0, 'invalid_subscriptions': []}
        self.ticket.assigned_to = self.assignee
        notify_ticket_assigned(self.ticket, exclude_user=self.central)
        recipients = mock_notify.call_args[0][0]
        self.assertEqual([u.pk for u in recipients], [self.assignee.pk])


class TicketSignalNotificationTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name='Signal Org')
        self.space = Space.objects.create(name='Signal Space', org=self.org)
        self.reporter = User.objects.create_user(
            phone_number='+18880000001',
            email='sig-reporter@example.com',
            password='Pass1234!',
            user_type='supervisor',
            organization=self.org,
        )
        self.central = User.objects.create_user(
            phone_number='+18880000002',
            email='sig-central@example.com',
            password='Pass1234!',
            user_type='central_admin',
            organization=self.org,
        )
        self.assignee = User.objects.create_user(
            phone_number='+18880000003',
            email='sig-assignee@example.com',
            password='Pass1234!',
            user_type='supervisor',
            organization=self.org,
        )
        self.maintainer = User.objects.create_user(
            phone_number='+18880000005',
            email='sig-maintainer@example.com',
            password='Pass1234!',
            user_type='maintainer',
            organization=self.org,
        )

    @patch('notifications.services.webpush.send_web_push')
    def test_ticket_create_creates_inbox_rows(self, mock_send):
        mock_send.return_value = {'success': True, 'error': None, 'gone': False}
        Ticket.objects.create(
            title='Signal create',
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

    @patch('ticket_management.signals.notify_ticket_assigned')
    @patch('ticket_management.signals.notify_ticket_created')
    def test_ticket_assign_signal(self, mock_created, mock_assigned):
        ticket = Ticket.objects.create(
            title='Signal assign',
            description='desc',
            reporter=self.reporter,
            org=self.org,
        )
        ticket.assigned_to = self.assignee
        ticket.assigned_by = self.central
        ticket.save()
        mock_assigned.assert_called_once()

    @patch('ticket_management.signals.notify_work_task_assigned')
    @patch('ticket_management.signals.notify_ticket_created')
    def test_work_task_create_signal(self, mock_created, mock_task):
        ticket = Ticket.objects.create(
            title='Signal work',
            description='desc',
            reporter=self.reporter,
            org=self.org,
        )
        WorkTask.objects.create(
            ticket=ticket,
            title='Do thing',
            description='details',
            assigned_to=self.maintainer,
        )
        mock_task.assert_called_once()

    @patch('ticket_management.signals.notify_site_visit_assigned')
    @patch('ticket_management.signals.notify_ticket_created')
    def test_site_visit_create_signal(self, mock_created, mock_visit):
        ticket = Ticket.objects.create(
            title='Signal visit',
            description='desc',
            reporter=self.reporter,
            org=self.org,
        )
        SiteVisit.objects.create(
            ticket=ticket,
            title='Visit',
            description='Look around',
            created_by=self.assignee,
            assigned_to=self.maintainer,
            scheduled_date=timezone.now() + timedelta(days=1),
        )
        mock_visit.assert_called_once()
