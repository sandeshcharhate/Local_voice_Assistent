"""
task_engine.py — All laptop tasks with flexible + typo-tolerant intent matching.

Matching system:
  1. EXACT TRIGGER: checks if any trigger phrase is in your text
  2. FUZZY TRIGGER: if no exact match, checks similarity using difflib
     so typos like "messagr", "whatsaap", "screenshoot" still work.
"""

import os
import re
import glob
import datetime
import threading
import subprocess
import webbrowser

import pyautogui
import psutil

from config import (
    ASSISTANT_NAME, MUSIC_FOLDER,
    SCREENSHOTS_FOLDER, WHATSAPP_CONTACTS,
)

_speak_callback = None

def set_speak_callback(fn):
    global _speak_callback
    _speak_callback = fn


# ── Fuzzy matching helper ──────────────────────────────────────────────────────

def _fuzzy_match(text: str, triggers: list[str]) -> bool:
    """
    Exact substring match + light typo correction for the first word only.
    Fixes: 'birghtness' -> 'brightness', 'vloume' -> 'volume', etc.
    Never confuses directional words like up/down/increase/decrease.
    """
    import difflib

    t = text.lower().strip()

    # 1. Exact match (fastest)
    if any(trigger in t for trigger in triggers):
        return True

    # 2. Typo-correct only the FIRST word, keep rest intact
    words = t.split()
    if not words:
        return False

    # Common command words to correct against
    known_words = [
        "brightness", "volume", "screenshot", "bluetooth",
        "battery", "camera", "message", "whatsapp", "calculator",
        "notepad", "shutdown", "restart", "timer", "reminder",
    ]
    first = words[0]
    close = difflib.get_close_matches(first, known_words, n=1, cutoff=0.75)
    if close and close[0] != first:
        corrected = " ".join([close[0]] + words[1:])
        if any(trigger in corrected for trigger in triggers):
            return True

    return False


class TaskEngine:

    def __init__(self):
        self._intents = self._build_intents()

    def handle(self, text: str) -> str | None:
        t = text.lower().strip()
        for triggers, handler in self._intents:
            if _fuzzy_match(t, triggers):
                try:
                    return handler(t)
                except Exception as e:
                    return f"I tried but something went wrong: {e}"
        return None

    def _build_intents(self) -> list:
        return [

            # ── Time & Date ────────────────────────────────────────────────────
            (["what time", "current time", "tell me the time",
              "what's the time", "time please", "time now", "time"],
             self._get_time),

            (["what date", "today's date", "what day", "which day",
              "what is today", "tell me the date", "current date", "date today"],
             self._get_date),

            (["what year", "which year", "current year"],
             self._get_year),

            (["what month", "current month", "which month"],
             self._get_month),

            # ── Battery & System ───────────────────────────────────────────────
            (["battery", "charge level", "how much charge",
              "power status", "battery percentage", "battry"],
             self._get_battery),

            (["system info", "cpu usage", "ram usage", "memory usage",
              "how is my computer", "computer status", "performance",
              "how much ram", "how much cpu", "processor"],
             self._get_system_info),

            (["disk", "storage", "hard drive", "free space",
              "how much space", "drive space", "disk usage"],
             self._get_disk_info),

            (["ip address", "my ip", "network address", "what is my ip"],
             self._get_ip),

            (["computer name", "pc name", "hostname", "device name"],
             self._get_pc_name),

            (["who am i", "username", "current user", "logged in as"],
             self._get_username),

            (["uptime", "how long running", "running time", "since when"],
             self._get_uptime),

            # ── Screenshot ─────────────────────────────────────────────────────
            (["screenshot", "screen shot", "screenshoot", "screen capture",
              "capture screen", "take a picture of screen", "print screen",
              "capture my screen", "snap screen"],
             self._take_screenshot),

            # ── Clipboard ──────────────────────────────────────────────────────
            (["clear clipboard", "empty clipboard", "wipe clipboard"],
             self._clear_clipboard),

            (["read clipboard", "clipboard content", "what's in clipboard",
              "what did i copy"],
             self._read_clipboard),

            # ── Volume SET to value ────────────────────────────────────────────
            (["volume 1", "volume 2", "volume 3", "volume 4", "volume 5",
              "volume 6", "volume 7", "volume 8", "volume 9", "volume 0",
              "set volume", "volume to"],
             self._volume_set),

            # ── Volume DOWN — must stay above UP ───────────────────────────────
            (["volume down", "decrease volume", "quieter", "turn down",
              "make it quieter", "lower volume", "reduce volume", "sound down",
              "volume decrease", "volume lower", "volume less",
              "turn the volume down", "make volume lower"],
             self._volume_down),

            # ── Volume UP ──────────────────────────────────────────────────────
            (["volume up", "increase volume", "louder", "turn up",
              "make it louder", "raise volume", "higher volume", "sound up",
              "volume increase", "volume higher", "volume more",
              "turn the volume up", "make volume higher"],
             self._volume_up),

            (["unmute", "turn on sound", "restore sound", "unsilence"],
             self._unmute),

            (["mute", "silence", "no sound", "turn off sound", "quiet please"],
             self._mute),

            (["max volume", "full volume", "volume 100", "maximum volume"],
             self._volume_max),

            (["volume 50", "half volume", "medium volume"],
             self._volume_half),

            # ── Brightness SET to value ────────────────────────────────────────
            (["brightness 1", "brightness 2", "brightness 3", "brightness 4",
              "brightness 5", "brightness 6", "brightness 7", "brightness 8",
              "brightness 9", "brightness 0", "set brightness",
              "brightness to", "brightness at"],
             self._brightness_set),

            # ── Brightness DOWN — must stay above UP ───────────────────────────
            (["brightness down", "decrease brightness", "dimmer",
              "make screen dimmer", "less brightness", "dim screen",
              "dim the screen", "lower brightness", "reduce brightness",
              "brightness decrease", "brightness lower", "brightness less",
              "screen dimmer", "make it dim", "turn down brightness",
              "brightness doen", "brightness don", "brightness doe"],
             self._brightness_down),

            # ── Brightness UP ──────────────────────────────────────────────────
            (["brightness up", "increase brightness", "brighter",
              "make screen brighter", "more brightness", "raise brightness",
              "brightness increase", "brightness higher", "brightness more",
              "screen brighter", "make it bright", "turn up brightness"],
             self._brightness_up),

            # ── Camera ─────────────────────────────────────────────────────────
            (["open camera", "start camera", "launch camera", "camera on",
              "turn on camera", "camera please", "webcam", "open webcam"],
             self._open_camera),

            (["close camera", "stop camera", "turn off camera", "camera off"],
             self._close_camera),

            # ── Music ──────────────────────────────────────────────────────────
            (["play music", "play song", "play a song", "start music",
              "music please", "play some music", "put on music",
              "play something", "i want music"],
             self._play_music),

            (["stop music", "pause music", "stop song", "pause song",
              "no music", "turn off music"],
             self._stop_music),

            (["next song", "next track", "skip song", "skip track", "next music"],
             self._next_track),

            # ── Apps ───────────────────────────────────────────────────────────
            (["open notepad", "launch notepad", "notepad please", "start notepad"],
             lambda t: self._open_app("notepad", "Notepad")),

            (["open calculator", "calculator please", "open calc",
              "launch calculator", "i need calculator"],
             lambda t: self._open_app("calc", "Calculator")),

            (["open paint", "launch paint", "ms paint", "drawing app"],
             lambda t: self._open_app("mspaint", "Paint")),

            (["task manager", "show processes", "running processes"],
             lambda t: self._open_app("taskmgr", "Task Manager")),

            (["file explorer", "open files", "browse files", "my computer",
              "open folder", "show files", "open my files"],
             lambda t: self._open_app("explorer", "File Explorer")),

            (["open browser", "open chrome", "open edge", "open firefox",
              "launch browser", "internet browser"],
             self._open_browser),

            (["open word", "microsoft word", "ms word", "open document"],
             lambda t: self._open_app("winword", "Microsoft Word")),

            (["open excel", "microsoft excel", "ms excel", "spreadsheet"],
             lambda t: self._open_app("excel", "Microsoft Excel")),

            (["open powerpoint", "ms powerpoint", "open presentation", "ppt"],
             lambda t: self._open_app("powerpnt", "PowerPoint")),

            (["open vs code", "visual studio code", "vscode", "code editor"],
             lambda t: self._open_app("code", "VS Code")),

            (["open spotify", "launch spotify", "spotify please"],
             lambda t: self._open_app("spotify", "Spotify")),

            (["open whatsapp", "launch whatsapp", "whatsapp please",
              "open whatsaap", "open wassap", "whatsaap"],
             lambda t: self._open_app("whatsapp", "WhatsApp")),

            (["open telegram", "launch telegram"],
             lambda t: self._open_app("telegram", "Telegram")),

            (["open settings", "windows settings", "system settings",
              "control panel"],
             lambda t: self._open_app("ms-settings:", "Settings")),

            (["open cmd", "command prompt", "open terminal", "terminal"],
             lambda t: self._open_app("cmd", "Command Prompt")),

            (["open powershell", "launch powershell"],
             lambda t: self._open_app("powershell", "PowerShell")),

            (["snipping tool", "screen snip", "open snipping"],
             lambda t: self._open_app("SnippingTool", "Snipping Tool")),

            (["open clock", "open alarm", "windows clock"],
             lambda t: self._open_app("ms-clock:", "Clock")),

            (["microsoft store", "windows store", "open store"],
             lambda t: self._open_app("ms-windows-store:", "Microsoft Store")),

            # ── Search ─────────────────────────────────────────────────────────
            (["search for", "google", "look up", "search google",
              "search the web", "find on google"],
             self._search_google),

            (["search youtube", "play on youtube", "youtube search",
              "find on youtube", "open youtube"],
             self._search_youtube),

            (["search wikipedia", "wikipedia", "look on wikipedia"],
             self._search_wikipedia),

            # ── WhatsApp Messaging ─────────────────────────────────────────────
            # Supports: "send message to mom", "message mom", "text mom",
            #           "whatsapp mom", "send to mom", "message to mom"
            (["send message", "send whatsapp", "message to", "text to",
              "whatsapp message", "send to",
              "message mom", "message dad", "message friend",
              "text mom", "text dad", "text friend",
              "whatsapp mom", "whatsapp dad", "whatsapp friend"],
             self._send_whatsapp),

            # ── Timer ──────────────────────────────────────────────────────────
            (["set timer", "start timer", "timer for", "remind me in",
              "countdown", "set alarm for", "alarm in", "alert me in"],
             self._set_timer),

            # ── Weather ────────────────────────────────────────────────────────
            (["weather", "forecast", "temperature outside",
              "will it rain", "is it hot", "is it cold"],
             self._open_weather),

            # ── Keyboard Shortcuts ─────────────────────────────────────────────
            (["copy that", "press copy"],
             lambda t: self._hotkey(["ctrl", "c"], "Copied.")),

            (["paste that", "press paste"],
             lambda t: self._hotkey(["ctrl", "v"], "Pasted.")),

            (["undo that", "press undo"],
             lambda t: self._hotkey(["ctrl", "z"], "Undone.")),

            (["redo that", "press redo"],
             lambda t: self._hotkey(["ctrl", "y"], "Redone.")),

            (["select all", "select everything"],
             lambda t: self._hotkey(["ctrl", "a"], "Selected all.")),

            (["save file", "save document", "save this", "press save"],
             lambda t: self._hotkey(["ctrl", "s"], "Saved.")),

            (["close window", "close this", "close app"],
             lambda t: self._hotkey(["alt", "f4"], "Closing window.")),

            (["minimize window", "minimise window"],
             lambda t: self._hotkey(["win", "down"], "Minimized.")),

            (["maximize window", "maximise window", "full screen"],
             lambda t: self._hotkey(["win", "up"], "Maximized.")),

            (["switch window", "alt tab", "switch app", "next window"],
             lambda t: self._hotkey(["alt", "tab"], "Switching windows.")),

            (["show desktop", "hide windows", "go to desktop"],
             lambda t: self._hotkey(["win", "d"], "Showing desktop.")),

            (["new tab", "open new tab"],
             lambda t: self._hotkey(["ctrl", "t"], "New tab opened.")),

            (["refresh page", "reload page", "press f5"],
             lambda t: (pyautogui.press("f5"), "Refreshed.")[1]),

            # ── Power ──────────────────────────────────────────────────────────
            (["cancel shutdown", "abort shutdown", "stop shutdown"],
             self._cancel_shutdown),

            (["shut down", "shutdown", "turn off computer",
              "power off", "turn off laptop"],
             self._shutdown),

            (["restart", "reboot", "restart computer", "reboot laptop"],
             self._restart),

            (["sleep", "hibernate", "put to sleep", "sleep mode"],
             self._sleep),

            (["lock screen", "lock computer", "lock laptop", "lock my screen"],
             self._lock_screen),

            (["log out", "logout", "sign out"],
             self._logout),

            # ── Fun ────────────────────────────────────────────────────────────
            (["tell me a joke", "say a joke", "joke please", "make me laugh"],
             self._tell_joke),

            (["flip a coin", "heads or tails", "coin flip"],
             self._flip_coin),

            (["roll a dice", "roll dice", "random number", "pick a number"],
             self._roll_dice),
        ]

    # ════════════════════════════════════════════════════════════════════════════
    # Handlers
    # ════════════════════════════════════════════════════════════════════════════

    def _get_time(self, _): return f"The time is {datetime.datetime.now().strftime('%I:%M %p')}."
    def _get_date(self, _): return f"Today is {datetime.datetime.now().strftime('%A, %d %B %Y')}."
    def _get_year(self, _): return f"The current year is {datetime.datetime.now().year}."
    def _get_month(self, _): return f"The current month is {datetime.datetime.now().strftime('%B')}."

    def _get_battery(self, _) -> str:
        b = psutil.sensors_battery()
        if not b: return "I couldn't read the battery on this device."
        pct  = int(b.percent)
        plug = "plugged in" if b.power_plugged else "on battery"
        warn = " Please charge soon!" if not b.power_plugged and pct <= 15 else \
               " Battery is getting low." if not b.power_plugged and pct <= 30 else ""
        return f"Battery is at {pct}%, {plug}.{warn}"

    def _get_system_info(self, _) -> str:
        cpu = psutil.cpu_percent(interval=1)
        ram = psutil.virtual_memory()
        return (f"CPU is at {cpu}% usage. "
                f"RAM is {ram.used//(1024**2)} MB used out of "
                f"{ram.total//(1024**2)} MB, that is {ram.percent}% full.")

    def _get_disk_info(self, _) -> str:
        d = psutil.disk_usage("C:\\")
        return (f"C drive: {d.used//(1024**3)} GB used, "
                f"{d.free//(1024**3)} GB free, {d.total//(1024**3)} GB total.")

    def _get_ip(self, _) -> str:
        import socket
        try: return f"Your local IP address is {socket.gethostbyname(socket.gethostname())}."
        except: return "I couldn't find your IP address."

    def _get_pc_name(self, _) -> str:
        import socket
        return f"Your computer name is {socket.gethostname()}."

    def _get_username(self, _) -> str:
        return f"You are logged in as {os.getlogin()}."

    def _get_uptime(self, _) -> str:
        boot   = datetime.datetime.fromtimestamp(psutil.boot_time())
        uptime = datetime.datetime.now() - boot
        h, rem = divmod(int(uptime.total_seconds()), 3600)
        m = rem // 60
        return f"Your computer has been running for {h} hours and {m} minutes."

    def _take_screenshot(self, _) -> str:
        # Save to Desktop — always exists, no permission issues
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        os.makedirs(desktop, exist_ok=True)
        ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(desktop, f"screenshot_{ts}.png")
        img  = pyautogui.screenshot()
        img.save(path)
        return f"Screenshot saved to your Desktop as screenshot_{ts}.png"

    def _clear_clipboard(self, _) -> str:
        subprocess.run("echo off | clip", shell=True)
        return "Clipboard cleared."

    def _read_clipboard(self, _) -> str:
        try:
            import tkinter as tk
            root = tk.Tk(); root.withdraw()
            text = root.clipboard_get(); root.destroy()
            if text.strip():
                return f"Clipboard has: {text[:100]}{'…' if len(text)>100 else ''}"
            return "Clipboard is empty."
        except: return "I couldn't read the clipboard."

    def _volume_set(self, text: str) -> str:
        match = re.search(r"(\d+)", text)
        if not match:
            return "Please say a number like 'volume 50' or 'set volume to 80'."
        target = max(0, min(100, int(match.group(1))))
        try:
            # Pure PowerShell — sets exact master volume, no library needed
            ps = f"""
$vol = {target / 100.0}
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
[Guid("5CDF2C82-841E-4546-9722-0CF74078229A")]
[InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IAudioEndpointVolume {{
    int _0(); int _1(); int _2(); int _3();
    int SetMasterVolumeLevelScalar(float fLevel, Guid pguidEventContext);
    int _5();
    int GetMasterVolumeLevelScalar(out float pfLevel);
}}
[Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
[InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IMMDeviceEnumerator {{
    int _0();
    int GetDefaultAudioEndpoint(int dataFlow, int role, out IntPtr ppDevice);
}}
[Guid("D666063F-1587-4E43-81F1-B948E807363F")]
[InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IMMDevice {{
    int Activate(ref Guid iid, int dwClsCtx, IntPtr pActivationParams, [MarshalAs(UnmanagedType.IUnknown)] out object ppInterface);
}}
public class AudioHelper {{
    public static void SetVolume(float level) {{
        var enumeratorGuid = new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E");
        var clsid          = new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E");
        Type t = Type.GetTypeFromCLSID(new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E"));
        var enumerator     = (IMMDeviceEnumerator)Activator.CreateInstance(t);
        IntPtr devicePtr;
        enumerator.GetDefaultAudioEndpoint(0, 0, out devicePtr);
        var device = (IMMDevice)Marshal.GetObjectForIUnknown(devicePtr);
        var iid    = new Guid("5CDF2C82-841E-4546-9722-0CF74078229A");
        object volObj;
        device.Activate(ref iid, 23, IntPtr.Zero, out volObj);
        ((IAudioEndpointVolume)volObj).SetMasterVolumeLevelScalar(level, Guid.Empty);
    }}
}}
'@ -ErrorAction Stop
[AudioHelper]::SetVolume($vol)
"""
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                return f"Volume set to {target} percent."
            raise Exception(result.stderr)
        except Exception:
            # Reliable fallback: reset to 0 then step up exactly
            for _ in range(50): pyautogui.press("volumedown")
            for _ in range(round(target / 2)): pyautogui.press("volumeup")
            return f"Volume set to {target} percent."

    def _volume_up(self, _) -> str:
        for _ in range(5): pyautogui.press("volumeup")
        return "Volume increased."

    def _volume_down(self, _) -> str:
        for _ in range(5): pyautogui.press("volumedown")
        return "Volume decreased."

    def _mute(self, _) -> str:
        pyautogui.press("volumemute"); return "Sound muted."

    def _unmute(self, _) -> str:
        pyautogui.press("volumemute"); return "Sound unmuted."

    def _volume_max(self, _) -> str:
        for _ in range(50): pyautogui.press("volumeup")
        return "Volume set to maximum."

    def _volume_half(self, _) -> str:
        for _ in range(50): pyautogui.press("volumedown")
        for _ in range(25): pyautogui.press("volumeup")
        return "Volume set to 50 percent."

    def _brightness_set(self, text: str) -> str:
        match = re.search(r"(\d+)", text)
        if not match:
            return "Please say a number like 'brightness 70' or 'brightness 100'."
        level = max(10, min(100, int(match.group(1))))
        try:
            import screen_brightness_control as sbc
            sbc.set_brightness(level)
            return f"Brightness set to {level} percent."
        except:
            return "I couldn't adjust brightness on this display."

    def _brightness_up(self, _) -> str:
        try:
            import screen_brightness_control as sbc
            sbc.set_brightness(min(100, sbc.get_brightness()[0] + 20))
            return "Brightness increased."
        except: return "I couldn't adjust brightness on this display."

    def _brightness_down(self, _) -> str:
        try:
            import screen_brightness_control as sbc
            sbc.set_brightness(max(10, sbc.get_brightness()[0] - 20))
            return "Brightness decreased."
        except: return "I couldn't adjust brightness on this display."

    def _open_camera(self, _) -> str:
        subprocess.Popen("start microsoft.windows.camera:", shell=True)
        return "Opening camera."

    def _close_camera(self, _) -> str:
        subprocess.run("taskkill /f /im WindowsCamera.exe", shell=True)
        return "Closing camera."

    def _play_music(self, _) -> str:
        files = []
        for ext in ["*.mp3","*.wav","*.flac","*.m4a","*.aac"]:
            files += glob.glob(os.path.join(MUSIC_FOLDER, ext))
        if files:
            os.startfile(files[0])
            return f"Playing {os.path.basename(files[0])}."
        if os.path.exists(MUSIC_FOLDER):
            os.startfile(MUSIC_FOLDER)
        return "Opening your music folder."

    def _stop_music(self, _) -> str:
        pyautogui.press("stop"); return "Stopping music."

    def _next_track(self, _) -> str:
        pyautogui.press("nexttrack"); return "Playing next track."

    def _open_app(self, app: str, name: str) -> str:
        try:
            subprocess.Popen(app, shell=True)
            return f"Opening {name}."
        except: return f"I couldn't open {name}."

    def _open_browser(self, _) -> str:
        webbrowser.open("about:blank"); return "Opening your browser."

    def _search_google(self, text: str) -> str:
        q = re.sub(r"(search for|google|look up|search google|search the web|find on google)","",text).strip()
        if not q: webbrowser.open("https://www.google.com"); return "Opening Google."
        webbrowser.open(f"https://www.google.com/search?q={q.replace(' ','+')}") 
        return f"Searching Google for {q}."

    def _search_youtube(self, text: str) -> str:
        q = re.sub(r"(search youtube|play on youtube|youtube search|find on youtube|open youtube)","",text).strip()
        if not q: webbrowser.open("https://www.youtube.com"); return "Opening YouTube."
        webbrowser.open(f"https://www.youtube.com/results?search_query={q.replace(' ','+')}") 
        return f"Searching YouTube for {q}."

    def _search_wikipedia(self, text: str) -> str:
        q = re.sub(r"(search wikipedia|wikipedia|look on wikipedia)","",text).strip()
        if not q: webbrowser.open("https://www.wikipedia.org"); return "Opening Wikipedia."
        webbrowser.open(f"https://en.wikipedia.org/wiki/Special:Search?search={q.replace(' ','+')}") 
        return f"Opening Wikipedia for {q}."

    def _open_weather(self, _) -> str:
        webbrowser.open("https://wttr.in"); return "Opening weather. This needs internet."

    def _send_whatsapp(self, text: str) -> str:
        name = next((c for c in WHATSAPP_CONTACTS if c in text), None)
        if not name:
            contacts = ", ".join(WHATSAPP_CONTACTS.keys())
            return f"Who should I message? I know: {contacts}."
        number = WHATSAPP_CONTACTS[name]
        os.system(f"start whatsapp://send?phone={number}")
        return f"Opening WhatsApp chat with {name}."

    def _set_timer(self, text: str) -> str:
        match = re.search(r"(\d+)\s*(hour|minute|second|hr|min|sec)", text)
        if not match: return "Please say something like 'set timer for 5 minutes'."
        value = int(match.group(1))
        unit  = match.group(2)
        if unit.startswith("h"):   seconds, label = value*3600, f"{value} hour{'s' if value>1 else ''}"
        elif unit.startswith("m"): seconds, label = value*60,   f"{value} minute{'s' if value>1 else ''}"
        else:                      seconds, label = value,       f"{value} second{'s' if value>1 else ''}"

        def _fire():
            import time; time.sleep(seconds)
            msg = f"Timer done! Your {label} are up."
            print(f"\n⏰  {msg}\n")
            if _speak_callback: _speak_callback(msg)

        threading.Thread(target=_fire, daemon=True).start()
        return f"Timer set for {label}. I'll alert you when done."

    def _hotkey(self, keys, msg):
        pyautogui.hotkey(*keys); return msg

    def _shutdown(self, _) -> str:
        subprocess.run(["shutdown","/s","/t","10"], shell=True)
        return "Shutting down in 10 seconds. Say cancel shutdown to stop."

    def _cancel_shutdown(self, _) -> str:
        subprocess.run(["shutdown","/a"], shell=True); return "Shutdown cancelled."

    def _restart(self, _) -> str:
        subprocess.run(["shutdown","/r","/t","10"], shell=True); return "Restarting in 10 seconds."

    def _sleep(self, _) -> str:
        subprocess.run(["rundll32.exe","powrprof.dll,SetSuspendState","0,1,0"], shell=True)
        return "Putting the computer to sleep."

    def _lock_screen(self, _) -> str:
        subprocess.run(["rundll32.exe","user32.dll,LockWorkStation"], shell=True); return "Screen locked."

    def _logout(self, _) -> str:
        subprocess.run(["shutdown","/l"], shell=True); return "Logging out."

    def _tell_joke(self, _) -> str:
        import random
        jokes = [
            "Why don't scientists trust atoms? Because they make up everything!",
            "Why did the computer go to the doctor? Because it had a virus!",
            "Why do programmers prefer dark mode? Because light attracts bugs!",
            "What do you call a computer that sings? A Dell.",
            "I told my PC I needed a break. Now it won't stop sending me Kit Kat ads.",
        ]
        return random.choice(jokes)

    def _flip_coin(self, _) -> str:
        import random; return f"I flipped a coin… it's {random.choice(['Heads','Tails'])}!"

    def _roll_dice(self, _) -> str:
        import random; return f"I rolled a dice… you got {random.randint(1,6)}!"