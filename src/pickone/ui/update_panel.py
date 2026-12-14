"""Non-blocking update UI. Manual handoff only until replacement is validated."""
import threading
from pathlib import Path
from PyQt5.QtCore import QObject, QThread, QStandardPaths, QUrl, pyqtSignal
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import QGroupBox, QVBoxLayout, QLabel, QPushButton, QProgressBar
from .. import RELEASE_VERSION
from ..updates import fetch_releases, select_release, download, Cancelled, UpdateError

class UpdateJob(QThread):
    result = pyqtSignal(object)
    progress = pyqtSignal(int, int)
    def __init__(self, release, cache, parent):
        super().__init__(parent)
        self.release, self.cache = release, cache
        self.cancelled = threading.Event()
    def run(self):
        try:
            if self.release is None:
                result = select_release(fetch_releases(), RELEASE_VERSION)
            else:
                path = download(self.release, self.cache, self.cancelled, self.progress.emit)
                result = ('ready', '검증 완료 · 자동 적용 준비 중. 작업을 마친 뒤 앱을 종료하고 파일을 교체하세요.', path)
            self.result.emit(result)
        except Cancelled:
            self.result.emit(('idle', '다운로드를 취소했습니다. 다시 확인할 수 있습니다.', None))
        except UpdateError as e:
            self.result.emit(('error', str(e), None))
        except Exception:
            self.result.emit(('error', '업데이트 서버에 연결하지 못했거나 응답을 읽을 수 없습니다. 인터넷 연결 후 다시 시도하세요.', None))

class UpdateController(QObject):
    changed = pyqtSignal()
    def __init__(self, parent):
        super().__init__(parent)
        self.state, self.message = 'idle', '업데이트는 직접 확인할 때만 연결합니다. 베타 채널.'
        self.release = self.path = self.job = None
        self.received, self.total = 0, 0
        self.cache = Path(QStandardPaths.writableLocation(QStandardPaths.GenericCacheLocation)) / 'Unknown' / 'PickOne' / 'updates'
    def start(self):
        if self.job is not None and self.job.isRunning():
            return
        downloading = self.state == 'available'
        self.state = 'downloading' if downloading else 'checking'
        self.message = '업데이트 파일을 내려받고 있습니다…' if downloading else '새 버전을 확인하고 있습니다…'
        self.received = self.total = 0
        self.job = UpdateJob(self.release if downloading else None, self.cache, self)
        self.job.result.connect(self._result)
        self.job.progress.connect(self._progress)
        self.job.finished.connect(self.changed.emit)
        self.changed.emit()
        self.job.start()
    def _result(self, result):
        self.state, self.message, value = result
        if self.state == 'available': self.release = value
        if self.state == 'ready': self.path = value
        self.changed.emit()
    def _progress(self, received, total):
        self.received, self.total = received, total
        self.changed.emit()
    def cancel(self):
        if self.job: self.job.cancelled.set()

class UpdatePanel(QGroupBox):
    def __init__(self, controller, parent=None):
        super().__init__('앱 업데이트', parent)
        self.controller = controller
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('현재 버전 ' + RELEASE_VERSION))
        self.status = QLabel(); self.status.setWordWrap(True)
        self.bar = QProgressBar()
        self.button = QPushButton()
        self.button.clicked.connect(self.act)
        layout.addWidget(self.status); layout.addWidget(self.bar); layout.addWidget(self.button)
        controller.changed.connect(self.refresh)
        self.refresh()
    def refresh(self):
        c = self.controller
        self.status.setText(c.message)
        self.bar.setVisible(c.state == 'downloading')
        self.bar.setRange(0, c.total or 0); self.bar.setValue(c.received)
        self.button.setText({'checking':'확인 중…', 'available':'업데이트 다운로드', 'downloading':'다운로드 취소', 'ready':'검증된 파일 폴더 열기'}.get(c.state, '업데이트 확인'))
        self.button.setEnabled(c.state != 'checking' and not (c.job and c.job.isRunning() and c.state not in ('downloading', 'checking')))
    def act(self):
        c = self.controller
        if c.state == 'downloading': c.cancel()
        elif c.state == 'ready':
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(c.path.parent))):
                c.message = '파일 폴더를 열지 못했습니다. 다운로드 위치: ' + str(c.path.parent)
                c.changed.emit()
        else: c.start()
