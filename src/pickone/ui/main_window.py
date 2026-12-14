# -*- coding: utf-8 -*-
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QButtonGroup, QHBoxLayout, QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from .. import APP_NAME, RELEASE_LABEL
from .theme import QSS, asset_path, brand_header, show_about
from .pack_tab import PackTab
from .recover_tab import RecoverTab


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("{} {}".format(APP_NAME, RELEASE_LABEL))
        self.setMinimumSize(980, 640)
        self.resize(1180, 760)
        self.setStyleSheet(QSS)
        self.setWindowIcon(QIcon(asset_path("pickone.ico")))

        from .update_panel import UpdateController
        self.updates = UpdateController(self)

        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(brand_header(self, lambda: show_about(self)))

        tab_bar = QWidget()
        tab_bar.setObjectName("tabBar")
        tab_bar.setAttribute(Qt.WA_StyledBackground, True)
        tabs = QHBoxLayout(tab_bar)
        tabs.setContentsMargins(14, 0, 14, 0)
        tabs.setSpacing(4)
        self.stack = QStackedWidget()
        self.pack_tab = PackTab()
        self.recover_tab = RecoverTab()
        group = QButtonGroup(self)
        for i, (text, page) in enumerate((("01   갤러리 만들기", self.pack_tab),
                                          ("02   셀렉 결과 회수", self.recover_tab))):
            button = QPushButton(text)
            button.setObjectName("tab")
            button.setCheckable(True)
            button.setChecked(i == 0)
            button.clicked.connect(lambda _=False, n=i: self.stack.setCurrentIndex(n))
            group.addButton(button)
            tabs.addWidget(button)
            self.stack.addWidget(page)
        tabs.addStretch()
        root.addWidget(tab_bar)
        root.addWidget(self.stack, 1)
        self.setCentralWidget(central)

    def closeEvent(self, event):
        from PyQt5.QtWidgets import QMessageBox
        if self.pack_tab.worker and self.pack_tab.worker.isRunning():
            QMessageBox.information(self, '작업 진행 중', '갤러리 생성이 끝난 뒤 종료하세요.')
            event.ignore(); return
        if self.updates.job and self.updates.job.isRunning():
            self.updates.cancel()
            QMessageBox.information(self, '업데이트 작업 정리 중', '요청이 끝나거나 취소된 뒤 다시 종료하세요.')
            event.ignore(); return
        self.pack_tab.stop_thumbs()
        event.accept()
