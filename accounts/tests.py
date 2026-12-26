import base64
import re
from datetime import timedelta
from unittest.mock import patch

import pyotp
from django.core import mail
from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import EmailVerificationToken, PasswordResetToken, User, UserAuthLog
from accounts.utils import get_client_ip
from core.models import SiteConfig

PASSWORD = 'StrongPass123!'


def create_user(email='user@example.com', **kwargs):
    defaults = {
        'first_name': 'Test',
        'last_name': 'User',
        'is_email_verified': True,
    }
    defaults.update(kwargs)
    return User.objects.create_user(email=email, password=PASSWORD, **defaults)


class RegistrationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.config = SiteConfig.load()
        self.config.registration_enabled = True
        self.config.email_verification_enabled = False
        self.config.save()

    def test_registration_disabled(self):
        self.config.registration_enabled = False
        self.config.save()
        response = self.client.get(reverse('accounts:register'))
        self.assertContains(response, 'Registration is disabled')

    def test_registration_without_verification_signs_in_immediately(self):
        response = self.client.post(
            reverse('accounts:register'),
            {
                'email': 'new@example.com',
                'first_name': 'New',
                'last_name': 'Member',
                'password': PASSWORD,
                'password_confirm': PASSWORD,
            },
        )
        self.assertRedirects(response, reverse('accounts:login'))
        user = User.objects.get(email='new@example.com')
        self.assertTrue(user.is_email_verified)
        self.assertEqual(len(mail.outbox), 0)

    def test_registration_with_verification_sends_email_and_blocks_login(self):
        self.config.email_verification_enabled = True
        self.config.save()
        response = self.client.post(
            reverse('accounts:register'),
            {
                'email': 'verify@example.com',
                'first_name': 'Verify',
                'last_name': 'Member',
                'password': PASSWORD,
                'password_confirm': PASSWORD,
            },
        )
        self.assertRedirects(response, reverse('accounts:login'))
        user = User.objects.get(email='verify@example.com')
        self.assertFalse(user.is_email_verified)
        self.assertEqual(EmailVerificationToken.objects.filter(user=user).count(), 1)
        self.assertEqual(len(mail.outbox), 1)

        response = self.client.post(
            reverse('accounts:login'),
            {'email': 'verify@example.com', 'password': PASSWORD},
            follow=True,
        )
        self.assertContains(response, 'Confirm your email address first')

    def test_verification_token_confirms_account(self):
        user = create_user(is_email_verified=False)
        token = EmailVerificationToken.create_for(user)
        response = self.client.get(reverse('accounts:verify_email', args=[token.token]))
        self.assertRedirects(response, reverse('accounts:login'))
        user.refresh_from_db()
        self.assertTrue(user.is_email_verified)
        token.refresh_from_db()
        self.assertTrue(token.is_used)

    def test_invalid_verification_token(self):
        response = self.client.get(reverse('accounts:verify_email', args=['missing']), follow=True)
        self.assertContains(response, 'invalid or has expired')

    def test_resend_verification_creates_new_token(self):
        self.config.email_verification_enabled = True
        self.config.save()
        user = create_user(is_email_verified=False)
        response = self.client.post(reverse('accounts:resend_verification'), {'email': user.email}, follow=True)
        self.assertContains(response, 'a new link has been sent')
        self.assertEqual(EmailVerificationToken.objects.filter(user=user).count(), 1)

    def test_duplicate_email_rejected(self):
        create_user(email='dup@example.com')
        response = self.client.post(
            reverse('accounts:register'),
            {
                'email': 'DUP@example.com',
                'first_name': 'Dup',
                'last_name': 'User',
                'password': PASSWORD,
                'password_confirm': PASSWORD,
            },
        )
        self.assertContains(response, 'already registered')

    def test_password_mismatch_rejected(self):
        response = self.client.post(
            reverse('accounts:register'),
            {
                'email': 'mismatch@example.com',
                'first_name': 'Mis',
                'last_name': 'Match',
                'password': PASSWORD,
                'password_confirm': 'AnotherPass123!',
            },
        )
        self.assertContains(response, 'Passwords do not match')
        self.assertFalse(User.objects.filter(email='mismatch@example.com').exists())


class LoginTests(TestCase):
    def setUp(self):
        cache.clear()
        self.config = SiteConfig.load()
        self.config.email_verification_enabled = False
        self.config.two_factor_enabled = False
        self.config.save()
        self.user = create_user()

    def test_successful_login_records_auth_log(self):
        response = self.client.post(
            reverse('accounts:login'),
            {'email': self.user.email, 'password': PASSWORD},
        )
        self.assertRedirects(response, reverse('projects:overview'))
        self.assertEqual(UserAuthLog.objects.filter(user=self.user).count(), 1)
        self.assertIn('_auth_user_id', self.client.session)

    def test_invalid_credentials_are_rejected(self):
        response = self.client.post(
            reverse('accounts:login'),
            {'email': self.user.email, 'password': 'WrongPass123!'},
        )
        self.assertContains(response, 'Invalid email address or password')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_disabled_account_cannot_sign_in(self):
        self.user.is_active = False
        self.user.save(update_fields=['is_active'])
        response = self.client.post(
            reverse('accounts:login'),
            {'email': self.user.email, 'password': PASSWORD},
        )
        self.assertContains(response, 'account is disabled')

    def test_login_throttle(self):
        for _ in range(5):
            self.client.post(
                reverse('accounts:login'),
                {'email': self.user.email, 'password': 'WrongPass123!'},
            )
        response = self.client.post(
            reverse('accounts:login'),
            {'email': self.user.email, 'password': PASSWORD},
        )
        self.assertContains(response, 'Too many failed sign-in attempts')

    def test_logout(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('accounts:logout'))
        self.assertRedirects(response, reverse('accounts:login'))
        self.assertNotIn('_auth_user_id', self.client.session)


class TwoFactorTests(TestCase):
    def setUp(self):
        cache.clear()
        self.config = SiteConfig.load()
        self.config.two_factor_enabled = True
        self.config.email_verification_enabled = False
        self.config.save()
        self.user = create_user()

    def _enable_2fa(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('accounts:two_factor_setup'))
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        code = pyotp.TOTP(self.user.two_fa_secret).now()
        response = self.client.post(reverse('accounts:two_factor_setup'), {'verification_code': code})
        self.assertRedirects(response, reverse('accounts:two_factor_backup_codes'), fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_2fa_enabled)
        return pyotp.TOTP(self.user.two_fa_secret)

    def test_setup_disabled_globally_redirects(self):
        self.config.two_factor_enabled = False
        self.config.save()
        self.client.force_login(self.user)
        response = self.client.get(reverse('accounts:two_factor_setup'))
        self.assertRedirects(response, reverse('accounts:profile'))

    def test_setup_renders_svg_qr_code(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('accounts:two_factor_setup'))
        self.assertContains(response, 'data:image/svg+xml;base64,')
        match = re.search(rb'data:image/svg\+xml;base64,([A-Za-z0-9+/=]+)', response.content)
        self.assertIsNotNone(match)
        payload = base64.b64decode(match.group(1))
        self.assertIn(b'<svg', payload[:200])

    def test_enable_and_login_with_totp(self):
        totp = self._enable_2fa()
        self.client.logout()
        response = self.client.post(
            reverse('accounts:login'),
            {'email': self.user.email, 'password': PASSWORD},
        )
        self.assertRedirects(response, reverse('accounts:two_factor_verify'))
        response = self.client.post(reverse('accounts:two_factor_verify'), {'code': totp.now()})
        self.assertRedirects(response, reverse('projects:overview'))
        self.assertIn('_auth_user_id', self.client.session)

    def test_backup_code_is_single_use(self):
        self._enable_2fa()
        codes = list(self.client.session.get('backup_codes'))
        self.assertEqual(len(codes), 10)
        self.client.logout()
        self.client.post(reverse('accounts:login'), {'email': self.user.email, 'password': PASSWORD})
        self.user.refresh_from_db()
        self.assertEqual(len(self.user.backup_codes), 10)
        code = codes[0]
        response = self.client.post(reverse('accounts:two_factor_verify'), {'code': code})
        self.assertRedirects(response, reverse('projects:overview'))
        self.user.refresh_from_db()
        self.assertEqual(len(self.user.backup_codes), 9)
        self.client.logout()
        self.client.post(reverse('accounts:login'), {'email': self.user.email, 'password': PASSWORD})
        response = self.client.post(reverse('accounts:two_factor_verify'), {'code': code})
        self.assertContains(response, 'Invalid authentication code')

    def test_invalid_code_uses_attempt_budget(self):
        self._enable_2fa()
        self.client.logout()
        self.client.post(reverse('accounts:login'), {'email': self.user.email, 'password': PASSWORD})
        response = self.client.post(reverse('accounts:two_factor_verify'), {'code': '000000'})
        self.assertContains(response, '4 attempt(s) remaining')

    def test_failed_attempts_are_throttled_across_sessions(self):
        self._enable_2fa()
        self.client.logout()
        for _ in range(5):
            self.client.post(reverse('accounts:login'), {'email': self.user.email, 'password': PASSWORD})
            self.client.post(reverse('accounts:two_factor_verify'), {'code': '000000'})
        self.client.post(reverse('accounts:login'), {'email': self.user.email, 'password': PASSWORD})
        response = self.client.get(reverse('accounts:two_factor_verify'))
        self.assertRedirects(response, reverse('accounts:login'))

    def test_two_factor_skipped_when_globally_disabled(self):
        self._enable_2fa()
        self.config.two_factor_enabled = False
        self.config.save()
        self.client.logout()
        response = self.client.post(
            reverse('accounts:login'),
            {'email': self.user.email, 'password': PASSWORD},
        )
        self.assertRedirects(response, reverse('projects:overview'))

    def test_disable_requires_password(self):
        self._enable_2fa()
        response = self.client.post(reverse('accounts:two_factor_disable'), {'password': 'wrong'})
        self.assertContains(response, 'Password is incorrect')
        response = self.client.post(reverse('accounts:two_factor_disable'), {'password': PASSWORD})
        self.assertRedirects(response, reverse('accounts:profile'))
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_2fa_enabled)
        self.assertEqual(self.user.backup_codes, [])


class PasswordTests(TestCase):
    def setUp(self):
        cache.clear()
        self.config = SiteConfig.load()
        self.config.password_reset_enabled = True
        self.config.save()
        self.user = create_user()

    def test_forgot_password_sends_token(self):
        response = self.client.post(reverse('accounts:password_forgot'), {'email': self.user.email}, follow=True)
        self.assertContains(response, 'If the account exists')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(PasswordResetToken.objects.filter(user=self.user).count(), 1)

    def test_forgot_password_disabled(self):
        self.config.password_reset_enabled = False
        self.config.save()
        response = self.client.post(reverse('accounts:password_forgot'), {'email': self.user.email}, follow=True)
        self.assertContains(response, 'disabled for this installation')
        self.assertEqual(len(mail.outbox), 0)

    def test_reset_password(self):
        token = PasswordResetToken.create_for(self.user)
        response = self.client.post(
            reverse('accounts:password_reset', args=[token.token]),
            {'new_password': 'NewStrongPass456!', 'new_password_confirm': 'NewStrongPass456!'},
        )
        self.assertRedirects(response, reverse('accounts:login'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NewStrongPass456!'))
        token.refresh_from_db()
        self.assertTrue(token.is_used)

    def test_password_change_requires_current_password(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('accounts:password_change'),
            {
                'old_password': 'wrong',
                'new_password': 'NewStrongPass456!',
                'new_password_confirm': 'NewStrongPass456!',
            },
        )
        self.assertContains(response, 'Current password is incorrect')

    def test_expired_token_rejected(self):
        token = PasswordResetToken.create_for(self.user)
        PasswordResetToken.objects.filter(pk=token.pk).update(created_at=timezone.now() - timedelta(hours=25))
        response = self.client.get(reverse('accounts:password_reset', args=[token.token]), follow=True)
        self.assertContains(response, 'invalid or has expired')


class ProfileTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = create_user()

    def test_profile_requires_login(self):
        response = self.client.get(reverse('accounts:profile'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response['Location'])

    def test_update_profile(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('accounts:profile_update'),
            {'first_name': 'Updated', 'last_name': 'Name', 'bio': 'About'},
        )
        self.assertRedirects(response, reverse('accounts:profile'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, 'Updated Name')

    def test_delete_account(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('accounts:account_delete'),
            {'password': PASSWORD, 'confirmation': 'DELETE'},
        )
        self.assertRedirects(response, reverse('accounts:login'))
        self.assertFalse(User.objects.filter(email=self.user.email).exists())


class SecurityHeaderTests(TestCase):
    def test_security_headers_are_present(self):
        response = self.client.get(reverse('accounts:login'))
        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(response['X-Frame-Options'], 'DENY')
        self.assertEqual(response['Referrer-Policy'], 'same-origin')


class ClientIpTests(TestCase):
    def setUp(self):
        self.request = RequestFactory().get('/')
        self.request.META['REMOTE_ADDR'] = '192.0.2.10'
        self.request.META['HTTP_X_FORWARDED_FOR'] = '203.0.113.5, 192.0.2.10'

    def test_forwarded_for_is_ignored_by_default(self):
        with override_settings(TRUST_X_FORWARDED_FOR=False):
            self.assertEqual(get_client_ip(self.request), '192.0.2.10')

    def test_forwarded_for_is_used_when_enabled(self):
        with override_settings(TRUST_X_FORWARDED_FOR=True):
            self.assertEqual(get_client_ip(self.request), '203.0.113.5')


class EmailFlowThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.config = SiteConfig.load()
        self.config.registration_enabled = True
        self.config.email_verification_enabled = True
        self.config.password_reset_enabled = True
        self.config.save()

    def register_payload(self, email):
        return {
            'email': email,
            'first_name': 'Rate',
            'last_name': 'Limit',
            'password': PASSWORD,
            'password_confirm': PASSWORD,
        }

    def test_registration_attempts_are_throttled(self):
        with patch('accounts.views.auth.REGISTRATION_ATTEMPT_LIMIT', 1):
            first = self.client.post(reverse('accounts:register'), self.register_payload('first@example.com'))
            second = self.client.post(reverse('accounts:register'), self.register_payload('second@example.com'))
        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 429)
        self.assertTrue(User.objects.filter(email='first@example.com').exists())
        self.assertFalse(User.objects.filter(email='second@example.com').exists())

    def test_resend_verification_is_throttled_per_email(self):
        user = create_user(email='resend@example.com', is_email_verified=False)
        with patch('accounts.views.auth.RESEND_EMAIL_LIMIT', 1):
            self.client.post(reverse('accounts:resend_verification'), {'email': user.email})
            self.client.post(reverse('accounts:resend_verification'), {'email': user.email})
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(EmailVerificationToken.objects.filter(user=user).count(), 1)

    def test_password_forgot_is_throttled_per_email(self):
        user = create_user(email='forgot@example.com')
        with patch('accounts.views.auth.PASSWORD_RESET_EMAIL_LIMIT', 1):
            self.client.post(reverse('accounts:password_forgot'), {'email': user.email})
            self.client.post(reverse('accounts:password_forgot'), {'email': user.email})
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(PasswordResetToken.objects.filter(user=user).count(), 1)
