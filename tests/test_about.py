import os
import sys
from pathlib import Path
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import PyQt5
from PyQt5.QtCore import QCoreApplication
QCoreApplication.addLibraryPath(str(Path(PyQt5.__file__).parent / 'Qt5/plugins'))
from PyQt5.QtWidgets import QApplication, QLabel, QPushButton, QMessageBox
from pickone.ui.main_window import MainWindow
from pickone.ui.theme import create_about, load_fonts
from pickone.ui.update_panel import UpdateController
_app = None

def app():
    global _app
    _app = QApplication.instance() or QApplication([])
    load_fonts()
    return _app

def test_about_layout_and_runtime():
    app(); w = MainWindow(); dlg = create_about(w)
    dlg.resize(390, 430); dlg.show(); _app.processEvents()
    labels = [x.text() for x in dlg.findChildren(QLabel)]
    assert 'Unknown' in labels and '디스코드' not in labels   # 2026-12-10: 프로그램 정보에 Discord 없음
    assert 'Beta-Ver.0.2.1' in labels
    buttons = {x.text(): x for x in dlg.findChildren(QPushButton)}
    assert not any('Discord' in b for b in buttons)
    for key in ('확인', '글꼴 라이선스'):
        button = buttons[key]
        point = button.mapTo(dlg, button.rect().bottomRight())
        assert dlg.rect().contains(point)
    assert any(x.accessibleName() == 'PickOne 정보' for x in w.findChildren(QPushButton))
    dlg.close(); w.close()

def test_close_protects_active_build(monkeypatch):
    app(); w = MainWindow()
    class Running:
        def isRunning(self): return True
    w.pack_tab.worker = Running()
    monkeypatch.setattr(QMessageBox, 'information', lambda *x: None)
    w.show(); assert not w.close()
    w.pack_tab.worker = None; assert w.close()

def test_controller_network_error_and_duplicate(monkeypatch):
    app(); w = MainWindow(); c = w.updates
    import pickone.ui.update_panel as panel
    def fail(): raise OSError('offline')
    monkeypatch.setattr(panel, 'fetch_releases', fail)
    c.start(); job = c.job; c.start(); assert c.job is job
    assert job.wait(5000)
    _app.processEvents()
    assert c.state == 'error'
    c.start(); assert c.job.wait(5000); _app.processEvents()
    assert c.state == 'error'
    w.close()
