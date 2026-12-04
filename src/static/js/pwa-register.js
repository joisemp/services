/**
 * Register the root PWA / Web Push service worker on every page shell.
 * One-shot migration unregisters leftover Firebase workers before /sw.js.
 * Exposes window.__pwaSwReady so push-manager waits for the correct worker.
 */
(function registerPwaServiceWorker() {
    let resolveReady;
    window.__pwaSwReady = new Promise((resolve) => {
        resolveReady = resolve;
    });

    if (!('serviceWorker' in navigator)) {
        resolveReady(null);
        return;
    }

    const SW_URL = '/sw.js';
    const MIGRATION_KEY = 'sw_push_migrated_v2';
    const RESUBSCRIBE_KEY = 'push_needs_resubscribe';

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
            return false;
        }

        let removedLegacy = false;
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
                removedLegacy = true;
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
            if (removedLegacy || !migrated) {
                localStorage.setItem(RESUBSCRIBE_KEY, '1');
            }
        } catch {
            // ignore
        }
        return removedLegacy || !migrated;
    }

    async function ensureRegistered() {
        await migrateLegacyWorkersIfNeeded().catch(() => false);
        const registration = await navigator.serviceWorker.register(SW_URL, { scope: '/' });
        const worker = registration.active || registration.waiting || registration.installing;
        if (worker) {
            worker.postMessage({
                notificationIcon: window.PWA_NOTIFICATION_ICON || '/static/images/notification-icon.png',
                notificationBadge: window.PWA_NOTIFICATION_BADGE || '/static/images/notification-badge.png',
            });
        }
        // Prefer an active worker before push subscribe
        if (!registration.active && worker) {
            await new Promise((resolve) => {
                worker.addEventListener('statechange', () => {
                    if (worker.state === 'activated' || worker.state === 'redundant') {
                        resolve();
                    }
                });
                // Fallback if already past installing
                if (worker.state === 'activated') resolve();
            });
        }
        await navigator.serviceWorker.ready;
        return registration;
    }

    window.addEventListener('load', () => {
        ensureRegistered()
            .then((registration) => resolveReady(registration))
            .catch((error) => {
                if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
                    console.warn('PWA service worker registration failed:', error);
                }
                resolveReady(null);
            });
    });
})();
