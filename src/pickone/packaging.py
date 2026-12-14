"""Create a gallery, enforcing its actual encoded byte limit before writing."""
from .preview import fit_to_target, generate_previews, Q_AUTO, Q_FLOOR, RES_STEPS
from .builder import build_gallery, TargetSizeError
from .scanner import file_digest


def package_gallery(items, cfg, progress=None):
    # Content identity belongs to this packaging run, not to an earlier scan.
    for item in items:
        item.error = None
        try:
            item.fingerprint = file_digest(item.path)
        except OSError:
            item.fingerprint = None
            item.error = "원본 파일을 읽을 수 없습니다"
    items = [item for item in items if item.fingerprint]
    if not items:
        raise ValueError("읽을 수 있는 원본 사진이 없습니다.")
    target = cfg['target_bytes']
    studio = cfg.get('studio') or {}
    # 로고는 사진 예산에서 먼저 뺀다 (목표 용량은 절대 상한)
    reserve = len(studio.get('logo', '')) + len(studio.get('name', '').encode('utf-8'))
    if target and target <= reserve:
        raise ValueError("목표 용량이 로고보다 작습니다. 목표 용량을 늘리세요.")
    fit = fit_to_target(items, target - reserve) if target else {'quality': Q_AUTO, 'thumb_px': 600, 'large_px': 1400}
    while True:
        previews = generate_previews(items, progress_cb=progress, **fit)
        try:
            return build_gallery(items, previews, title=cfg['title'], goal=cfg['goal'],
                                 notice=cfg['notice'], out_dir=cfg['out_dir'], target_bytes=target,
                                 studio=studio)
        except TargetSizeError:
            if fit['quality'] > Q_FLOOR:
                fit['quality'] = max(Q_FLOOR, fit['quality'] - 20)
                continue
            index = RES_STEPS.index((fit['thumb_px'], fit['large_px']))
            if index == len(RES_STEPS) - 1:
                raise
            fit['thumb_px'], fit['large_px'] = RES_STEPS[index + 1]
