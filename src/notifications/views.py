import json

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.generic import ListView

from ticket_management.models import Ticket

from .models import Notification, PushSubscription


_ROLE_TICKET_DETAIL = {
    'central_admin': ('ticket_management:central_admin:ticket_detail', lambda slug: {'ticket_slug': slug}),
    'space_admin': ('ticket_management:space_admin:ticket_detail', lambda slug: {'ticket_slug': slug}),
    'supervisor': ('ticket_management:supervisor:ticket_detail', lambda slug: {'ticket_slug': slug}),
    'reviewer': ('ticket_management:reviewer:ticket_detail', lambda slug: {'ticket_slug': slug}),
    'transport_incharge': (
        'ticket_management:transport_incharge:ticket_detail',
        lambda slug: {'ticket_slug': slug},
    ),
}


class TicketNotificationRedirectView(LoginRequiredMixin, View):
    """Role-safe deep link for notification clicks."""

    def get(self, request, ticket_slug):
        ticket = get_object_or_404(Ticket, slug=ticket_slug)
        user = request.user

        if getattr(user, 'user_type', None) == 'maintainer':
            return redirect('ticket_management:maintainer:work_task_list')

        mapping = _ROLE_TICKET_DETAIL.get(getattr(user, 'user_type', None))
        if not mapping:
            return redirect('home')

        url_name, kwargs_builder = mapping
        try:
            return redirect(reverse(url_name, kwargs=kwargs_builder(ticket.slug)))
        except Exception as exc:
            raise Http404('Ticket detail unavailable for this role') from exc


class NotificationInboxView(LoginRequiredMixin, ListView):
    model = Notification
    template_name = 'notifications/inbox.html'
    context_object_name = 'notifications'
    paginate_by = 30

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user).select_related('ticket')


@method_decorator(ensure_csrf_cookie, name='dispatch')
class VapidPublicKeyView(LoginRequiredMixin, View):
    def get(self, request):
        return JsonResponse({
            'publicKey': getattr(settings, 'VAPID_PUBLIC_KEY', '') or '',
        })


class PushSubscribeView(LoginRequiredMixin, View):
    def post(self, request):
        try:
            data = json.loads(request.body.decode('utf-8'))
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)

        endpoint = data.get('endpoint')
        keys = data.get('keys') or {}
        p256dh = keys.get('p256dh')
        auth = keys.get('auth')

        if not endpoint or not p256dh or not auth:
            return JsonResponse({'error': 'endpoint and keys.p256dh/auth required'}, status=400)

        sub, created = PushSubscription.objects.update_or_create(
            endpoint=endpoint,
            defaults={
                'user': request.user,
                'p256dh': p256dh,
                'auth': auth,
                'user_agent': (request.META.get('HTTP_USER_AGENT') or '')[:512],
            },
        )
        return JsonResponse({'success': True, 'created': created, 'id': sub.pk})


class PushUnsubscribeView(LoginRequiredMixin, View):
    def post(self, request):
        try:
            data = json.loads(request.body.decode('utf-8'))
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)

        endpoint = data.get('endpoint')
        if not endpoint:
            return JsonResponse({'error': 'endpoint required'}, status=400)

        deleted, _ = PushSubscription.objects.filter(
            user=request.user,
            endpoint=endpoint,
        ).delete()
        return JsonResponse({'success': True, 'deleted': deleted})


class UnreadCountView(LoginRequiredMixin, View):
    def get(self, request):
        count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        if request.headers.get('HX-Request') == 'true' or request.GET.get('format') == 'html':
            label = str(count) if count else ''
            hidden = ' hidden' if not count else ''
            html = (
                f'<span id="notification-unread-badge" class="notif-badge"{hidden}>'
                f'{label}</span>'
            )
            return HttpResponse(html)
        return JsonResponse({'count': count})


class RecentNotificationsView(LoginRequiredMixin, View):
    def get(self, request):
        items = list(
            Notification.objects.filter(recipient=request.user)
            .order_by('-created_at')[:15]
        )
        if request.headers.get('HX-Request') == 'true' or request.GET.get('format') == 'html':
            html = render_to_string(
                'notifications/partials/dropdown_items.html',
                {'notifications': items},
                request=request,
            )
            return HttpResponse(html)

        return JsonResponse({
            'results': [
                {
                    'id': n.pk,
                    'title': n.title,
                    'body': n.body,
                    'notification_type': n.notification_type,
                    'click_path': n.click_path,
                    'is_read': n.is_read,
                    'created_at': n.created_at.isoformat(),
                }
                for n in items
            ]
        })


class MarkNotificationReadView(LoginRequiredMixin, View):
    def post(self, request, pk):
        updated = Notification.objects.filter(
            pk=pk,
            recipient=request.user,
            is_read=False,
        ).update(is_read=True)
        return JsonResponse({'success': True, 'updated': updated})


class MarkAllNotificationsReadView(LoginRequiredMixin, View):
    def post(self, request):
        updated = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).update(is_read=True)
        return JsonResponse({'success': True, 'updated': updated})
