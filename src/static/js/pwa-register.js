/**
 * Register the root PWA / Web Push service worker on every page shell.
 * One-shot migration unregisters leftover Firebase workers before /sw.js.
 */
(function registerPwaServiceWorker() {
    if (!('serviceWorker' in navigator)) {
        return;
    }

    const SW_URL = '/sw.js';
    const MIGRATION_KEY = 'sw_push_migrated_v2';

    function isCurrentSw(scriptURL) {
        try {
            const url = new URL(scriptURL, window.location.origin);
            return url.origin === window.location.origin && url.pathname === SW_URL;
        } catch {
            return false;
        }
    }

    async function migrateLegacyWorkersIfNeeded() {
        let migrated = false;
        try {
            migrated = localStorage.getItem(MIGRATION_KEY) === '1';
        } catch {
            // private mode / blocked storage — still try cleanup below
        }

        const registrations = await navigator.serviceWorker.getRegistrations();
        const hasLegacy = registrations.some((reg) => {
            const scriptURL = reg.active?.scriptURL || reg.waiting?.scriptURL || reg.installing?.scriptURL || '';
            return scriptURL.includes('firebase-messaging-sw') || !isCurrentSw(scriptURL);
        });

        if (migrated && !hasLegacy) {
            return;
        }

        await Promise.all(
            registrations.map(async (registration) => {
                const scriptURL =
                    registration.active?.scriptURL ||
                    registration.waiting?.scriptURL ||
                    registration.installing?.scriptURL ||
                    '';
                if (scriptURL && isCurrentSw(scriptURL)) {
                    return;
                }
                try {
                    const subscription = await registration.pushManager?.getSubscription?.();
                    if (subscription) {
                        await subscription.unsubscribe();
                    }
                } catch {
                    // ignore push unsubscribe errors
                }
                try {
                    await registration.unregister();
                } catch {
                    // ignore unregister errors
                }
            })
        );

        try {
            localStorage.setItem(MIGRATION_KEY, '1');
        } catch {
            // ignore
        }
    }

    window.addEventListener('load', () => {
        migrateLegacyWorkersIfNeeded()
            .catch(() => {})
            .finally(() => {
                navigator.serviceWorker
                    .register(SW_URL, { scope: '/' })
                    .then((registration) => {
                        const worker = registration.active || registration.waiting || registration.installing;
                        if (worker) {
                            worker.postMessage({
                                notificationIcon:
                                    window.PWA_NOTIFICATION_ICON || '/static/images/notification-icon.png',
                                notificationBadge:
                                    window.PWA_NOTIFICATION_BADGE || '/static/images/notification-badge.png',
                            });
                        }
                    })
                    .catch((error) => {
                        if (
                            window.location.hostname === 'localhost' ||
                            window.location.hostname === '127.0.0.1'
                        ) {
                            console.warn('PWA service worker registration failed:', error);
                        }
                    });
            });
    });
})();
