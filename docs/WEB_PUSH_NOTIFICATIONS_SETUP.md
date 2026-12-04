# In-app + Web Push Notifications Setup

This app delivers notifications with **VAPID Web Push + in-app inbox only** (no Firebase/FCM):

1. **In-app inbox** — Postgres `notifications.Notification` rows + navbar bell
2. **Browser Web Push** — `VAPID_*` env vars + `pywebpush` + `/sw.js`

Only `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, and `VAPID_ADMIN_EMAIL` are required for push. Works on Railway (Gunicorn/Uvicorn + Postgres only; no Redis/Celery).

## 1. Generate VAPID keys

```bash
npx --yes web-push generate-vapid-keys
```

Or in Python (after `pip install pywebpush`):

```bash
python -c "from py_vapid import Vapid01; from py_vapid.utils import b64urlencode; v=Vapid01(); v.generate_keys(); print('PUBLIC', b64urlencode(v.public_key.public_bytes_raw() if hasattr(v.public_key,'public_bytes_raw') else v.public_key.to_string())); print(v)"
```

Simplest reliable option:

```bash
docker compose exec api python -c "from pywebpush import webpush; import secrets,base64; print('Use npx web-push generate-vapid-keys')"
```

Recommended:

```bash
npx --yes web-push generate-vapid-keys
```

Copy the **Public Key** and **Private Key**.

## 2. Configure environment

Add to `.env` (and Railway variables):

```env
VAPID_PUBLIC_KEY=BPxxxxxxxx...
VAPID_PRIVATE_KEY=xxxxxxxx...
VAPID_ADMIN_EMAIL=mailto:you@example.com
```

Recreate the API container so Compose reloads env:

```bash
docker compose up -d --force-recreate api
```

On Railway, set the same three variables on the service, then redeploy.

## 3. Migrate

```bash
python manage.py migrate notifications
```

## 4. Browser setup

1. Hard reload the app — first visit after the VAPID rollout auto-unregisters leftover Firebase service workers (`pwa-register.js`); clear site data only if notification permission was denied or an installed PWA stays stuck
2. Open the bell menu and tap **Enable browser push** if shown (browsers often block auto permission prompts), then Allow
3. Confirm `POST /notifications/api/subscribe/` succeeds in Network tab — without a `PushSubscription` row for that user, inbox still works but push will not
4. Create/assign a ticket — recipients get an inbox row; subscribed devices get a Web Push

## 5. Architecture

| Piece | Path |
|-------|------|
| Models | `notifications.Notification`, `notifications.PushSubscription` |
| Send | `notifications.services.webpush.notify_users` |
| Events | `notifications.services.ticket_events` (same recipient matrix as before) |
| Triggers | `ticket_management.signals` |
| SW | `/sw.js` ← `static/js/sw.js` |
| Bell UI | `templates/navbar.html` |
| Inbox | `/notifications/` |

## Recipient matrix

Ticket created → org central admins + space admins; assign → assignee; status/priority/review/work task/site visit as in `notifications.services.ticket_events`. Actors are excluded when known. In-app rows are created for all recipients; Web Push only goes to devices with a `PushSubscription`.

## Troubleshooting

- **No browser push**: check `VAPID_*` in the running container (`printenv VAPID_PUBLIC_KEY`), HTTPS (or localhost), and notification permission
- **Inbox empty for creator**: creators are excluded as actors/reporters on some events by design — check as a central admin user
- **410/404 push errors**: dead subscriptions are deleted automatically; refresh the page to resubscribe
