"""Upload system screenshots to the portfolio API, matching each one to its project by live link host.

Usage:
    python scripts/upload_screenshots.py https://alauddin.peak-byte.com
    python scripts/upload_screenshots.py http://127.0.0.1:8000

The key is read from PORTFOLIO_API_KEY (falls back to the project's fixed key).
"""
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import requests

KEY = os.environ.get('PORTFOLIO_API_KEY', 'pk_rslFpmuAGsw4CzMzPhDPwGn9ssgglQxfE-9rQqIaMdg')
SHOTS = Path(__file__).parent / 'screenshots'
# live-link host -> screenshot file
MAPPING = {
    'aldarhome.com': 'aldarhome.png',
    'www.nozolchalets.com': 'nozol.png',
    'nozolchalets.com': 'nozol.png',
    'bowling.sportainmentclub.com': 'bowling.png',
    'alaauddin.github.io': 'github-io.png',
}


def main(base):
    base = base.rstrip('/')
    headers = {'X-API-Key': KEY}
    r = requests.get(f'{base}/api/projects/', headers=headers, timeout=30)
    r.raise_for_status()
    for project in r.json()['results']:
        host = urlparse(project['live_link'] or '').netloc.lower()
        shot = MAPPING.get(host)
        if not shot:
            print(f"skip  #{project['id']} {project['title']} (no screenshot for {host or 'no live link'})")
            continue
        with open(SHOTS / shot, 'rb') as fh:
            up = requests.post(f"{base}/api/projects/{project['id']}/image/", headers=headers,
                               files={'image': (shot, fh, 'image/png')}, timeout=60)
        up.raise_for_status()
        print(f"ok    #{project['id']} {project['title']} -> {up.json()['image']}")


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8000')
