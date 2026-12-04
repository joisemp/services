/**
 * Web Push subscription manager (VAPID — no Firebase).
 */
const DEBUG_MODE = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';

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

async function ensurePushSubscription() {
    if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) {
        debugLog('Push not supported');
        return null;
    }

    let permission = Notification.permission;
    if (permission === 'default') {
        permission = await Notification.requestPermission();
    }
    if (permission !== 'granted') {
        debugLog('Notification permission not granted');
        return null;
    }

    const registration = await navigator.serviceWorker.ready;
    let subscription = await registration.pushManager.getSubscription();

    if (!subscription) {
        const publicKey = await fetchVapidPublicKey();
        subscription = await registration.pushManager.subscribe({
            userVisibleOnly: true,
            applicationServerKey: urlBase64ToUint8Array(publicKey),
        });
        debugLog('Created push subscription');
    }

    await registerSubscription(subscription);
    debugLog('Push subscription registered with backend');
    return subscription;
}

async function initializePush() {
    try {
        // Wait for SW from pwa-register.js
        if (!('serviceWorker' in navigator)) return;
        await navigator.serviceWorker.ready;
        await ensurePushSubscription();
    } catch (error) {
        debugError('Push initialization failed:', error);
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        window.addEventListener('load', () => {
            setTimeout(initializePush, 500);
        });
    });
} else {
    window.addEventListener('load', () => {
        setTimeout(initializePush, 500);
    });
}

window.addEventListener('focus', () => {
    ensurePushSubscription().catch(() => {});
});
