"""Left side menu (3-bar / hamburger se khulta hai): API key, profile, voice, startup, memory, about."""
import threading

from PyQt5.QtCore import Qt, QPropertyAnimation, QEasingCurve, QPoint, QTimer, pyqtSignal
from PyQt5.QtWidgets import (QFrame, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit, QPushButton,
                             QStackedWidget, QComboBox, QCheckBox, QSpinBox, QListWidget, QListWidgetItem,
                             QFormLayout, QScrollArea, QWidget)

from core import config, startup
from ui.themes import THEMES

WIDTH = 410
MODELS = ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.5-flash-lite"]
LANGS = ["hi-IN", "en-IN", "en-US"]
VOICES = ["en-GB-RyanNeural", "en-IN-PrabhatNeural", "en-US-ChristopherNeural", "en-US-GuyNeural",
          "hi-IN-MadhurNeural", "en-IN-NeerjaNeural", "en-GB-SoniaNeural"]
PAGES = ["API KEY", "PROFILE", "VOICE", "STARTUP", "MEMORY", "ABOUT"]


class Sidebar(QFrame):
    key_result = pyqtSignal(bool, str)     # thread se aaya API test result
    applied = pyqtSignal()                 # settings save hui -> HUD refresh kare

    def __init__(self, cfg, asst, parent):
        super().__init__(parent)
        self.cfg, self.asst = cfg, asst
        self.fields = {}
        self._open = False
        self.setObjectName("Sidebar")
        self.setFixedWidth(WIDTH)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(8)

        head = QHBoxLayout()
        title = QLabel("MENU"); title.setObjectName("sbTitle")
        close = QPushButton("X"); close.setFixedWidth(36); close.clicked.connect(self.close_menu)
        head.addWidget(title); head.addStretch(); head.addWidget(close)
        root.addLayout(head)

        nav = QGridLayout(); nav.setSpacing(6)
        self.nav_btns = []
        for i, name in enumerate(PAGES):
            b = QPushButton(name); b.setCheckable(True)
            b.clicked.connect(lambda _=False, idx=i: self.show_page(idx))
            nav.addWidget(b, i // 3, i % 3)
            self.nav_btns.append(b)
        root.addLayout(nav)

        self.stack = QStackedWidget()
        for build in (self._p_api, self._p_profile, self._p_voice, self._p_startup, self._p_memory, self._p_about):
            self.stack.addWidget(build())
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.NoFrame)
        sc.setWidget(self.stack)
        root.addWidget(sc, 1)

        self.note = QLabel(""); self.note.setWordWrap(True); self.note.setObjectName("sbNote")
        root.addWidget(self.note)

        self.anim = QPropertyAnimation(self, b"pos", self)
        self.anim.setDuration(230)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.finished.connect(self._after_anim)

        self.key_result.connect(self._on_key_result)
        self._mem_timer = QTimer(self); self._mem_timer.timeout.connect(self._mem_tick); self._mem_timer.start(3000)

        self.show_page(0)
        self._refresh_status()
        self.move(-WIDTH, 0)
        self.hide()

    # ------------------------------------------------------------------ open / close
    @property
    def is_open(self):
        return self._open

    def fit(self):
        p = self.parentWidget()
        if p:
            self.setFixedHeight(p.height())
            if not self._open:
                self.move(-WIDTH, 0)

    def open_menu(self, page=None):
        if page is not None:
            self.show_page(page)
        if self._open:
            return
        self._open = True
        self.fit()
        self.show(); self.raise_()
        self.anim.stop()
        self.anim.setStartValue(self.pos())
        self.anim.setEndValue(QPoint(0, 0))
        self.anim.start()

    def close_menu(self):
        if not self._open:
            return
        self._open = False
        self.anim.stop()
        self.anim.setStartValue(self.pos())
        self.anim.setEndValue(QPoint(-WIDTH, 0))
        self.anim.start()

    def close_now(self):
        self._open = False
        self.anim.stop()
        self.move(-WIDTH, 0)
        self.hide()

    def toggle(self):
        self.close_menu() if self._open else self.open_menu()

    def _after_anim(self):
        if not self._open:
            self.hide()

    def show_page(self, idx):
        self.stack.setCurrentIndex(idx)
        for i, b in enumerate(self.nav_btns):
            b.setChecked(i == idx)
        if PAGES[idx] == "MEMORY":
            self.refresh_memory()

    def flash(self, msg):
        self.note.setText(msg)

    # ------------------------------------------------------------------ helpers
    def _page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(8)
        return w, lay

    def _form(self):
        f = QFormLayout()
        f.setRowWrapPolicy(QFormLayout.WrapAllRows)
        f.setVerticalSpacing(6)
        return f

    def _add(self, form, label, key, kind="text", options=None, password=False):
        v = self.cfg.get(key, "")
        if kind == "combo":
            w = QComboBox(); w.setEditable(True)
            w.addItems(options or [])
            w.setCurrentText(str(v))
        elif kind == "check":
            w = QCheckBox(label); w.setChecked(bool(v))
            form.addRow(w)
            self.fields[key] = w
            return w
        elif kind == "spin":
            w = QSpinBox(); w.setRange(2, 120); w.setValue(int(v or 8)); w.setSuffix(" sec")
        else:
            w = QLineEdit(str(v))
            if password:
                w.setEchoMode(QLineEdit.Password)
        form.addRow(label, w)
        self.fields[key] = w
        return w

    def _read(self, key):
        w = self.fields[key]
        if isinstance(w, QLineEdit):
            return w.text().strip()
        if isinstance(w, QComboBox):
            return w.currentText().strip()
        if isinstance(w, QCheckBox):
            return w.isChecked()
        if isinstance(w, QSpinBox):
            return w.value()

    def _apply(self, keys):
        for k in keys:
            self.cfg[k] = self._read(k)
        msg = "Saved."
        if "autostart" in keys:
            ok = startup.set_enabled(bool(self.cfg["autostart"]))
            msg = ("Saved. Laptop on hote hi JARVIS khud khulega." if self.cfg["autostart"] else
                   "Saved. Auto-start band.") if ok else "Saved, par auto-start sirf Windows par set hota hai."
        config.save(self.cfg)
        self.asst.update_config(self.cfg)
        self.applied.emit()
        self.flash(msg)

    def _save_btn(self, lay, keys, text="SAVE"):
        b = QPushButton(text)
        b.clicked.connect(lambda: self._apply(keys))
        lay.addWidget(b)

    # ------------------------------------------------------------------ pages
    def _p_api(self):
        w, lay = self._page()
        self.dot = QLabel("●"); self.dot.setObjectName("dot")
        self.status = QLabel(""); self.status.setWordWrap(True)
        row = QHBoxLayout(); row.addWidget(self.dot); row.addWidget(self.status, 1)
        lay.addLayout(row)

        form = self._form()
        self.key = self._add(form, "Gemini API key", "api_key", password=True)
        self.model = self._add(form, "AI model", "model", "combo", MODELS)
        lay.addLayout(form)

        show = QCheckBox("Key dikhao")
        show.toggled.connect(lambda v: self.key.setEchoMode(QLineEdit.Normal if v else QLineEdit.Password))
        lay.addWidget(show)

        link = QLabel('<a href="https://aistudio.google.com/apikey" style="color:#8fd">'
                      'Free key yahan se lo: aistudio.google.com/apikey</a>')
        link.setOpenExternalLinks(True)
        lay.addWidget(link)

        b1 = QPushButton("SAVE && CONNECT"); b1.clicked.connect(self._connect)
        b2 = QPushButton("REMOVE KEY"); b2.clicked.connect(self._remove_key)
        lay.addWidget(b1); lay.addWidget(b2)
        hint = QLabel("Key sirf tumhare PC par config file mein save hoti hai aur sirf Google Gemini ko bheji "
                      "jaati hai. Key daalte hi AI connect ho jaata hai - restart ki zaroorat nahi.")
        hint.setWordWrap(True); hint.setObjectName("hint")
        lay.addWidget(hint)
        lay.addStretch()
        return w

    def _refresh_status(self, state=None, msg=None):
        has = bool(self.cfg.get("api_key", "").strip())
        if state is None:
            state = "saved" if has else "none"
            msg = "Key saved. 'SAVE & CONNECT' dabake test karo." if has else \
                  "NOT CONNECTED - API key daalo."
        col = {"ok": "#3ddc84", "bad": "#ff5252", "saved": "#ffb703", "none": "#ff5252", "busy": "#ffb703"}[state]
        self.dot.setStyleSheet(f"color:{col}; font-size:20px;")
        self.status.setText(msg)

    def _connect(self):
        self.cfg["api_key"] = self._read("api_key")
        self.cfg["model"] = self._read("model") or "gemini-2.5-flash"
        config.save(self.cfg)
        self.asst.update_config(self.cfg)
        self.applied.emit()
        if not self.cfg["api_key"]:
            self._refresh_status("none", "Key khali hai.")
            return
        self._refresh_status("busy", "Connecting...")
        threading.Thread(target=lambda: self.key_result.emit(*self.asst.brain.test_key()), daemon=True).start()

    def _on_key_result(self, ok, msg):
        self._refresh_status("ok" if ok else "bad", ("CONNECTED - " if ok else "FAILED - ") + msg)
        if ok:
            self.flash("AI connect ho gaya. Ab 'Jarvis' bolke command do.")
            self.asst.log.emit("system", "Gemini connected.")
        self.applied.emit()

    def _remove_key(self):
        self.key.clear()
        self.cfg["api_key"] = ""
        config.save(self.cfg)
        self.asst.update_config(self.cfg)
        self._refresh_status()
        self.applied.emit()

    def _p_profile(self):
        w, lay = self._page()
        form = self._form()
        th = QComboBox(); th.addItems(list(THEMES.keys())); th.setCurrentText(self.cfg.get("theme", "JARVIS"))
        form.addRow("UI / Theme", th); self.fields["theme"] = th
        self._add(form, "Tumhara naam", "user_name")
        self._add(form, "Honorific (Sir / Boss / Bhai)", "honorific")
        self._add(form, "Greeting ({name}, {time})", "greeting")
        self._add(form, "Opening line (manual start)", "opening")
        self._add(form, "Boot greeting (laptop on hone par)", "opening_boot")
        self._add(form, "Weather city (khali = auto)", "city")
        lay.addLayout(form)
        self._save_btn(lay, ["theme", "user_name", "honorific", "greeting", "opening", "opening_boot", "city"])
        lay.addStretch()
        return w

    def _p_voice(self):
        w, lay = self._page()
        form = self._form()
        self._add(form, "Bolne ki language (mic)", "language", "combo", LANGS)
        self._add(form, "Jarvis wake words (comma se alag)", "wake_JARVIS")
        self._add(form, "Ultron wake words (comma se alag)", "wake_ULTRON")
        self._add(form, "Jarvis awaaz", "voice_JARVIS", "combo", VOICES)
        self._add(form, "Ultron awaaz", "voice_ULTRON", "combo", VOICES)
        self.mute_chk = self._add(form, "Mic band (mute) - wake word sunna rok do", "mic_muted", "check")
        lay.addLayout(form)
        hint = QLabel("Tip: Hinglish ke liye awaaz en-IN-PrabhatNeural rakho. Japanese/Korean/Chinese reply "
                      "apne aap sahi awaaz mein bolega.")
        hint.setWordWrap(True); hint.setObjectName("hint")
        lay.addWidget(hint)
        self._save_btn(lay, ["language", "wake_JARVIS", "wake_ULTRON", "voice_JARVIS", "voice_ULTRON", "mic_muted"])
        lay.addStretch()
        return w

    def _p_startup(self):
        w, lay = self._page()
        form = self._form()
        self._add(form, "Laptop on hote hi JARVIS khud khule (Windows startup)", "autostart", "check")
        self._add(form, "Boot greeting ke baad background (tray) mein chala jaye", "hide_after_greet", "check")
        self._add(form, "Background jaane se pehle ruko", "hide_delay", "spin")
        self._add(form, "Background mein bhi chhota orb dikhao (sunte/bolte waqt)", "show_mini_orb", "check")
        self._add(form, "Fullscreen HUD", "fullscreen", "check")
        self._add(form, "AI ko PowerShell commands chalane do", "allow_shell", "check")
        lay.addLayout(form)
        hint = QLabel("Background mein JARVIS tray icon (taskbar ke paas) mein rehta hai aur hamesha 'Jarvis' "
                      "sunta rehta hai. Icon par click = HUD wapas. Mic band karna ho to tray menu ya VOICE page.")
        hint.setWordWrap(True); hint.setObjectName("hint")
        lay.addWidget(hint)
        self._save_btn(lay, ["autostart", "hide_after_greet", "hide_delay", "show_mini_orb", "fullscreen",
                             "allow_shell"])
        lay.addStretch()
        return w

    def _p_memory(self):
        w, lay = self._page()
        self.mem_list = QListWidget()
        self.mem_list.setMinimumHeight(260)
        self.mem_list.setWordWrap(True)
        lay.addWidget(self.mem_list, 1)
        row = QHBoxLayout()
        b1 = QPushButton("STAR / UNSTAR"); b1.clicked.connect(self._mem_star)
        b2 = QPushButton("DELETE"); b2.clicked.connect(self._mem_del)
        row.addWidget(b1); row.addWidget(b2)
        lay.addLayout(row)
        self.mem_in = QLineEdit(); self.mem_in.setPlaceholderText("Kuch yaad rakhwana hai? Likho...")
        self.mem_imp = QCheckBox("Important")
        b3 = QPushButton("ADD MEMORY"); b3.clicked.connect(self._mem_add)
        self.mem_in.returnPressed.connect(self._mem_add)
        lay.addWidget(self.mem_in); lay.addWidget(self.mem_imp); lay.addWidget(b3)
        hint = QLabel("Bol ke bhi: 'Jarvis ye yaad rakhna, ye important hai ...'. Star wali cheezein AI hamesha "
                      "yaad rakhta hai.")
        hint.setWordWrap(True); hint.setObjectName("hint")
        lay.addWidget(hint)
        return w

    def refresh_memory(self):
        sel = self._mem_selected_id()
        self.mem_list.clear()
        for it in self.asst.memory.all():
            li = QListWidgetItem(("★ " if it["important"] else "• ") + it["text"] +
                                 (f"  [{it['phone']}]" if it.get("phone") else ""))
            li.setData(Qt.UserRole, it["id"])
            self.mem_list.addItem(li)
            if it["id"] == sel:
                self.mem_list.setCurrentItem(li)

    def _mem_tick(self):
        if self.isVisible() and self.stack.currentIndex() == PAGES.index("MEMORY"):
            self.refresh_memory()

    def _mem_selected_id(self):
        it = self.mem_list.currentItem() if hasattr(self, "mem_list") else None
        return it.data(Qt.UserRole) if it else None

    def _mem_star(self):
        i = self._mem_selected_id()
        if i is None:
            return
        cur = next((m for m in self.asst.memory.all() if m["id"] == i), None)
        if cur:
            self.asst.memory.set_important(i, not cur["important"])
            self.refresh_memory()

    def _mem_del(self):
        i = self._mem_selected_id()
        if i is not None:
            self.asst.memory.remove(i)
            self.refresh_memory()

    def _mem_add(self):
        t = self.mem_in.text().strip()
        if t:
            self.asst.memory.add(t, self.mem_imp.isChecked())
            self.mem_in.clear()
            self.refresh_memory()

    def _p_about(self):
        w, lay = self._page()
        t = QLabel(
            "<b>Kaise use karein</b><br>"
            "• 'Jarvis' bolo, phir command: 'YouTube kholo', 'Chrome band karo', 'volume kam karo'.<br>"
            "• Message: 'Jarvis, Pallav Mishra ko Japanese mein msg kar do ki aaj school nahi jaunga'.<br>"
            "• Yaad rakhwana: 'Ye important hai, meri exam 20 tareekh ko hai'.<br>"
            "• Screen: 'Meri screen par kya error hai?'<br>"
            "• Background bhejna: 'Jarvis background mein jao'. Wapas: 'Jarvis show HUD'.<br><br>"
            "<b>Safety</b><br>"
            "• Mouse ko screen ke top-left corner mein le jao = automation turant ruk jaata hai.<br>"
            "• Shutdown/restart 30 sec delay ke saath hota hai, 'cancel' bolke rok sakte ho.<br>"
            "• Delete = Recycle Bin mein. Destructive shell commands block hain.<br>"
            "• Keys: Esc = menu band / background, F11 = fullscreen, Ctrl+Q = exit.")
        t.setWordWrap(True); t.setTextFormat(Qt.RichText)
        lay.addWidget(t)
        lay.addStretch()
        return w

    # ------------------------------------------------------------------ theme
    def apply_theme(self, th):
        pr, sec, tx = th["primary"], th["secondary"], th["text"]
        self.setStyleSheet(f"""
            QFrame#Sidebar {{ background: {th['bg1']}; border-right: 2px solid {pr}; }}
            QLabel#sbTitle {{ color: {pr}; font-size: 20px; letter-spacing: 8px; font-weight: bold; }}
            QLabel#hint {{ color: {sec}; font-size: 11px; }}
            QLabel#sbNote {{ color: {th['warn']}; }}
            QPushButton:checked {{ background: {pr}; color: black; }}
            QListWidget {{ background: rgba(0,0,0,140); border: 1px solid {sec}; color: {tx}; }}
            QListWidget::item:selected {{ background: {sec}; color: white; }}
            QComboBox, QSpinBox {{ background: rgba(0,0,0,140); border: 1px solid {sec}; padding: 4px; color: {tx}; }}
            QComboBox QAbstractItemView {{ background: {th['bg2']}; color: {tx}; selection-background-color: {sec}; }}
            QCheckBox {{ spacing: 8px; }}
            QScrollArea, QStackedWidget {{ background: transparent; }}
        """)
