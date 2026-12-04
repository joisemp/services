from django.contrib.auth import authenticate, get_user_model
from django.test import TestCase
from django.urls import reverse

from core.forms import PhoneLoginForm
from core.models import Organization


User = get_user_model()


class PhoneLoginToggleTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name='Org One')
        self.other_organization = Organization.objects.create(name='Org Two')

        self.central_admin = User.objects.create_user(
            phone_number='+10000000001',
            email='admin@example.com',
            password='AdminPass123!',
            user_type='central_admin',
            organization=self.organization,
            first_name='Central',
            last_name='Admin',
        )

        self.general_user = User.objects.create_user(
            phone_number='+10000000002',
            user_type='general_user',
            organization=self.organization,
            first_name='General',
            last_name='User',
        )

        self.other_org_general_user = User.objects.create_user(
            phone_number='+10000000003',
            user_type='general_user',
            organization=self.other_organization,
            first_name='Other',
            last_name='Org',
        )

    def test_general_user_phone_login_allowed_by_default(self):
        self.assertTrue(self.general_user.allow_phone_login)

    def test_phone_login_form_rejects_disabled_general_user(self):
        self.general_user.allow_phone_login = False
        self.general_user.save(update_fields=['allow_phone_login'])

        form = PhoneLoginForm(data={'phone_number': self.general_user.phone_number})

        self.assertFalse(form.is_valid())
        self.assertIn('Phone login is not available for this user.', form.errors['phone_number'])

    def test_phone_auth_backend_rejects_disabled_general_user(self):
        self.general_user.allow_phone_login = False
        self.general_user.save(update_fields=['allow_phone_login'])

        authenticated = authenticate(phone_number=self.general_user.phone_number)
        self.assertIsNone(authenticated)

    def test_phone_auth_backend_allows_enabled_non_central_admin_user(self):
        maintainer = User.objects.create_user(
            phone_number='+10000000006',
            email='maintainer-two@example.com',
            password='MaintainerPass123!',
            user_type='maintainer',
            organization=self.organization,
            first_name='Enabled',
            last_name='Maintainer',
        )

        authenticated = authenticate(phone_number=maintainer.phone_number)
        self.assertIsNotNone(authenticated)
        self.assertEqual(authenticated.id, maintainer.id)

    def test_admin_users_have_phone_login_disabled_on_save(self):
        self.assertFalse(self.central_admin.allow_phone_login)

        space_admin = User.objects.create_user(
            phone_number='+10000000007',
            email='space-admin@example.com',
            password='SpacePass123!',
            user_type='space_admin',
            organization=self.organization,
            first_name='Space',
            last_name='Admin',
            allow_phone_login=True,
        )
        self.assertFalse(space_admin.allow_phone_login)

    def test_phone_login_form_rejects_central_admin_even_if_enabled(self):
        User.objects.filter(pk=self.central_admin.pk).update(allow_phone_login=True)
        self.central_admin.refresh_from_db()
        self.assertTrue(self.central_admin.allow_phone_login)

        form = PhoneLoginForm(data={'phone_number': self.central_admin.phone_number})
        self.assertFalse(form.is_valid())
        self.assertIn('Phone login is not available for this user.', form.errors['phone_number'])

    def test_phone_login_form_rejects_space_admin_even_if_enabled(self):
        space_admin = User.objects.create_user(
            phone_number='+10000000008',
            email='space-admin-two@example.com',
            password='SpacePass123!',
            user_type='space_admin',
            organization=self.organization,
            first_name='Space',
            last_name='Two',
        )
        User.objects.filter(pk=space_admin.pk).update(allow_phone_login=True)

        form = PhoneLoginForm(data={'phone_number': space_admin.phone_number})
        self.assertFalse(form.is_valid())
        self.assertIn('Phone login is not available for this user.', form.errors['phone_number'])

    def test_phone_auth_backend_rejects_space_admin_even_if_enabled(self):
        space_admin = User.objects.create_user(
            phone_number='+10000000009',
            email='space-admin-three@example.com',
            password='SpacePass123!',
            user_type='space_admin',
            organization=self.organization,
            first_name='Space',
            last_name='Three',
        )
        User.objects.filter(pk=space_admin.pk).update(allow_phone_login=True)

        authenticated = authenticate(phone_number=space_admin.phone_number)
        self.assertIsNone(authenticated)

    def test_central_admin_can_toggle_phone_login_for_same_org_general_user(self):
        self.client.force_login(self.central_admin)

        response = self.client.post(
            reverse('core:toggle_phone_login'),
            {'user_id': self.general_user.id},
        )

        self.assertEqual(response.status_code, 200)
        self.general_user.refresh_from_db()
        self.assertFalse(self.general_user.allow_phone_login)
        self.assertEqual(response.json().get('allow_phone_login'), False)

    def test_toggle_phone_login_blocks_cross_org_user(self):
        self.client.force_login(self.central_admin)

        response = self.client.post(
            reverse('core:toggle_phone_login'),
            {'user_id': self.other_org_general_user.id},
        )

        self.assertEqual(response.status_code, 403)
        self.other_org_general_user.refresh_from_db()
        self.assertTrue(self.other_org_general_user.allow_phone_login)

    def test_toggle_phone_login_allows_maintainer(self):
        non_general_user = User.objects.create_user(
            phone_number='+10000000004',
            email='maintainer@example.com',
            password='MaintainerPass123!',
            user_type='maintainer',
            organization=self.organization,
            first_name='Role',
            last_name='User',
        )

        self.client.force_login(self.central_admin)
        response = self.client.post(
            reverse('core:toggle_phone_login'),
            {'user_id': non_general_user.id},
        )

        self.assertEqual(response.status_code, 200)
        non_general_user.refresh_from_db()
        self.assertFalse(non_general_user.allow_phone_login)

    def test_toggle_phone_login_rejects_central_admin(self):
        another_admin = User.objects.create_user(
            phone_number='+10000000005',
            email='another-admin@example.com',
            password='AdminPass123!',
            user_type='central_admin',
            organization=self.organization,
            first_name='Another',
            last_name='Admin',
        )
        self.assertFalse(another_admin.allow_phone_login)

        self.client.force_login(self.central_admin)
        response = self.client.post(
            reverse('core:toggle_phone_login'),
            {'user_id': another_admin.id},
        )

        self.assertEqual(response.status_code, 400)
        another_admin.refresh_from_db()
        self.assertFalse(another_admin.allow_phone_login)

    def test_toggle_phone_login_rejects_space_admin(self):
        space_admin = User.objects.create_user(
            phone_number='+10000000010',
            email='space-admin-toggle@example.com',
            password='SpacePass123!',
            user_type='space_admin',
            organization=self.organization,
            first_name='Space',
            last_name='Toggle',
        )

        self.client.force_login(self.central_admin)
        response = self.client.post(
            reverse('core:toggle_phone_login'),
            {'user_id': space_admin.id},
        )

        self.assertEqual(response.status_code, 400)
        space_admin.refresh_from_db()
        self.assertFalse(space_admin.allow_phone_login)
