# JARVIS / ULTRON Desktop Assistant (Windows) - v3

## Kya naya hai
- **Teen lines wala menu (top-left)**: API KEY, PROFILE, VOICE, STARTUP, MEMORY, ABOUT. API key daalo -> "SAVE & CONNECT" -> AI turant connect (status green).
- **Laptop on hote hi** khud start (Windows login) -> HUD khulta hai -> greeting -> kuch second baad **background (tray)** mein chala jata hai.
- **Hamesha online**: background mein mic sunta rehta hai. "Jarvis ..." bolo, command do. Click ki zaroorat nahi. Sunte/bolte waqt corner mein chhota orb dikhta hai.
- **PC control**: web search, apps open/close, mouse, keyboard, screen dekhna, volume/brightness, media keys, files, PowerShell.
- **Messaging kisi bhi language mein**: "Pallav Mishra ko Japanese mein msg kar do ki aaj school nahi jaunga" -> AI translate karke WhatsApp/Instagram par bhejta hai. Pehle contact save karo (naam + phone) to WhatsApp sabse reliable chalta hai.
- **Memory**: "ye important hai, ..." bolo -> star (important) ke saath save. Menu > MEMORY mein dekho / delete / star karo.

## Chalana (Python 3.11)
    pip install -r requirements.txt
    python main.py

## EXE banana
GitHub push -> Actions -> "Build JARVIS EXE" -> artifact `JARVIS-windows` (JARVIS.exe).
EXE ko kisi permanent folder mein rakho (jaise `C:\JARVIS\JARVIS.exe`) aur ek baar chala do - auto-start apne aap set ho jata hai (menu > STARTUP se band kar sakte ho).

## Keys / safety
Esc = menu band / background, F11 = fullscreen, Ctrl+Q = exit.
Mouse top-left corner = automation turant stop. Shutdown/restart 30 sec delay. Delete = Recycle Bin.
Mic band karna: tray icon right-click > "Mic band" ya HUD par MIC button.
Data: `%APPDATA%\JarvisUltronAI\` (config.json mein API key, memory.json mein memory).
