/**
 * Register the root PWA / Web Push service worker on every page shell.
 */
(function registerPwaServiceWorker() {
    if (!('serviceWorker' in navigator)) {
        return;
    }

    const SW_URL = '/sw.js';

    window.addEventListener('load', () => {
        navigator.serviceWorker.register(SW_URL, { scope: '/' }).then((registration) => {
            const worker = registration.active || registration.waiting || registration.installing;
            if (worker) {
                worker.postMessage({
                    notificationIcon: window.PWA_NOTIFICATION_ICON || '/static/images/notification-icon.png',
                    notificationBadge: window.PWA_NOTIFICATION_BADGE || '/static/images/notification-badge.png',
                });
            }
        }).catch((error) => {
            if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
                console.warn('PWA service worker registration failed:', error);
            }
        });
    });
})();
