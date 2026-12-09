import json
from pathlib import Path

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from .models import PushDevice, Visit
from .notify import firebase_app, send_push
from .utils import parse_user_agent


def web_config():
    """Firebase web app config + VAPID key, from firebase-web-config.json (see the example file)."""
    path = Path(getattr(settings, 'FIREBASE_WEB_CONFIG_FILE', ''))
    if not path.is_file():
        return None
    return json.loads(path.read_text())


def service_worker(request):
    """Firebase messaging service worker. Must be served from the site root."""
    cfg = web_config() or {}
    cfg.pop('vapidKey', None)
    js = f"""importScripts('https://www.gstatic.com/firebasejs/{settings.FIREBASE_JS_VERSION}/firebase-app-compat.js');
importScripts('https://www.gstatic.com/firebasejs/{settings.FIREBASE_JS_VERSION}/firebase-messaging-compat.js');
firebase.initializeApp({json.dumps(cfg)});
const messaging = firebase.messaging();

// Clicks on notifications shown by the open setup page (Firebase handles its own).
self.addEventListener('notificationclick', (event) => {{
  const link = event.notification.data && event.notification.data.link;
  if (!link || (event.notification.data && event.notification.data.FCM_MSG)) return;
  event.notification.close();
  event.waitUntil(clients.openWindow(link));
}});
"""
    response = HttpResponse(js, content_type='application/javascript')
    response['Cache-Control'] = 'no-cache'
    return response


@staff_member_required
def setup(request):
    cfg = web_config()
    return render(request, 'visitors/setup.html', {
        'firebase_config': cfg,
        'server_ready': firebase_app() is not None,
        'devices': PushDevice.objects.all(),
        'recent': Visit.objects.all()[:15],
        'js_version': settings.FIREBASE_JS_VERSION,
    })


@staff_member_required
@require_POST
def register(request):
    try:
        token = json.loads(request.body)['token']
    except (ValueError, KeyError):
        return JsonResponse({'error': 'token missing'}, status=400)
    browser, os_name, device, _ = parse_user_agent(request.META.get('HTTP_USER_AGENT', ''))
    obj, created = PushDevice.objects.update_or_create(
        token=token,
        defaults={'is_active': True, 'label': ' · '.join(p for p in (browser, os_name, device) if p)},
    )
    return JsonResponse({'ok': True, 'created': created, 'id': obj.pk})


@staff_member_required
@require_POST
def test(request):
    if firebase_app() is None:
        return JsonResponse({'error': 'Server has no Firebase service account file yet.'}, status=400)
    sent, failed = send_push('✅ Test notification', 'Visit notifications are working.',
                             link=request.build_absolute_uri('/admin/visitors/visit/'))
    return JsonResponse({'sent': sent, 'failed': failed})
