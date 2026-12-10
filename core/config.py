import json
import os

APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "JarvisUltronAI")
CFG_FILE = os.path.join(APP_DIR, "config.json")

DEFAULTS = {
    "theme": "JARVIS",              # JARVIS ya ULTRON
    "user_name": "Boss",
    "honorific": "Sir",
    "greeting": "Good {time}, {name}.",
    "opening": "All systems online. Kaise help kar sakta hoon?",
    "opening_boot": "Laptop start ho gaya hai. Main background mein active rahunga. Jab bhi kaam ho, bas Jarvis bolna.",
    "api_key": "",
    "model": "gemini-2.5-flash",
    "language": "hi-IN",            # hi-IN = Hindi + Hinglish + English words, en-IN = English
    "voice_JARVIS": "en-GB-RyanNeural",
    "voice_ULTRON": "en-US-ChristopherNeural",
    "wake_JARVIS": "jarvis, hey jarvis, जार्विस, जारविस, जार्वीस, जरविस, ज़ार्विस",
    "wake_ULTRON": "ultron, altron, अल्ट्रॉन, अल्ट्रान, अल्ट्रोन",
    "fullscreen": True,
    "city": "",
    # --- always-on / background ---
    "autostart": True,              # Windows login par khud start (HKCU Run)
    "hide_after_greet": True,       # greeting ke baad HUD tray mein chala jaye, mic chalta rahe
    "hide_delay": 8,                # seconds
    "mic_muted": False,             # tray / sidebar se mic band-chalu
    "show_mini_orb": True,          # HUD hidden ho tab bhi chhota orb dikhe jab sun/bol raha ho
    "allow_shell": True,            # run_command tool (PowerShell/cmd) allow
}


def load():
    cfg = dict(DEFAULTS)
    try:
        with open(CFG_FILE, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    if not cfg.get("api_key"):
        cfg["api_key"] = os.environ.get("GEMINI_API_KEY", "")
    return cfg


def save(cfg):
    os.makedirs(APP_DIR, exist_ok=True)
    tmp = CFG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, CFG_FILE)
