import logging
import time
import uuid

from django.conf import settings
from django.urls import reverse

from .models import Visit
from .notify import process_visit_async
from .utils import client_ip, parse_user_agent, safe_headers

log = logging.getLogger(__name__)

VISITOR_COOKIE = 'vid'
# Requests that are never recorded (assets and the notification plumbing itself).
SKIP_PREFIXES = ('/firebase-messaging-sw.js', '/favicon.ico', '/visitors/')
# Recorded, but no notification (your own admin browsing).
NO_NOTIFY_PREFIXES = ('/admin/',)


class VisitLoggingMiddleware:
    """Records every request to the site and triggers a push notification for it."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.skip = SKIP_PREFIXES + tuple(
            p for p in (getattr(settings, 'STATIC_URL', ''), getattr(settings, 'MEDIA_URL', '')) if p and p != '/'
        )

    def __call__(self, request):
        if request.path.startswith(self.skip) or not getattr(settings, 'VISITOR_TRACKING_ENABLED', True):
            return self.get_response(request)

        started = time.monotonic()
        visitor_id = request.COOKIES.get(VISITOR_COOKIE)
        is_new = not visitor_id
        if is_new:
            visitor_id = str(uuid.uuid4())

        response = self.get_response(request)

        if is_new:
            response.set_cookie(VISITOR_COOKIE, visitor_id, max_age=60 * 60 * 24 * 365, httponly=True, samesite='Lax')

        try:
            self._record(request, response, visitor_id, is_new, started)
        except Exception:  # logging must never break the site
            log.exception("Failed to record visit")
        return response

    def _record(self, request, response, visitor_id, is_new, started):
        ua = request.META.get('HTTP_USER_AGENT', '')
        browser, os_name, device, is_bot = parse_user_agent(ua)
        user = getattr(request, 'user', None)
        is_staff = bool(user and user.is_authenticated and user.is_staff)

        visit = Visit.objects.create(
            visitor_id=visitor_id,
            is_new_visitor=is_new,
            method=request.method,
            path=request.path,
            query_string=request.META.get('QUERY_STRING', ''),
            full_url=request.build_absolute_uri(),
            status_code=getattr(response, 'status_code', None),
            response_ms=int((time.monotonic() - started) * 1000),
            is_secure=request.is_secure(),
            username=user.get_username() if user and user.is_authenticated else '',
            ip=client_ip(request),
            forwarded_for=request.META.get('HTTP_X_FORWARDED_FOR', ''),
            user_agent=ua,
            browser=browser,
            os=os_name,
            device=device,
            is_bot=is_bot,
            referer=request.META.get('HTTP_REFERER', ''),
            accept_language=request.META.get('HTTP_ACCEPT_LANGUAGE', '')[:255],
            headers=safe_headers(request),
        )

        notify = not is_staff and not request.path.startswith(NO_NOTIFY_PREFIXES)
        if notify and is_bot and not getattr(settings, 'VISITOR_NOTIFY_BOTS', True):
            notify = False
        admin_url = request.build_absolute_uri(reverse('admin:visitors_visit_change', args=[visit.pk]))
        process_visit_async(visit.pk, admin_url=admin_url, notify=notify)
