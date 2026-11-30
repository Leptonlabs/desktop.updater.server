"""Updates for Lepton Viewer (the Kiron shop display, Leptonlabs/kiron.viewer, TAU-278).

The viewer asks GET /lepton-viewer/<platform>/<current_version> and expects Tauri's updater
answer: 200 with {version, notes, pub_date, platforms: {<platform>: {url, signature}}} when a
newer release exists, 204 when it is up to date. It verifies the minisign signature itself.

Releases live in a public repo (LEPTON_VIEWER_REPO, the kiron.viewer repo is private), made
by kiron.viewer's release workflow. Each has, per platform, the bare executable
`lepton-viewer-<platform>[.exe]` and its signature `lepton-viewer-<platform>[.exe].sig`.
"""

import os

import requests
from flask import Blueprint

lepton_viewer_bp = Blueprint('lepton_viewer', __name__, url_prefix='/lepton-viewer')

REPO = os.environ.get('LEPTON_VIEWER_REPO', 'Leptonlabs/lepton-viewer-releases')
PLATFORMS = ('windows-x86_64', 'darwin-aarch64', 'darwin-x86_64', 'linux-x86_64')


def version_tuple(v):
    """'v1.2.3' -> (1, 2, 3); None if it is not a version."""
    try:
        core = v.strip().lstrip('v').split('-')[0].split('+')[0]
        parts = [int(p) for p in core.split('.')]
        return tuple((parts + [0, 0, 0])[:3])
    except (ValueError, AttributeError):
        return None


def latest_release():
    """The newest release of REPO in the updater's shape, or None."""
    try:
        release = requests.get(f'https://api.github.com/repos/{REPO}/releases/latest', timeout=10).json()
        answer = {
            'version': release['tag_name'],
            'notes': (release.get('body') or '').removesuffix(
                'See the assets to download this version and install.').rstrip('\r\n '),
            'pub_date': release['published_at'],
            'platforms': {},
        }
        assets = {a['name']: a['browser_download_url'] for a in release.get('assets', [])}
    except (requests.RequestException, KeyError, ValueError):
        return None
    for platform in PLATFORMS:
        for name in (f'lepton-viewer-{platform}', f'lepton-viewer-{platform}.exe'):
            if name in assets and f'{name}.sig' in assets:
                try:
                    signature = requests.get(assets[f'{name}.sig'], timeout=10).text.strip()
                except requests.RequestException:
                    continue
                answer['platforms'][platform] = {'url': assets[name], 'signature': signature}
    return answer


@lepton_viewer_bp.route('/<platform>/<current_version>')
def should_we_update(platform, current_version):
    release = latest_release()
    if not release:
        return 'no release found', 404
    latest, current = version_tuple(release['version']), version_tuple(current_version)
    if latest is None or current is None:
        return 'bad version', 400
    if latest <= current or platform not in release['platforms']:
        return '', 204
    return release
