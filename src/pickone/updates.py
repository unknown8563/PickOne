"""Public release lookup and verified downloads; never executes downloaded files."""
import hashlib
import json
import platform
import re
import struct
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

FEED = "https://api.github.com/repos/unknown8563/PickOne/releases?per_page=100"
PREFIX = "https://github.com/unknown8563/PickOne/releases/download/"
MAX_DOWNLOAD = 512 * 1024 * 1024


class UpdateError(Exception):
    pass


class Cancelled(UpdateError):
    pass


STAGE = {"snapshot": 0, "alpha": 0, "beta": 1, "rc": 2, None: 3}
# GitHub 기록 규칙 태그: Beta-Ver.0.2.5 / Beta-Ver.0.2.5-SNAPSHOT / Ver.1.0.0-RC1 / Ver.1.0.0
RULE_TAG = re.compile(r"(Beta-)?Ver\.(\d+)\.(\d+)\.(\d+)(?:-(SNAPSHOT|RC(\d+)))?")
# 이전 형식: v0.1-beta, 0.1.1-beta.2, 0.2.0.0
LEGACY_TAG = re.compile(r"v?(\d+)\.(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:-(alpha|beta|rc)(?:\.(\d+))?)?")


def version_key(value):
    """(주, 마이너, 패치, 4번째, 단계, 단계 번호). 단계: SNAPSHOT < Beta < RC < 정식."""
    m = RULE_TAG.fullmatch(value)
    if m:
        beta, a, b, c, suffix, rc = m.groups()
        if suffix == "SNAPSHOT":
            stage, n = "snapshot", 0
        elif suffix:
            stage, n = "rc", int(rc)
        else:
            stage, n = ("beta" if beta else None), 0
        return (int(a), int(b), int(c), 0, STAGE[stage], n)
    m = LEGACY_TAG.fullmatch(value)
    if not m:
        raise UpdateError("릴리스 버전 형식을 확인할 수 없습니다.")
    a, b, c, d, stage, n = m.groups()
    return (int(a), int(b), int(c or 0), int(d or 0), STAGE[stage], int(n or 0))


def asset_name(tag, target):
    """릴리스 첨부 파일 이름. 규칙 태그는 버전을 그대로 넣는다: PickOne-Beta-Ver.0.2.0-windows-x64-portable.exe"""
    # 처음 두 공개판은 PickOne.exe 하나만 올렸다 (명시적 호환).
    if tag in ("v0.1-beta", "Beta-Ver.0.1.0") and target == "windows-x64-portable":
        return "PickOne.exe"
    return "PickOne-{}-{}.exe".format(tag[1:] if tag.startswith("v") else tag, target)


def runtime_target():
    machine = platform.machine().lower()
    arch = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(machine)
    if platform.system() == "Windows" and arch == "x64" and struct.calcsize("P") == 8:
        return "windows-x64-portable"
    return None


@dataclass(frozen=True)
class Release:
    version: str
    name: str
    url: str
    sha256: str
    size: int
    prerelease: bool


def select_release(releases, current, channel="beta", target=None):
    if not isinstance(releases, list):
        raise UpdateError("배포 서버 응답 형식이 올바르지 않습니다.")
    target = target or runtime_target()
    if not target:
        return "unavailable", "이 OS·아키텍처의 업데이트 패키지는 아직 지원하지 않습니다.", None
    current_key = version_key(current)
    candidates = []
    for release in releases:
        if not isinstance(release, dict) or release.get("draft"):
            continue
        tag = release.get("tag_name", "")
        try:
            key = version_key(tag)
        except UpdateError:
            continue   # 형식이 다른 태그 하나 때문에 전체 확인이 멈추지 않게

        preview = bool(release.get("prerelease")) or key[4] < 3
        if channel == "stable" and preview:
            continue
        candidates.append((key, tag, preview, release))
    if not candidates:
        return "unavailable", "이 채널에 공개된 릴리스가 없습니다.", None
    key, tag, preview, release = max(candidates, key=lambda item: item[0])
    if key <= current_key:
        return "current", ("최신 버전을 사용하고 있습니다." if key == current_key else
                           "현재 버전은 공개된 최신 버전보다 앞선 개발판입니다."), None
    expected = asset_name(tag, target)
    assets = [a for a in release.get("assets", []) if a.get("name") == expected]
    if len(assets) != 1:
        return "unavailable", "새 버전 {}: 일치하는 OS·패키지 자산이 없습니다.".format(tag), None
    asset = assets[0]
    digest = asset.get("digest") or ""
    if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
        return "unavailable", "새 버전 {}: 검증용 SHA-256이 제공되지 않았습니다.".format(tag), None
    url = asset.get("browser_download_url", "")
    if url != PREFIX + tag + "/" + expected:
        raise UpdateError("배포 파일 주소가 지정된 저장소와 일치하지 않습니다.")
    size = asset.get("size")
    if type(size) is not int or not 0 < size <= MAX_DOWNLOAD:
        raise UpdateError("배포 파일 크기가 허용 범위를 벗어났습니다.")
    result = Release(tag, expected, url, digest[7:].lower(), size, preview)
    return "available", "새 버전 {}{}".format(tag, " · 베타/테스트판" if preview else ""), result


class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = urlsplit(newurl)
        if host.scheme != "https" or host.hostname not in {
            "github.com", "api.github.com", "release-assets.githubusercontent.com",
            "objects.githubusercontent.com", "github-releases.githubusercontent.com",
        }:
            raise UpdateError("허용되지 않은 다운로드 리디렉션입니다.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def open_url(url):
    request = urllib.request.Request(url, headers={"User-Agent": "PickOne-Updater", "Accept": "application/vnd.github+json"})
    return urllib.request.build_opener(HTTPSRedirect()).open(request, timeout=15)


def fetch_releases():
    with open_url(FEED) as response:
        data = response.read(2 * 1024 * 1024 + 1)
    if len(data) > 2 * 1024 * 1024:
        raise UpdateError("배포 정보가 너무 큽니다.")
    return json.loads(data)


def download(release, cache, cancelled, progress, opener=open_url):
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    final = cache / release.name
    partial = cache / (release.name + ".part")
    digest = hashlib.sha256()
    received = 0
    try:
        if cancelled.is_set():
            raise Cancelled()
        with opener(release.url) as response, partial.open("wb") as output:
            while True:
                if cancelled.is_set():
                    raise Cancelled()
                chunk = response.read(128 * 1024)
                if not chunk:
                    break
                received += len(chunk)
                if received > release.size:
                    raise UpdateError("파일 크기가 배포 정보와 다릅니다.")
                output.write(chunk)
                digest.update(chunk)
                progress(received, release.size)
        if cancelled.is_set():
            raise Cancelled()
        if received != release.size or digest.hexdigest() != release.sha256:
            raise UpdateError("SHA-256 또는 파일 크기 검증에 실패했습니다. 다시 다운로드하세요.")
        partial.replace(final)
        return final
    finally:
        partial.unlink(missing_ok=True)
