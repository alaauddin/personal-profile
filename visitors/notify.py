"""Background work for each visit: IP location lookup and Firebase push notifications."""
import logging
import threading
from datetime import timedelta
from pathlib import Path

import requests
from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

from .models import PushDevice, Visit
from .utils import is_public_ip

log = logging.getLogger(__name__)

_firebase_lock = threading.Lock()
_firebase_app = None
_warned_missing = False


# ---------------------------------------------------------------- Firebase
def firebase_app():
    """Initialise firebase-admin once. Returns None when no service account is configured."""
    global _firebase_app, _warned_missing
    if _firebase_app is not None:
        return _firebase_app
    with _firebase_lock:
        if _firebase_app is not None:
            return _firebase_app
        path = Path(getattr(settings, 'FIREBASE_SERVICE_ACCOUNT_FILE', ''))
        if not path.is_file():
            if not _warned_missing:
                log.warning("Firebase notifications disabled: service account file not found at %s", path)
                _warned_missing = True
            return None
        import firebase_admin
        from firebase_admin import credentials
        try:
            _firebase_app = firebase_admin.get_app('visitors')
        except ValueError:
            _firebase_app = firebase_admin.initialize_app(credentials.Certificate(str(path)), name='visitors')
        return _firebase_app


def send_push(title, body, link=None, data=None):
    """Send a notification to every registered browser. Returns (sent, failed)."""
    app = firebase_app()
    devices = list(PushDevice.objects.filter(is_active=True))
    if app is None or not devices:
        return 0, 0

    from firebase_admin import messaging

    message = messaging.MulticastMessage(
        tokens=[d.token for d in devices],
        notification=messaging.Notification(title=title, body=body),
        data={k: str(v) for k, v in (data or {}).items()},
        webpush=messaging.WebpushConfig(
            headers={'Urgency': 'high'},
            fcm_options=messaging.WebpushFCMOptions(link=link) if link and link.startswith('https://') else None,
        ),
    )
    response = messaging.send_each_for_multicast(message, app=app)

    now = timezone.now()
    for device, result in zip(devices, response.responses):
        if result.success:
            device.last_used_at = now
            device.save(update_fields=['last_used_at'])
        elif isinstance(result.exception, (messaging.UnregisteredError, messaging.SenderIdMismatchError)):
            # Browser unsubscribed or token is stale: stop sending to it.
            device.is_active = False
            device.save(update_fields=['is_active'])
        else:
            log.warning("FCM send failed for %s: %s", device, result.exception)
    return response.success_count, response.failure_count


# ---------------------------------------------------------------- Location
def lookup_location(ip):
    """Location fields for an IP, reusing a recent lookup of the same IP to save API calls."""
    if not is_public_ip(ip):
        return {'country': 'Local network'} if ip else {}

    cached = (
        Visit.objects.filter(ip=ip, created_at__gte=timezone.now() - timedelta(days=1))
        .exclude(country='')
        .values('country', 'country_code', 'region', 'city', 'isp', 'latitude', 'longitude', 'timezone')
        .first()
    )
    if cached:
        return cached

    try:
        r = requests.get(
            f'http://ip-api.com/json/{ip}',
            params={'fields': 'status,country,countryCode,regionName,city,isp,lat,lon,timezone'},
            timeout=4,
        )
        d = r.json()
    except (requests.RequestException, ValueError) as exc:
        log.info("IP lookup failed for %s: %s", ip, exc)
        return {}
    if d.get('status') != 'success':
        return {}
    return {
        'country': d.get('country', ''),
        'country_code': d.get('countryCode', ''),
        'region': d.get('regionName', ''),
        'city': d.get('city', ''),
        'isp': (d.get('isp') or '')[:150],
        'latitude': d.get('lat'),
        'longitude': d.get('lon'),
        'timezone': d.get('timezone', ''),
    }


# ---------------------------------------------------------------- Per-visit job
def _describe(visit, visit_count):
    who = 'New visitor' if visit.is_new_visitor else f'Returning visitor ({visit_count} visits)'
    if visit.is_bot:
        who = 'Bot'
    title = f"{'🤖' if visit.is_bot else '👀'} {who} · {visit.path[:60]}"
    parts = [
        visit.location or visit.ip or 'Unknown location',
        ' on '.join(p for p in (visit.browser, visit.os) if p) or visit.device,
    ]
    if visit.referer:
        parts.append(f"from {visit.referer[:80]}")
    return title, ' · '.join(p for p in parts if p)


def process_visit(visit_id, admin_url=None, notify=True):
    try:
        visit = Visit.objects.get(pk=visit_id)
        location = lookup_location(visit.ip)
        if location:
            for field, value in location.items():
                setattr(visit, field, value if value is not None else getattr(visit, field))
            visit.save(update_fields=list(location.keys()))

        if notify:
            count = Visit.objects.filter(visitor_id=visit.visitor_id).count()
            title, body = _describe(visit, count)
            sent, _ = send_push(title, body, link=admin_url, data={'visit_id': visit.pk, 'path': visit.path})
            if sent:
                Visit.objects.filter(pk=visit.pk).update(notified=True)
    except Exception:  # never let background work crash the worker
        log.exception("Processing visit %s failed", visit_id)
    finally:
        close_old_connections()


def process_visit_async(visit_id, admin_url=None, notify=True):
    threading.Thread(target=process_visit, args=(visit_id, admin_url, notify), daemon=True).start()
