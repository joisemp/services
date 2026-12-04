"""
Ticket / work-task / site-visit notification event helpers.
"""
import logging

from django.conf import settings

from .webpush import collect_recipients, notify_users

logger = logging.getLogger(__name__)


def ticket_click_path(ticket):
    """Role-agnostic deep link; server redirects by authenticated user_type."""
    return f"/notifications/go/ticket/{ticket.slug}/"


def _ticket_image_url(ticket):
    if not hasattr(ticket, 'images'):
        return None
    try:
        first_image = ticket.images.first()
    except Exception:
        return None
    if not first_image or not first_image.image or not hasattr(first_image.image, 'url'):
        return None
    if getattr(settings, 'ENVIRONMENT', None) == 'development':
        site_url = getattr(settings, 'SITE_URL', 'http://localhost:7000')
        return f"{site_url}{first_image.image.url}"
    return first_image.image.url


def _base_ticket_data(ticket, notification_type, extra=None):
    data = {
        'ticket_id': str(ticket.id),
        'ticket_slug': ticket.slug,
        'priority': ticket.priority,
        'status': ticket.status,
        'notification_type': notification_type,
        'click_path': ticket_click_path(ticket),
    }
    if extra:
        data.update(extra)
    return data


def _org_central_admins(ticket):
    from core.models import User

    return list(
        User.objects.filter(
            user_type='central_admin',
            organization=ticket.org,
            is_active=True,
        )
    )


def _space_admins_for_ticket(ticket):
    from core.models import User

    if not getattr(ticket, 'space_id', None):
        return []
    return list(
        User.objects.filter(
            user_type='space_admin',
            organization=ticket.org,
            spaces=ticket.space,
            is_active=True,
        ).distinct()
    )


def recipients_for_ticket_created(ticket, exclude_user=None):
    users = _org_central_admins(ticket) + _space_admins_for_ticket(ticket)
    return collect_recipients(users, exclude_user=exclude_user)


def recipients_for_status_change(ticket, exclude_user=None):
    users = [ticket.assigned_to, ticket.reporter] + _org_central_admins(ticket)
    return collect_recipients(users, exclude_user=exclude_user)


def recipients_for_priority_change(ticket, exclude_user=None):
    users = [ticket.assigned_to] + _org_central_admins(ticket)
    return collect_recipients(users, exclude_user=exclude_user)


def _empty_result():
    return {'created': 0, 'success': 0, 'failure': 0, 'invalid_subscriptions': [], 'invalid_tokens': []}


def notify_ticket_created(ticket, exclude_user=None):
    """Notify org central admins and space admins for the ticket space."""
    recipients = recipients_for_ticket_created(ticket, exclude_user=exclude_user)
    if not recipients:
        logger.info('No recipients for ticket_created notification')
        return _empty_result()

    reporter_name = ticket.reporter.get_full_name() or ticket.reporter.phone_number or str(ticket.reporter)
    title = f'New Ticket: {ticket.title[:80]}'
    body = f'Priority: {ticket.get_priority_display()} | Reporter: {str(reporter_name)[:50]}'[:200]

    return notify_users(
        recipients,
        title,
        body,
        _base_ticket_data(ticket, 'ticket_created'),
        high_priority=ticket.priority in ['critical', 'high'],
        ttl_hours=48,
        image=_ticket_image_url(ticket),
        ticket=ticket,
        organization=ticket.org,
    )


def send_ticket_created_notification(ticket, users=None, exclude_user=None):
    """Backwards-compatible wrapper."""
    if users is not None:
        recipients = collect_recipients(users, exclude_user=exclude_user)
        if not recipients:
            logger.info('No recipients for ticket_created')
            return _empty_result()

        reporter_name = ticket.reporter.get_full_name() or ticket.reporter.phone_number or str(ticket.reporter)
        title = f'New Ticket: {ticket.title[:80]}'
        body = f'Priority: {ticket.get_priority_display()} | Reporter: {str(reporter_name)[:50]}'[:200]
        return notify_users(
            recipients,
            title,
            body,
            _base_ticket_data(ticket, 'ticket_created'),
            high_priority=ticket.priority in ['critical', 'high'],
            ttl_hours=48,
            image=_ticket_image_url(ticket),
            ticket=ticket,
            organization=ticket.org,
        )

    return notify_ticket_created(ticket, exclude_user=exclude_user)


def notify_ticket_assigned(ticket, exclude_user=None):
    recipients = collect_recipients([ticket.assigned_to], exclude_user=exclude_user)
    if not recipients:
        return _empty_result()

    title = f'Ticket assigned: {ticket.title[:70]}'
    body = f'Priority: {ticket.get_priority_display()} | Status: {ticket.get_status_display()}'[:200]
    return notify_users(
        recipients,
        title,
        body,
        _base_ticket_data(ticket, 'ticket_assigned'),
        high_priority=ticket.priority in ['critical', 'high'],
        ttl_hours=48,
        ticket=ticket,
        organization=ticket.org,
    )


def notify_ticket_status_changed(ticket, old_status_display, new_status_display, activity_type, exclude_user=None):
    recipients = recipients_for_status_change(ticket, exclude_user=exclude_user)
    if not recipients:
        return _empty_result()

    title = f'Ticket {activity_type.replace("_", " ")}: {ticket.title[:60]}'
    body = f'Status: {old_status_display} → {new_status_display}'[:200]
    return notify_users(
        recipients,
        title,
        body,
        _base_ticket_data(
            ticket,
            activity_type,
            extra={'old_status': old_status_display, 'new_status': new_status_display},
        ),
        high_priority=activity_type in ['escalated', 'reopened'] or ticket.priority in ['critical', 'high'],
        ttl_hours=48,
        ticket=ticket,
        organization=ticket.org,
    )


def notify_ticket_priority_changed(ticket, old_priority_display, new_priority_display, exclude_user=None):
    recipients = recipients_for_priority_change(ticket, exclude_user=exclude_user)
    if not recipients:
        return _empty_result()

    title = f'Priority updated: {ticket.title[:70]}'
    body = f'Priority: {old_priority_display} → {new_priority_display}'[:200]
    return notify_users(
        recipients,
        title,
        body,
        _base_ticket_data(
            ticket,
            'priority_changed',
            extra={'old_priority': old_priority_display, 'new_priority': new_priority_display},
        ),
        high_priority=ticket.priority in ['critical', 'high'],
        ttl_hours=48,
        ticket=ticket,
        organization=ticket.org,
    )


def notify_review_requested(ticket, reviewers, exclude_user=None):
    recipients = collect_recipients(reviewers, exclude_user=exclude_user)
    if not recipients:
        return _empty_result()

    title = f'Review requested: {ticket.title[:70]}'
    body = f'Please review ticket ({ticket.get_priority_display()})'[:200]
    return notify_users(
        recipients,
        title,
        body,
        _base_ticket_data(ticket, 'review_requested'),
        high_priority=False,
        ttl_hours=72,
        ticket=ticket,
        organization=ticket.org,
    )


def notify_work_task_assigned(work_task, exclude_user=None):
    recipients = collect_recipients([work_task.assigned_to], exclude_user=exclude_user)
    if not recipients:
        return _empty_result()

    ticket = work_task.ticket
    title = f'Work task: {work_task.title[:70]}'
    body = f'On ticket: {ticket.title[:80]}'[:200]
    return notify_users(
        recipients,
        title,
        body,
        _base_ticket_data(
            ticket,
            'work_task_assigned',
            extra={'work_task_slug': getattr(work_task, 'slug', '')},
        ),
        high_priority=False,
        ttl_hours=48,
        ticket=ticket,
        organization=ticket.org,
    )


def notify_work_task_completed(work_task, exclude_user=None):
    ticket = work_task.ticket
    recipients = collect_recipients(
        [ticket.assigned_to, ticket.reporter],
        exclude_user=exclude_user,
    )
    if not recipients:
        return _empty_result()

    title = f'Work task completed: {work_task.title[:60]}'
    body = f'On ticket: {ticket.title[:80]}'[:200]
    return notify_users(
        recipients,
        title,
        body,
        _base_ticket_data(
            ticket,
            'work_task_completed',
            extra={'work_task_slug': getattr(work_task, 'slug', '')},
        ),
        high_priority=False,
        ttl_hours=48,
        ticket=ticket,
        organization=ticket.org,
    )


def notify_site_visit_assigned(site_visit, exclude_user=None):
    recipients = collect_recipients([site_visit.assigned_to], exclude_user=exclude_user)
    if not recipients:
        return _empty_result()

    ticket = site_visit.ticket
    when = (
        site_visit.scheduled_date.strftime('%b %d, %Y %I:%M %p')
        if site_visit.scheduled_date
        else 'TBD'
    )
    title = f'Site visit: {site_visit.title[:70]}'
    body = f'Scheduled: {when} | Ticket: {ticket.title[:60]}'[:200]
    return notify_users(
        recipients,
        title,
        body,
        _base_ticket_data(
            ticket,
            'site_visit_assigned',
            extra={'site_visit_slug': getattr(site_visit, 'slug', '')},
        ),
        high_priority=False,
        ttl_hours=72,
        ticket=ticket,
        organization=ticket.org,
    )


def notify_site_visit_status(site_visit, activity_type, exclude_user=None):
    ticket = site_visit.ticket
    recipients = collect_recipients(
        [ticket.assigned_to, ticket.reporter],
        exclude_user=exclude_user,
    )
    if not recipients:
        return _empty_result()

    label = 'completed' if activity_type == 'site_visit_completed' else 'cancelled'
    title = f'Site visit {label}: {site_visit.title[:60]}'
    body = f'On ticket: {ticket.title[:80]}'[:200]
    return notify_users(
        recipients,
        title,
        body,
        _base_ticket_data(
            ticket,
            activity_type,
            extra={'site_visit_slug': getattr(site_visit, 'slug', '')},
        ),
        high_priority=False,
        ttl_hours=48,
        ticket=ticket,
        organization=ticket.org,
    )
