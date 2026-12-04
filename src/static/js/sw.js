/**
 * Combined PWA + Web Push service worker (no Firebase).
 */

const CACHE_VERSION = 'services-pwa-v3';
const OFFLINE_URL = '/offline/';
const PRECACHE_URLS = [OFFLINE_URL];

let notificationIcon = '/static/images/notification-icon.png';
let notificationBadge = '/static/images/notification-badge.png';

self.addEventListener('install', (event) => {
    event.waitUntil(
        (async () => {
            const cache = await caches.open(CACHE_VERSION);
            await cache.addAll(PRECACHE_URLS);
            await self.skipWaiting();
        })()
    );
});

self.addEventListener('activate', (event) => {
    event.waitUntil(
        (async () => {
            const keys = await caches.keys();
            await Promise.all(
                keys.filter((key) => key !== CACHE_VERSION).map((key) => caches.delete(key))
            );
            await self.clients.claim();
        })()
    );
});

self.addEventListener('fetch', (event) => {
    const { request } = event;
    if (request.method !== 'GET') return;

    const url = new URL(request.url);
    const isNavigation =
        request.mode === 'navigate' ||
        (request.headers.get('accept') || '').includes('text/html');

    if (isNavigation && url.origin === self.location.origin) {
        event.respondWith(
            (async () => {
                try {
                    return await fetch(request);
                } catch (error) {
                    const cache = await caches.open(CACHE_VERSION);
                    const offline = await cache.match(OFFLINE_URL);
                    if (offline) return offline;
                    return new Response('You are offline.', {
                        status: 503,
                        headers: { 'Content-Type': 'text/plain' },
                    });
                }
            })()
        );
    }
});

self.addEventListener('message', (event) => {
    if (!event.data) return;
    if (event.data.notificationIcon) {
        notificationIcon = event.data.notificationIcon;
    }
    if (event.data.notificationBadge) {
        notificationBadge = event.data.notificationBadge;
    }
});

self.addEventListener('push', (event) => {
    let payload = {};
    try {
        payload = event.data ? event.data.json() : {};
    } catch (error) {
        payload = { body: event.data ? event.data.text() : '' };
    }

    const title = payload.title || 'Services';
    const options = {
        body: payload.body || '',
        icon: payload.icon || notificationIcon,
        badge: notificationBadge,
        data: payload,
        tag: payload.notification_type && payload.ticket_slug
            ? `${payload.notification_type}:${payload.ticket_slug}`
            : payload.notification_id || undefined,
        renotify: true,
    };

    event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener('notificationclick', (event) => {
    event.notification.close();
    const data = event.notification.data || {};
    const clickPath =
        data.click_path ||
        (data.ticket_slug ? `/notifications/go/ticket/${data.ticket_slug}/` : '/notifications/');

    event.waitUntil(
        (async () => {
            const allClients = await clients.matchAll({ type: 'window', includeUncontrolled: true });
            for (const client of allClients) {
                if ('focus' in client) {
                    await client.focus();
                    if ('navigate' in client) {
                        await client.navigate(clickPath);
                        return;
                    }
                }
            }
            await clients.openWindow(clickPath);
        })()
    );
});
