"""Optional built-in browser for LinForm (needs the PySide6-Addons package: QtWebEngine). Imported only when switched on."""
import re
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QTabWidget, QToolButton, QVBoxLayout, QWidget


class WebPage(QWebEnginePage):
    def __init__(self, profile, pane):
        super().__init__(profile, pane); self.pane = pane

    def createWindow(self, _type):  # target=_blank / window.open
        return self.pane.new_tab().page()


class BrowserPane(QWidget):
    def __init__(self, data_dir):
        super().__init__()
        DATA = Path(data_dir); DATA.mkdir(parents=True, exist_ok=True)
        self.profile = QWebEngineProfile("linform", self)
        self.profile.setPersistentStoragePath(str(DATA / "web"))
        self.profile.setCachePath(str(DATA / "cache"))
        self.profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)

        self.tabs = QTabWidget(documentMode=True, tabsClosable=True, movable=True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._sync_url)
        self.url = QLineEdit(placeholderText="Enter URL or search…")
        self.url.returnPressed.connect(self.go)
        self.back, self.fwd, self.reload = (QToolButton(text=t) for t in ("◀", "▶", "⟳"))
        self.back.clicked.connect(lambda: self.view().back())
        self.fwd.clicked.connect(lambda: self.view().forward())
        self.reload.clicked.connect(lambda: self.view().reload())
        newtab = QToolButton(text="＋"); newtab.clicked.connect(lambda: self.new_tab(QUrl("https://duckduckgo.com")))

        bar = QHBoxLayout()
        for w in (self.back, self.fwd, self.reload): bar.addWidget(w)
        bar.addWidget(self.url, 1); bar.addWidget(newtab)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(bar); lay.addWidget(self.tabs)
        self.new_tab(QUrl("https://duckduckgo.com"))

    def view(self) -> QWebEngineView: return self.tabs.currentWidget()

    def new_tab(self, url: QUrl | None = None) -> QWebEngineView:
        v = QWebEngineView(); v.setPage(WebPage(self.profile, self))
        i = self.tabs.addTab(v, "New tab"); self.tabs.setCurrentIndex(i)
        v.titleChanged.connect(lambda t, v=v: self.tabs.setTabText(self.tabs.indexOf(v), (t or "New tab")[:24]))
        v.urlChanged.connect(lambda u, v=v: self.url.setText(u.toString()) if v is self.view() else None)
        if url: v.load(url)
        return v

    def close_tab(self, i):
        if self.tabs.count() > 1:
            w = self.tabs.widget(i); self.tabs.removeTab(i); w.deleteLater()

    def _sync_url(self):
        if self.view(): self.url.setText(self.view().url().toString())

    def go(self):
        t = self.url.text().strip()
        if re.match(r"^[a-z]+://", t): u = QUrl(t)
        elif " " not in t and "." in t: u = QUrl("https://" + t)
        else: u = QUrl("https://duckduckgo.com/?q=" + QUrl.toPercentEncoding(t).data().decode())
        self.view().load(u)



