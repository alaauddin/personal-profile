import ipaddress
import re

# Headers that carry secrets (admin session cookie, CSRF token, credentials) are never stored.
REDACTED_HEADERS = {'cookie', 'authorization', 'proxy-authorization', 'x-csrftoken'}

BOT_PATTERN = re.compile(
    r'bot|crawl|spider|slurp|facebookexternalhit|whatsapp|telegram|preview|curl|wget|python-requests|'
    r'httpclient|go-http|headless|lighthouse|pingdom|uptime|monitor|scan',
    re.I,
)


def client_ip(request):
    """Real client IP, taking the first X-Forwarded-For entry when behind a proxy."""
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    candidate = forwarded.split(',')[0].strip() if forwarded else request.META.get('REMOTE_ADDR', '')
    try:
        ipaddress.ip_address(candidate)
        return candidate
    except ValueError:
        return None


def is_public_ip(ip):
    try:
        return ipaddress.ip_address(ip).is_global
    except (TypeError, ValueError):
        return False


def safe_headers(request):
    return {
        name: ('[hidden]' if name.lower() in REDACTED_HEADERS else value)
        for name, value in request.headers.items()
    }


def parse_user_agent(ua):
    """Small, dependency-free browser / OS / device guess."""
    ua = ua or ''
    browser = (
        'Edge' if 'Edg/' in ua else
        'Opera' if 'OPR/' in ua or 'Opera' in ua else
        'Samsung Internet' if 'SamsungBrowser' in ua else
        'Chrome' if 'Chrome/' in ua or 'CriOS' in ua else
        'Firefox' if 'Firefox/' in ua or 'FxiOS' in ua else
        'Safari' if 'Safari/' in ua else
        ''
    )
    os_name = (
        'iOS' if re.search(r'iPhone|iPad|iPod', ua) else
        'Android' if 'Android' in ua else
        'Windows' if 'Windows' in ua else
        'macOS' if 'Mac OS X' in ua or 'Macintosh' in ua else
        'Linux' if 'Linux' in ua else
        ''
    )
    is_bot = bool(BOT_PATTERN.search(ua)) or not ua
    device = (
        'Bot' if is_bot else
        'Tablet' if re.search(r'iPad|Tablet', ua) else
        'Mobile' if re.search(r'Mobi|iPhone|Android', ua) else
        'Desktop'
    )
    return browser, os_name, device, is_bot
