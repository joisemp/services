/**
 * Web Push subscription manager (VAPID — no Firebase).
 */
const DEBUG_MODE = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
const VAPID_STORAGE_KEY = 'push_vapid_public_key';
const RESUBSCRIBE_KEY = 'push_needs_resubscribe';

function debugLog(...args) {
    if (DEBUG_MODE) console.log('[push]', ...args);
}
function debugError(...args) {
    console.error('[push]', ...args);
}

function getCsrfToken() {
    return (
        document.querySelector('meta[name="csrf-token"]')?.content ||
        document.cookie.split('; ').find((r) => r.startsWith('csrftoken='))?.split('=')[1] ||
        ''
    );
}

function urlBase64ToUint8Array(base64String) {
    const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
    const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
    const rawData = window.atob(base64);
    const outputArray = new Uint8Array(rawData.length);
    for (let i = 0; i < rawData.length; i += 1) {
        outputArray[i] = rawData.charCodeAt(i);
    }
    return outputArray;
}

function buffersEqual(a, b) {
    if (!a || !b || a.byteLength !== b.byteLength) return false;
    const x = new Uint8Array(a);
    const y = new Uint8Array(b);
    for (let i = 0; i < x.length; i += 1) {
        if (x[i] !== y[i]) return false;
    }
    return true;
}

async function fetchVapidPublicKey() {
    const response = await fetch('/notifications/api/vapid-public-key/');
    if (!response.ok) throw new Error('Failed to fetch VAPID public key');
    const data = await response.json();
    if (!data.publicKey) throw new Error('VAPID public key not configured');
    return data.publicKey;
}

async function registerSubscription(subscription) {
    const response = await fetch('/notifications/api/subscribe/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken(),
        },
        body: JSON.stringify(subscription.toJSON()),
    });
    if (!response.ok) {
        const text = await response.text();
        throw new Error(`Subscribe failed: ${text}`);
    }
    return response.json();
}

async function waitForServiceWorkerRegistration() {
    if (window.__pwaSwReady) {
        const fromPwa = await window.__pwaSwReady;
        if (fromPwa) return fromPwa;
    }
    if (!('serviceWorker' in navigator)) return null;
    return navigator.serviceWorker.ready;
}

function updatePushUi(state) {
    const btn = document.getElementById('enable-push-notifications');
    const hint = document.getElementById('push-notifications-hint');
    if (!btn) return;

    if (state === 'ready') {
        btn.hidden = true;
        if (hint) {
            hint.hidden = true;
            hint.textContent = '';
        }
        return;
    }

    btn.hidden = false;
    if (hint) {
        hint.hidden = false;
        if (state === 'denied') {
            hint.textContent = 'Notifications blocked in browser settings.';
        } else if (state === 'unsupported') {
            hint.textContent = 'Push not supported in this browser.';
        } else {
            hint.textContent = 'Enable browser push to get alerts when away from the app.';
        }
    }
}

async function ensurePushSubscription({ interactive = false } = {}) {
    if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) {
        debugLog('Push not supported');
        updatePushUi('unsupported');
        return null;
    }

    let permission = Notification.permission;
    if (permission === 'default') {
        // Browsers often ignore permission prompts without a user gesture.
        if (!interactive) {
            updatePushUi('needs-permission');
            return null;
        }
        permission = await Notification.requestPermission();
    }
    if (permission !== 'granted') {
        debugLog('Notification permission not granted');
        updatePushUi(permission === 'denied' ? 'denied' : 'needs-permission');
        return null;
    }

    const registration = await waitForServiceWorkerRegistration();
    if (!registration || !registration.pushManager) {
        debugError('No service worker registration for push');
        updatePushUi('needs-permission');
        return null;
    }

    const publicKey = await fetchVapidPublicKey();
    const appServerKey = urlBase64ToUint8Array(publicKey);

    let needsResubscribe = false;
    try {
        needsResubscribe = localStorage.getItem(RESUBSCRIBE_KEY) === '1';
        const storedKey = localStorage.getItem(VAPID_STORAGE_KEY);
        if (storedKey && storedKey !== publicKey) {
            needsResubscribe = true;
        }
    } catch {
        // ignore storage errors
    }

    let subscription = await registration.pushManager.getSubscription();

    if (subscription && needsResubscribe) {
        debugLog('Resubscribing after SW/VAPID migration');
        try {
            await subscription.unsubscribe();
        } catch {
            // ignore
        }
        subscription = null;
    }

    // If an old subscription exists under a different applicationServerKey, replace it.
    if (subscription) {
        try {
            const existingKey = subscription.options && subscription.options.applicationServerKey;
            if (existingKey && !buffersEqual(existingKey, appServerKey.buffer)) {
                debugLog('Existing subscription uses different VAPID key; replacing');
                await subscription.unsubscribe();
                subscription = null;
            }
        } catch {
            // options.applicationServerKey not available in every browser — rely on storage flag
        }
    }

    if (!subscription) {
        subscription = await registration.pushManager.subscribe({
            userVisibleOnly: true,
            applicationServerKey: appServerKey,
        });
        debugLog('Created push subscription');
    }

    await registerSubscription(subscription);
    try {
        localStorage.setItem(VAPID_STORAGE_KEY, publicKey);
        localStorage.removeItem(RESUBSCRIBE_KEY);
    } catch {
        // ignore
    }
    debugLog('Push subscription registered with backend');
    updatePushUi('ready');
    return subscription;
}

async function initializePush() {
    try {
        if (!('serviceWorker' in navigator)) return;
        await ensurePushSubscription({ interactive: false });
    } catch (error) {
        debugError('Push initialization failed:', error);
        updatePushUi('needs-permission');
    }
}

window.enablePushNotifications = async function enablePushNotifications() {
    try {
        const sub = await ensurePushSubscription({ interactive: true });
        return Boolean(sub);
    } catch (error) {
        debugError('Enable push failed:', error);
        updatePushUi('needs-permission');
        return false;
    }
};

function bindEnablePushButton() {
    const btn = document.getElementById('enable-push-notifications');
    if (!btn || btn.dataset.bound === '1') return;
    btn.dataset.bound = '1';
    btn.addEventListener('click', async (event) => {
        event.preventDefault();
        event.stopPropagation();
        btn.disabled = true;
        const ok = await window.enablePushNotifications();
        btn.disabled = false;
        if (!ok && Notification.permission === 'denied') {
            updatePushUi('denied');
        }
    });
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        bindEnablePushButton();
        window.addEventListener('load', () => {
            setTimeout(initializePush, 300);
        });
    });
} else {
    bindEnablePushButton();
    window.addEventListener('load', () => {
        setTimeout(initializePush, 300);
    });
}

window.addEventListener('focus', () => {
    ensurePushSubscription({ interactive: false }).catch(() => {});
});
