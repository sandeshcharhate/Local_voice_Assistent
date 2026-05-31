"""
main.py — Entry point for Aria (Fully Offline Voice Assistant)

Run:
    python main.py           # voice mode
    python main.py --text    # text mode (type instead of speak)
    python main.py --session work   # resume a named session
"""

import argparse
import sys

from config import ASSISTANT_NAME, EXIT_PHRASES
from task_engine import TaskEngine, set_speak_callback
from voice_engine import VoiceEngine
from memory import Memory

CYAN   = "\033[96m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

META_COMMANDS = {
    "history": lambda m, v: print(m.summary()),
    "clear":   lambda m, v: (m.clear(), v.speak("Memory cleared.")),
    "help":    lambda m, v: print_help(),
}


def print_banner():
    print(f"""
{CYAN}{BOLD}
  ╔══════════════════════════════════════════════════╗
  ║   🎙️  {ASSISTANT_NAME} — Offline Voice Assistant          ║
  ║       100% local · No internet · No API key      ║
  ╚══════════════════════════════════════════════════╝
{RESET}""")


def print_help():
    categories = [
        ("⏰ Time & Date", [
            "what time is it / tell me the time / time now",
            "what is today's date / what day is it",
            "what year / what month",
        ]),
        ("🔋 System Info", [
            "battery status / how much charge / battery percentage",
            "system info / cpu usage / ram usage",
            "disk info / free space / storage",
            "ip address / computer name / username / uptime",
        ]),
        ("📸 Screen & Clipboard", [
            "take screenshot / capture screen",
            "clear clipboard / read clipboard",
        ]),
        ("🔊 Volume", [
            "volume up / louder / increase volume",
            "volume down / quieter / decrease volume",
            "mute / unmute / max volume / half volume",
        ]),
        ("💡 Brightness", [
            "brightness up / brighter / increase brightness",
            "brightness down / dimmer / decrease brightness",
        ]),
        ("🎵 Media", [
            "play music / play a song / start music",
            "stop music / next song / next track",
            "open camera / start camera / webcam",
        ]),
        ("🖥️ Open Apps", [
            "open notepad / calculator / paint / task manager",
            "open file explorer / browser / vs code",
            "open word / excel / powerpoint / spotify",
            "open whatsapp / telegram / settings / cmd",
            "open snipping tool / clock / store",
        ]),
        ("🔍 Search", [
            "search for <anything> / google <topic>",
            "search youtube <topic> / play on youtube",
            "what is <topic> / who is <name> / define <word>",
        ]),
        ("💬 Messaging", [
            "send message to mom / send whatsapp to dad",
        ]),
        ("⌨️ Keyboard Shortcuts", [
            "copy / paste / undo / redo / save",
            "select all / close window / minimize / maximize",
            "switch window / show desktop / new tab / refresh",
        ]),
        ("⏱️ Timer", [
            "set timer for 5 minutes / remind me in 30 seconds",
            "alarm in 1 hour",
        ]),
        ("⚡ Power", [
            "shut down / restart / sleep / lock screen / log out",
            "cancel shutdown",
        ]),
        ("😄 Fun", [
            "tell me a joke / flip a coin / roll a dice",
        ]),
        ("🧠 Assistant", [
            "history — show conversation log",
            "clear   — wipe memory",
            "help    — show this menu",
            "goodbye / bye / exit — quit",
        ]),
    ]

    print(f"\n{CYAN}{'─'*56}")
    print(f"  {ASSISTANT_NAME} — Full Command List  (say it naturally!)")
    print(f"{'─'*56}{RESET}")
    for category, commands in categories:
        print(f"\n  {BOLD}{category}{RESET}")
        for cmd in commands:
            print(f"    {YELLOW}•{RESET} {cmd}")
    print(f"\n{CYAN}{'─'*56}{RESET}\n")
    print(f"  💡 Tip: You don't need exact words. Say it naturally!")
    print(f"     e.g. {YELLOW}\"can you open the calculator for me\"{RESET} works fine.\n")


def process(text: str, tasks: TaskEngine, memory: Memory, voice: VoiceEngine) -> bool:
    t = text.strip().lower()

    # Exit?
    if any(phrase in t for phrase in EXIT_PHRASES):
        msg = "Goodbye! Have a great day!"
        print(f"\n{GREEN}{ASSISTANT_NAME}: {msg}{RESET}\n")
        voice.speak(msg)
        return False

    # Meta commands
    for cmd, action in META_COMMANDS.items():
        if t == cmd:
            action(memory, voice)
            return True

    # Task engine
    reply = tasks.handle(text)

    if reply is None:
        reply = (
            "I didn't recognise that command. "
            "Try saying 'help' to see everything I can do."
        )

    print(f"{GREEN}{ASSISTANT_NAME}:{RESET} {reply}")
    voice.speak(reply)
    memory.add("user", text)
    memory.add("assistant", reply)
    return True


def voice_loop(tasks, memory, voice):
    greeting = (
        f"Hi! I'm {ASSISTANT_NAME}, your offline assistant. "
        "Say help to hear all my commands."
    )
    print(f"\n{GREEN}{ASSISTANT_NAME}: {greeting}{RESET}\n")
    voice.speak(greeting)

    while True:
        text = voice.listen()
        if not text:
            continue
        if not process(text, tasks, memory, voice):
            break


def text_loop(tasks, memory, voice):
    greeting = f"Hi! I'm {ASSISTANT_NAME}. Type a command or 'help'.\n"
    print(f"\n{GREEN}{ASSISTANT_NAME}: {greeting}{RESET}")

    while True:
        try:
            text = input(f"{YELLOW}You:{RESET} ").strip()
        except (KeyboardInterrupt, EOFError):
            process("goodbye", tasks, memory, voice)
            break
        if not text:
            continue
        if not process(text, tasks, memory, voice):
            break


def main():
    parser = argparse.ArgumentParser(description=f"{ASSISTANT_NAME} — Offline Voice Assistant")
    parser.add_argument("--text",    action="store_true", help="Keyboard mode instead of mic")
    parser.add_argument("--session", type=str, default=None, help="Resume a named session")
    args = parser.parse_args()

    print_banner()
    print_help()

    voice  = VoiceEngine()
    memory = Memory(session_id=args.session)
    tasks  = TaskEngine()
    set_speak_callback(voice.speak)

    try:
        if args.text:
            text_loop(tasks, memory, voice)
        else:
            voice_loop(tasks, memory, voice)
    except KeyboardInterrupt:
        print(f"\n\n{CYAN}Session ended.{RESET}\n")
        sys.exit(0)


if __name__ == "__main__":
    main()
