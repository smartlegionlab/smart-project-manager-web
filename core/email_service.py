import logging
from typing import Any, Dict, List, Optional, Union

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags

logger = logging.getLogger(__name__)


class EmailService:
    def send_simple(
        self,
        subject: str,
        message: str,
        to: List[str],
        from_email: Optional[str] = None,
        is_html: bool = False,
    ) -> bool:
        try:
            send_mail(
                subject=subject,
                message=strip_tags(message) if is_html else message,
                from_email=from_email or settings.DEFAULT_FROM_EMAIL,
                recipient_list=to,
                fail_silently=False,
                html_message=message if is_html else None,
            )
            logger.info('Email sent to %s', to)
            return True
        except Exception:
            logger.exception('Failed to send email to %s', to)
            return False

    def send_template(
        self,
        subject: str,
        template: str,
        context: Dict[str, Any],
        to: List[str],
        from_email: Optional[str] = None,
    ) -> bool:
        try:
            html_body = render_to_string(template, context)
            return self.send_simple(
                subject=subject,
                message=html_body,
                to=to,
                from_email=from_email,
                is_html=True,
            )
        except Exception:
            logger.exception('Failed to render email template %s', template)
            return False


class Email:
    @staticmethod
    def send(subject: str, message: str, to: Union[str, List[str]], is_html: bool = False) -> bool:
        recipients = [to] if isinstance(to, str) else to
        return EmailService().send_simple(subject, message, recipients, is_html=is_html)

    @staticmethod
    def template(template_path: str, context: Dict, to: Union[str, List[str]], subject: str = None) -> bool:
        recipients = [to] if isinstance(to, str) else to
        if not subject:
            subject = context.get('subject', 'Notification')
        return EmailService().send_template(subject, template_path, context, recipients)

    @staticmethod
    def verification(to: str, url: str, username: str, site_name: str) -> bool:
        return Email.template(
            'emails/verification.html',
            {'username': username, 'verification_url': url, 'site_name': site_name},
            to,
            subject='Confirm your email address',
        )

    @staticmethod
    def reset_password(to: str, url: str, username: str, site_name: str) -> bool:
        return Email.template(
            'emails/password_reset.html',
            {'username': username, 'reset_url': url, 'site_name': site_name},
            to,
            subject='Reset your password',
        )

    @staticmethod
    def notification(to: str, title: str, message: str, site_name: str, action_url: str = None) -> bool:
        return Email.template(
            'emails/notification.html',
            {
                'title': title,
                'message': message,
                'action_url': action_url,
                'action_text': 'Open' if action_url else None,
                'site_name': site_name,
            },
            to,
            subject=title,
        )
