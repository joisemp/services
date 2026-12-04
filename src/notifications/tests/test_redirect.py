"""
Tests for role-aware notification click redirect.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.models import Organization, Space
from ticket_management.models import Ticket

User = get_user_model()


class TicketNotificationRedirectTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name='Redirect Org')
        self.space = Space.objects.create(name='Redirect Space', org=self.org)
        self.central = User.objects.create_user(
            phone_number='+19990000001',
            email='redir-central@example.com',
            password='Pass1234!',
            user_type='central_admin',
            organization=self.org,
        )
        self.space_admin = User.objects.create_user(
            phone_number='+19990000002',
            email='redir-space@example.com',
            password='Pass1234!',
            user_type='space_admin',
            organization=self.org,
        )
        self.space_admin.spaces.add(self.space)
        self.supervisor = User.objects.create_user(
            phone_number='+19990000003',
            email='redir-super@example.com',
            password='Pass1234!',
            user_type='supervisor',
            organization=self.org,
        )
        self.maintainer = User.objects.create_user(
            phone_number='+19990000004',
            email='redir-maint@example.com',
            password='Pass1234!',
            user_type='maintainer',
            organization=self.org,
        )
        self.ticket = Ticket.objects.create(
            title='Redirect ticket',
            description='desc',
            reporter=self.supervisor,
            org=self.org,
            space=self.space,
        )

    def test_requires_login(self):
        url = reverse('notifications:ticket_redirect', kwargs={'ticket_slug': self.ticket.slug})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login', response.url)

    def test_central_admin_redirect(self):
        self.client.force_login(self.central)
        url = reverse('notifications:ticket_redirect', kwargs={'ticket_slug': self.ticket.slug})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse('ticket_management:central_admin:ticket_detail', kwargs={'ticket_slug': self.ticket.slug}),
        )

    def test_maintainer_redirects_to_task_list(self):
        self.client.force_login(self.maintainer)
        url = reverse('notifications:ticket_redirect', kwargs={'ticket_slug': self.ticket.slug})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('ticket_management:maintainer:work_task_list'))
