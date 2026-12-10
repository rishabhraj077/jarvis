import math
import threading
import time

import psutil
from PyQt5.QtCore import Qt, QTimer, QPointF, QRectF, pyqtSlot, pyqtSignal
from PyQt5.QtGui import (QColor, QPainter, QPen, QRadialGradient, QLinearGradient, QFont,
                         QPixmap, QIcon)
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit, QLineEdit,
                             QPushButton, QProgressBar, QShortcut, QSystemTrayIcon, QMenu,
                             QApplication)

from core import config, actions, startup
from ui.sidebar import Sidebar
from ui.themes import THEMES


class Orb(QWidget):
    """Animated voice visualizer."""

    def __init__(self, size=420):
        super().__init__()
        self.state = "idle"
        self.color = QColor("#00d4ff")
        self.t = 0.0
        self.setMinimumSize(size, size)
        self.tm = QTimer(self)
        self.tm.timeout.connect(self._tick)

    def showEvent(self, e):      # hidden hone par animation band -> background mein CPU nahi khata
        self.tm.start(16)
        super().showEvent(e)

    def hideEvent(self, e):
        self.tm.stop()
        super().hideEvent(e)

    def _tick(self):
        self.t += 0.016
        self.update()

    def amp(self):
        t = self.t
        return {"idle": 0.06 + 0.03 * math.sin(t * 1.5),
                "listening": 0.2 + 0.12 * abs(math.sin(t * 3)),
                "thinking": 0.12 + 0.05 * math.sin(t * 6),
                "speaking": 0.3 + 0.25 * abs(math.sin(t * 9) * math.sin(t * 4.3))}.get(self.state, 0.05)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        c = QPointF(w / 2, h / 2)
        R = min(w, h) * 0.38
        a = self.amp()
        col = QColor(self.color)
        spin = 3.0 if self.state == "thinking" else 1.0

        g = QRadialGradient(c, R * 1.5)
        g1 = QColor(col); g1.setAlpha(int(70 + 120 * a))
        g2 = QColor(col); g2.setAlpha(0)
        g.setColorAt(0, g1); g.setColorAt(1, g2)
        p.setPen(Qt.NoPen); p.setBrush(g)
        p.drawEllipse(c, R * 1.5, R * 1.5)

        # rotating arc rings
        for i, (rad, wd, sp) in enumerate([(1.0, 3, 40), (0.88, 2, -70), (0.74, 4, 100), (1.12, 1, -25)]):
            pen = QPen(col, wd)
            pen.setCapStyle(Qt.RoundCap)
            if i == 3:
                pen.setStyle(Qt.DotLine)
            p.setPen(pen); p.setBrush(Qt.NoBrush)
            r = R * rad
            rect = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)
            start = int((self.t * sp * spin) * 16) % (360 * 16)
            for k in range(3):
                p.drawArc(rect, start + k * 120 * 16, 70 * 16)

        # audio bars
        n = 72
        p.setPen(QPen(col, 3, Qt.SolidLine, Qt.RoundCap))
        for i in range(n):
            ang = 2 * math.pi * i / n
            v = a * (0.5 + 0.5 * math.sin(self.t * 7 + i * 0.7)) if self.state != "idle" else a
            r0 = R * 0.62
            r1 = r0 + R * (0.06 + 0.32 * v)
            p.drawLine(QPointF(c.x() + r0 * math.cos(ang), c.y() + r0 * math.sin(ang)),
                       QPointF(c.x() + r1 * math.cos(ang), c.y() + r1 * math.sin(ang)))

        # core
        cg = QRadialGradient(c, R * 0.5)
        k1 = QColor(255, 255, 255, 230); k2 = QColor(col); k2.setAlpha(200)
        k3 = QColor(col); k3.setAlpha(0)
        cg.setColorAt(0, k1); cg.setColorAt(0.35, k2); cg.setColorAt(1, k3)
        p.setPen(Qt.NoPen); p.setBrush(cg)
        rr = R * (0.38 + 0.12 * a)
        p.drawEllipse(c, rr, rr)
        p.end()


class Burger(QPushButton):
    """Teen lines wala menu button."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(46, 38)
        self.setCursor(Qt.PointingHandCursor)
        self.color = QColor("#00d4ff")

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = QColor("black") if self.underMouse() else self.color
        p.setPen(QPen(col, 3, Qt.SolidLine, Qt.RoundCap))
        for i in range(3):
            y = 11 + i * 8
            p.drawLine(11, y, self.width() - 11, y)
        p.end()


class MiniOrb(QWidget):
    """HUD background mein ho tab bhi sunte/bolte waqt corner mein chhota orb dikhta hai (click-through)."""

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool |
                         Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.orb = Orb(170)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.orb)
        self.resize(170, 170)

    def place(self):
        g = QApplication.primaryScreen().availableGeometry()
        self.move(g.right() - self.width() - 16, g.bottom() - self.height() - 16)


class HUD(QWidget):
    weather_sig = pyqtSignal(str)

    def __init__(self, cfg, assistant, boot=False):
        super().__init__()
        self.cfg = cfg
        self.asst = assistant
        self.boot = boot
        self._tray_tip_shown = False
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setWindowTitle("JARVIS / ULTRON")

        self.orb = Orb()
        self.title = QLabel(); self.title.setAlignment(Qt.AlignCenter)
        self.sub = QLabel(); self.sub.setAlignment(Qt.AlignCenter)
        self.status = QLabel("STANDBY"); self.status.setAlignment(Qt.AlignCenter)
        self.clock = QLabel(); self.clock.setAlignment(Qt.AlignCenter)
        self.weather = QLabel("WEATHER: ..."); self.weather.setAlignment(Qt.AlignCenter)

        self.cpu = QProgressBar(); self.ram = QProgressBar(); self.bat = QProgressBar()
        left = QVBoxLayout()
        left.addStretch()
        for name, bar in (("CPU", self.cpu), ("RAM", self.ram), ("BATTERY", self.bat)):
            lb = QLabel(name); lb.setObjectName("cap")
            bar.setRange(0, 100); bar.setTextVisible(True)
            left.addWidget(lb); left.addWidget(bar)
        self.net = QLabel(""); self.net.setObjectName("cap")
        left.addWidget(self.net)
        left.addStretch()
        leftw = QWidget(); leftw.setLayout(left); leftw.setFixedWidth(260)

        center = QVBoxLayout()
        center.addWidget(self.title); center.addWidget(self.sub)
        center.addWidget(self.orb, 1)
        center.addWidget(self.status); center.addWidget(self.clock); center.addWidget(self.weather)

        self.logbox = QTextEdit(); self.logbox.setReadOnly(True)
        self.entry = QLineEdit(); self.entry.setPlaceholderText("Type a command & press Enter...")
        self.entry.returnPressed.connect(self._send)
        right = QVBoxLayout()
        cap = QLabel("TRANSCRIPT"); cap.setObjectName("cap")
        right.addWidget(cap); right.addWidget(self.logbox, 1); right.addWidget(self.entry)
        rightw = QWidget(); rightw.setLayout(right); rightw.setFixedWidth(420)

        body = QHBoxLayout()
        body.addWidget(leftw); body.addLayout(center, 1); body.addWidget(rightw)

        bar = QHBoxLayout()
        self.burger = Burger(); self.burger.clicked.connect(lambda: self.sidebar.toggle())
        self.btn_theme = QPushButton("SWITCH UI"); self.btn_theme.clicked.connect(self.toggle_theme)
        self.btn_mic = QPushButton("MIC: ON"); self.btn_mic.clicked.connect(lambda: self.set_muted(not self.asst.muted))
        b_min = QPushButton("BACKGROUND (Esc)"); b_min.clicked.connect(self.hide_to_tray)
        b_exit = QPushButton("EXIT"); b_exit.clicked.connect(self.quit_app)
        bar.addWidget(self.burger)
        bar.addStretch()
        for b in (self.btn_mic, self.btn_theme, b_min, b_exit):
            bar.addWidget(b)
        root = QVBoxLayout(self)
        root.setContentsMargins(30, 20, 30, 20)
        root.addLayout(bar); root.addLayout(body, 1)

        QShortcut("Esc", self, activated=self._esc)
        QShortcut("F11", self, activated=self._toggle_fs)
        QShortcut("Ctrl+Q", self, activated=self.quit_app)

        # side menu (3 lines button se khulta hai)
        self.sidebar = Sidebar(cfg, assistant, self)
        self.sidebar.applied.connect(self._on_applied)

        self.mini = MiniOrb()
        self._mini_timer = QTimer(self); self._mini_timer.setSingleShot(True)
        self._mini_timer.timeout.connect(self.mini.hide)

        # tray
        self.tray = QSystemTrayIcon(self)
        pm = QPixmap(64, 64); pm.fill(Qt.transparent)
        pp = QPainter(pm); pp.setRenderHint(QPainter.Antialiasing)
        pp.setPen(QPen(QColor("#00d4ff"), 6)); pp.setBrush(QColor(0, 40, 60)); pp.drawEllipse(6, 6, 52, 52)
        pp.setPen(Qt.NoPen); pp.setBrush(QColor("#00d4ff")); pp.drawEllipse(22, 22, 20, 20); pp.end()
        self.tray.setIcon(QIcon(pm))
        self.tray.setToolTip("JARVIS - background mein sun raha hai. 'Jarvis' bolo.")
        m = QMenu()
        m.addAction("Show HUD", self.restore_hud)
        m.addAction("API key / Settings", lambda: self.open_menu(0))
        self.act_mute = m.addAction("Mic band (mute)")
        self.act_mute.setCheckable(True)
        self.act_mute.triggered.connect(lambda v: self.set_muted(bool(v)))
        self.act_auto = m.addAction("Laptop on hote hi start")
        self.act_auto.setCheckable(True)
        self.act_auto.triggered.connect(self._toggle_autostart)
        m.addSeparator()
        m.addAction("Exit", self.quit_app)
        self._tray_menu = m
        self.tray.setContextMenu(m)
        self.tray.activated.connect(lambda r: self.restore_hud()
                                    if r in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
        self.tray.show()
        self._sync_controls()

        self._net_last = (psutil.net_io_counters().bytes_recv, time.time())
        t = QTimer(self); t.timeout.connect(self.refresh_stats); t.start(1000)
        self.refresh_stats()
        self.weather_sig.connect(lambda s: self.weather.setText('WEATHER: ' + s.upper() if s else 'WEATHER: N/A'))
        wt = QTimer(self); wt.timeout.connect(self.fetch_weather); wt.start(15 * 60 * 1000)
        QTimer.singleShot(1500, self.fetch_weather)

        assistant.state.connect(self.on_state)
        assistant.log.connect(self.on_log)
        assistant.ui_cmd.connect(self.on_ui_cmd)
        assistant.greeted.connect(self.on_greeted)
        self.apply_theme(cfg["theme"])

    # ---------------------------------------------------------------- theme
    def apply_theme(self, name):
        th = THEMES[name]
        self.cfg["theme"] = name
        self.orb.color = QColor(th["primary"])
        self.mini.orb.color = QColor(th["primary"])
        self.burger.color = QColor(th["primary"])
        self.sidebar.apply_theme(th)
        self.title.setText(th["title"]); self.sub.setText(th["sub"])
        pr, sec, tx = th["primary"], th["secondary"], th["text"]
        self.setStyleSheet(f"""
            QWidget {{ background: transparent; color: {tx}; font-family: 'Consolas','Segoe UI'; font-size: 13px; }}
            QLabel#cap {{ color: {pr}; letter-spacing: 3px; font-size: 11px; }}
            QTextEdit, QLineEdit {{ background: rgba(0,0,0,120); border: 1px solid {sec}; border-radius: 4px; padding: 6px; color: {tx}; }}
            QPushButton {{ background: rgba(0,0,0,120); border: 1px solid {pr}; color: {pr}; padding: 6px 14px; letter-spacing: 2px; }}
            QPushButton:hover {{ background: {pr}; color: black; }}
            QProgressBar {{ border: 1px solid {sec}; height: 16px; text-align: center; background: rgba(0,0,0,120); }}
            QProgressBar::chunk {{ background: {pr}; }}
        """)
        self.title.setStyleSheet(f"color:{pr}; font-size:38px; font-weight:bold; letter-spacing:12px;")
        self.sub.setStyleSheet(f"color:{sec}; font-size:11px; letter-spacing:5px;")
        self.status.setStyleSheet(f"color:{pr}; font-size:16px; letter-spacing:6px;")
        self.clock.setStyleSheet(f"color:{tx}; font-size:22px;")
        self.weather.setStyleSheet(f"color:{pr}; font-size:14px; letter-spacing:2px;")
        self.btn_theme.setText("SWITCH TO " + ("ULTRON" if name == "JARVIS" else "JARVIS"))
        self.update()

    def toggle_theme(self):
        name = "ULTRON" if self.cfg["theme"] == "JARVIS" else "JARVIS"
        self.apply_theme(name)
        config.save(self.cfg)
        self.asst.update_config(self.cfg)

    def paintEvent(self, _):
        th = THEMES[self.cfg["theme"]]
        p = QPainter(self)
        g = QRadialGradient(self.width() / 2, self.height() / 2, max(self.width(), self.height()) * 0.7)
        g.setColorAt(0, QColor(th["bg2"])); g.setColorAt(1, QColor(th["bg1"]))
        p.fillRect(self.rect(), g)
        pen = QPen(QColor(th["primary"])); pen.setWidth(1)
        c = QColor(th["primary"]); c.setAlpha(18); pen.setColor(c); p.setPen(pen)
        for x in range(0, self.width(), 60):
            p.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 60):
            p.drawLine(0, y, self.width(), y)
        p.end()

    # ---------------------------------------------------------------- slots
    @pyqtSlot(str)
    def on_state(self, s):
        self.orb.state = s
        self.mini.orb.state = s
        self.status.setText({"idle": "STANDBY - SAY THE WAKE WORD", "listening": "LISTENING...",
                             "thinking": "PROCESSING...", "speaking": "SPEAKING",
                             "muted": "MIC MUTED"}.get(s, s.upper()))
        if self.isVisible() or not self.cfg.get("show_mini_orb", True):
            self.mini.hide()
        elif s in ("listening", "thinking", "speaking"):
            self._mini_timer.stop()
            self.mini.place()
            self.mini.show()
        else:
            self._mini_timer.start(1800)

    @pyqtSlot(str, str)
    def on_log(self, role, text):
        th = THEMES[self.cfg["theme"]]
        who, col = {"user": ("YOU", th["text"]), "assistant": (th["title"], th["primary"]),
                    "system": ("SYS", th["warn"])}.get(role, ("", th["text"]))
        safe = text.replace("<", "&lt;").replace(">", "&gt;")
        self.logbox.append(f'<p><b style="color:{col}">[{who}]</b> {safe}</p>')
        self.logbox.verticalScrollBar().setValue(self.logbox.verticalScrollBar().maximum())

    @pyqtSlot(str)
    def on_ui_cmd(self, cmd):
        if cmd in ("minimize", "hide"):
            self.hide_to_tray()
        elif cmd == "restore":
            self.restore_hud()
        elif cmd == "exit":
            self.quit_app()
        elif cmd.startswith("theme:") and cmd[6:] in THEMES:
            self.apply_theme(cmd[6:])
            config.save(self.cfg)
            self.asst.update_config(self.cfg)

    def restore_hud(self):
        self.mini.hide()
        if self.cfg.get("fullscreen", True):
            self.showFullScreen()
        else:
            self.showNormal()
        self.raise_(); self.activateWindow()
        self.asst.hud_on = True

    def hide_to_tray(self):
        self.sidebar.close_now()
        self.hide()
        self.asst.hud_on = False
        if self.tray.isVisible() and not self._tray_tip_shown:
            self._tray_tip_shown = True
            self.tray.showMessage("JARVIS background mein hai", "Main sun raha hoon. 'Jarvis' bolke bulao, "
                                  "ya tray icon par click karo.", QSystemTrayIcon.Information, 5000)

    def _esc(self):
        if self.sidebar.is_open:
            self.sidebar.close_menu()
        else:
            self.hide_to_tray()

    def open_menu(self, page=None):
        if not self.isVisible():
            self.restore_hud()
        self.sidebar.open_menu(page)

    @pyqtSlot()
    def on_greeted(self):
        """Laptop on par greeting ke baad: key set hai to khud background mein chala jaye."""
        if (self.boot and self.cfg.get("hide_after_greet", True) and self.cfg.get("api_key")
                and self.isVisible()):
            QTimer.singleShot(int(self.cfg.get("hide_delay", 8)) * 1000, self._auto_hide)

    def _auto_hide(self):
        if not self.sidebar.is_open and self.isVisible():
            self.hide_to_tray()

    def set_muted(self, v):
        self.cfg["mic_muted"] = bool(v)
        config.save(self.cfg)
        self.asst.update_config(self.cfg)
        self._sync_controls()

    def _toggle_autostart(self, v):
        self.cfg["autostart"] = bool(v)
        startup.set_enabled(bool(v))
        config.save(self.cfg)
        self._sync_controls()

    def _sync_controls(self):
        m = bool(self.cfg.get("mic_muted"))
        self.btn_mic.setText("MIC: OFF" if m else "MIC: ON")
        self.act_mute.setChecked(m)
        self.act_auto.setChecked(bool(self.cfg.get("autostart")))
        if "mute_chk" in self.sidebar.__dict__:
            self.sidebar.mute_chk.setChecked(m)

    def _on_applied(self):
        self.apply_theme(self.cfg["theme"])
        self._sync_controls()
        config.save(self.cfg)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.sidebar.fit()

    def _toggle_fs(self):
        self.cfg["fullscreen"] = not self.isFullScreen()
        self.restore_hud()

    def _send(self):
        t = self.entry.text().strip()
        if t:
            self.entry.clear()
            self.asst.submit_text(t)

    def refresh_stats(self):
        if not self.isVisible():
            return
        self.cpu.setValue(int(psutil.cpu_percent()))
        self.ram.setValue(int(psutil.virtual_memory().percent))
        b = psutil.sensors_battery()
        self.bat.setValue(int(b.percent) if b else 100)
        self.bat.setFormat(f"{int(b.percent)}%{' (charging)' if b.power_plugged else ''}" if b else "AC POWER")
        rx, t0 = self._net_last
        n = psutil.net_io_counters().bytes_recv
        now = time.time()
        self.net.setText(f"NET  v {(n - rx) / 1024 / max(now - t0, .1):.0f} KB/s")
        self._net_last = (n, now)
        self.clock.setText(time.strftime("%H:%M:%S   %d %b %Y"))

    def fetch_weather(self):
        city = self.cfg.get('city', '')
        threading.Thread(target=lambda: self.weather_sig.emit(actions.weather_short(city)), daemon=True).start()

    def open_settings(self):
        self.open_menu(0)

    def quit_app(self):
        self.asst.stop()
        self.mini.hide()
        self.tray.hide()
        QApplication.quit()

    def closeEvent(self, e):
        e.ignore()
        self.hide_to_tray()
