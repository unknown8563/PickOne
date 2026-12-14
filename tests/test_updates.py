import hashlib
import io
import os
import sys
import threading
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from pickone.updates import *

def release(version='v0.2.0-beta.1', preview=True, target='windows-x64-portable'):
    name = 'PickOne-' + version[1:] + '-' + target + '.exe'
    return {'tag_name': version, 'prerelease': preview, 'assets': [{'name': name, 'digest': 'sha256:' + hashlib.sha256(b'new').hexdigest(), 'size': 3, 'browser_download_url': PREFIX + version + '/' + name}]}

def test_semantic_versions():
    assert version_key('v0.1-beta') < version_key('0.1.0')
    assert version_key('1.10.0') > version_key('1.9.9')
    assert version_key('1.0.0-beta.10') > version_key('1.0.0-beta.2')
    assert version_key('1.0.0-rc.1') < version_key('1.0.0')
    with pytest.raises(UpdateError): version_key('junk')

def test_channels_and_downgrade():
    assert select_release([release()], '0.1.1-beta.1', target='windows-x64-portable')[0] == 'available'
    assert select_release([release()], '0.1.1-beta.1', 'stable', 'windows-x64-portable')[0] == 'unavailable'
    assert select_release([release()], '0.3.0', target='windows-x64-portable')[0] == 'current'
    assert select_release([release('v0.2.0', False)], '0.2.0', target='windows-x64-portable')[0] == 'current'
    assert select_release([], '0.1.1-beta.1', target='windows-x64-portable')[0] == 'unavailable'

@pytest.mark.parametrize('change', ['digest','target','url','size','duplicate'])
def test_invalid_assets(change):
    r = release(); a = r['assets'][0]
    if change == 'digest': a['digest'] = None
    if change == 'target': a['name'] = 'PickOne.exe'
    if change == 'url': a['browser_download_url'] = 'https://example.org/file.exe'
    if change == 'size': a['size'] = -1
    if change == 'duplicate': r['assets'].append(dict(a))
    try:
        assert select_release([r], '0.1.1-beta.1', target='windows-x64-portable')[0] == 'unavailable'
    except UpdateError:
        assert change in ('url', 'size')

@pytest.mark.parametrize('payload', [b'bad', b'ne', b'new-long'])
def test_bad_download_never_ready(tmp_path, payload):
    r = select_release([release()], '0.1.1-beta.1', target='windows-x64-portable')[2]
    with pytest.raises(UpdateError):
        download(r, tmp_path, threading.Event(), lambda *x: None, lambda url: io.BytesIO(payload))
    assert not list(tmp_path.iterdir())

def test_cancel_retry(tmp_path):
    r = select_release([release()], '0.1.1-beta.1', target='windows-x64-portable')[2]
    cancel = threading.Event()
    with pytest.raises(Cancelled):
        download(r, tmp_path, cancel, lambda *x: cancel.set(), lambda url: io.BytesIO(b'new'))
    assert not list(tmp_path.iterdir())
    cancel.clear()
    path = download(r, tmp_path, cancel, lambda *x: None, lambda url: io.BytesIO(b'new'))
    assert path.read_bytes() == b'new'

def test_https_redirect_rejects_untrusted():
    with pytest.raises(UpdateError):
        HTTPSRedirect().redirect_request(None, None, 302, '', {}, 'http://github.com/a')
    with pytest.raises(UpdateError):
        HTTPSRedirect().redirect_request(None, None, 302, '', {}, 'https://evil.example/a')


def rule_release(tag, name=None, preview=True):
    name = name or 'PickOne-' + tag + '-windows-x64-portable.exe'
    return {'tag_name': tag, 'prerelease': preview, 'assets': [{'name': name, 'digest': 'sha256:' + 'a' * 64, 'size': 3,
            'browser_download_url': PREFIX + tag + '/' + name}]}


def test_record_rule_tags_order():
    # SNAPSHOT < Beta < RC < 정식, 숫자는 자리별 비교
    assert version_key('Beta-Ver.0.2.5-SNAPSHOT') < version_key('Beta-Ver.0.2.5') < version_key('Beta-Ver.0.2.10')
    assert version_key('Beta-Ver.0.9.9') < version_key('Ver.1.0.0-RC1') < version_key('Ver.1.0.0-RC2') < version_key('Ver.1.0.0')
    assert version_key('Beta-Ver.0.1.0') == version_key('v0.1-beta')   # 같은 판의 옛·새 태그
    for bad in ('Beta-Ver.0.2', 'beta-ver.0.2.0', 'Ver.1.0.0-rc1', 'Beta-Ver.0.2.0-SNAPSHOT2'):
        with pytest.raises(UpdateError):
            version_key(bad)


def test_published_beta_ver_010_is_read():
    # 실제 공개 릴리스 모양 (2026-12-13 확인): 태그 Beta-Ver.0.1.0, 첨부 PickOne.exe
    published = rule_release('Beta-Ver.0.1.0', 'PickOne.exe')
    state, _, rel = select_release([published], 'v0.1-beta.0', target='windows-x64-portable')
    assert state == 'current'
    state, _, rel = select_release([published], '0.0.9', target='windows-x64-portable')
    assert state == 'available' and rel.name == 'PickOne.exe'
    assert select_release([published], 'Beta-Ver.0.1.0', target='windows-x64-portable')[0] == 'current'
    assert select_release([published], 'Beta-Ver.0.2.0', target='windows-x64-portable')[0] == 'current'


def test_new_release_asset_name_carries_version():
    newer = rule_release('Beta-Ver.0.2.1')
    state, _, rel = select_release([rule_release('Beta-Ver.0.1.0', 'PickOne.exe'), newer], 'Beta-Ver.0.2.0',
                                   target='windows-x64-portable')
    assert state == 'available' and rel.name == 'PickOne-Beta-Ver.0.2.1-windows-x64-portable.exe'
    assert select_release([newer], 'Beta-Ver.0.2.0', 'stable', 'windows-x64-portable')[0] == 'unavailable'


def test_unknown_tag_is_skipped_not_fatal():
    state, _, rel = select_release([{'tag_name': 'nightly', 'assets': []}, rule_release('Beta-Ver.0.2.1')],
                                   'Beta-Ver.0.2.0', target='windows-x64-portable')
    assert state == 'available' and rel.version == 'Beta-Ver.0.2.1'
