"""
In-app notification creation + Web Push delivery (pywebpush / VAPID).
"""
import json
import logging

from django.conf import settings

logger = logging.getLogger(__name__)


def collect_recipients(users, *, exclude_user=None):
    """Return deduplicated active users (no push-subscription requirement)."""
    exclude_id = getattr(exclude_user, 'pk', None) if exclude_user else None
    seen = set()
    result = []

    for user in users or []:
        if user is None:
            continue
        user_id = getattr(user, 'pk', None)
        if user_id is None or user_id in seen:
            continue
        if exclude_id is not None and user_id == exclude_id:
            continue
        if not getattr(user, 'is_active', False):
            continue
        seen.add(user_id)
        result.append(user)

    return result


def _vapid_claims():
    email = getattr(settings, 'VAPID_ADMIN_EMAIL', '') or 'mailto:admin@example.com'
    if not email.startswith('mailto:'):
        email = f'mailto:{email}'
    return {'sub': email}


def _webpush_configured():
    return bool(
        getattr(settings, 'VAPID_PUBLIC_KEY', '')
        and getattr(settings, 'VAPID_PRIVATE_KEY', '')
    )


def send_web_push(subscription, payload: dict):
    """
    Send a Web Push message to one subscription.

    Returns:
        dict: {'success': bool, 'error': str|None, 'gone': bool}
    """
    if not _webpush_configured():
        return {'success': False, 'error': 'VAPID not configured', 'gone': False}

    try:
        from pywebpush import WebPushException, webpush
    except ImportError:
        logger.error('pywebpush is not installed')
        return {'success': False, 'error': 'pywebpush not installed', 'gone': False}

    try:
        webpush(
            subscription_info=subscription.as_webpush_info(),
            data=json.dumps(payload),
            vapid_private_key=settings.VAPID_PRIVATE_KEY,
            vapid_claims=_vapid_claims(),
            ttl=24 * 3600,
        )
        return {'success': True, 'error': None, 'gone': False}
    except WebPushException as exc:
        status = getattr(getattr(exc, 'response', None), 'status_code', None)
        gone = status in (404, 410)
        logger.warning(
            'Web Push failed for subscription %s: %s (status=%s)',
            subscription.pk,
            exc,
            status,
        )
        return {'success': False, 'error': str(exc), 'gone': gone}
    except Exception as exc:
        logger.error('Web Push unexpected error: %s', exc)
        return {'success': False, 'error': str(exc), 'gone': False}


def notify_users(
    users,
    title,
    body,
    data=None,
    high_priority=False,
    ttl_hours=24,
    icon=None,
    image=None,
    ticket=None,
    organization=None,
):
    """
    Create in-app Notification rows and send Web Push to each recipient's devices.

    Returns:
        dict with created/success/failure/invalid_subscriptions counts
    """
    from notifications.models import Notification, PushSubscription

    recipients = collect_recipients(users)
    data = dict(data or {})
    notification_type = data.get('notification_type') or 'general'
    click_path = data.get('click_path') or ''

    if organization is None and ticket is not None:
        organization = getattr(ticket, 'org', None)

    if not recipients:
        logger.info('No recipients for notification; skipping')
        return {
            'created': 0,
            'success': 0,
            'failure': 0,
            'invalid_subscriptions': [],
        }

    created = 0
    push_success = 0
    push_failure = 0
    invalid_ids = []

    for user in recipients:
        notification = Notification.objects.create(
            recipient=user,
            organization=organization,
            title=title[:200],
            body=(body or '')[:500],
            notification_type=notification_type[:64],
            click_path=click_path[:500],
            ticket=ticket,
        )
        created += 1

        payload = {
            'title': title,
            'body': body or '',
            'click_path': click_path,
            'notification_id': str(notification.pk),
            'notification_type': notification_type,
            'ticket_slug': data.get('ticket_slug', ''),
            'icon': icon or getattr(settings, 'NOTIFICATION_ICON_URL', ''),
        }
        if image:
            payload['image'] = image

        subscriptions = list(PushSubscription.objects.filter(user=user))
        for sub in subscriptions:
            result = send_web_push(sub, payload)
            if result['success']:
                push_success += 1
            else:
                push_failure += 1
                if result.get('gone'):
                    invalid_ids.append(sub.pk)

    if invalid_ids:
        deleted, _ = PushSubscription.objects.filter(pk__in=invalid_ids).delete()
        logger.info('Removed %s dead push subscriptions', deleted)

    return {
        'created': created,
        'success': push_success,
        'failure': push_failure,
        'invalid_subscriptions': invalid_ids,
        # Compat keys for older tests expecting FCM-shaped results
        'invalid_tokens': [],
    }
