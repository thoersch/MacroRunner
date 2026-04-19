"""
input_engine.py
---------------
Keyboard input strategies, tried in order until one confirms focus:

  1. AllowSetForegroundWindow trick  — grants our process permission to steal focus
  2. keybd_event (legacy Win32)      — older API, more permissive than SendInput
  3. SendInput with scan codes       — hardware-level, works with DirectInput games

All three briefly bring the game window to the foreground, send the input,
then restore the previous foreground window.
"""

import ctypes
import ctypes.wintypes
import time
import threading

user32   = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# ── VK codes ──────────────────────────────────────────────────────────────

VK = {
    'enter':     0x0D,
    'return':    0x0D,
    'space':     0x20,
    'backspace': 0x08,
    'tab':       0x09,
    'escape':    0x1B,
    'esc':       0x1B,
    'shift':     0x10,
    'ctrl':      0x11,
    'alt':       0x12,
    'f1':  0x70, 'f2':  0x71, 'f3':  0x72, 'f4':  0x73,
    'f5':  0x74, 'f6':  0x75, 'f7':  0x76, 'f8':  0x77,
    'f9':  0x78, 'f10': 0x79, 'f11': 0x7A, 'f12': 0x7B,
    '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
    '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
    'a': 0x41, 'b': 0x42, 'c': 0x43, 'd': 0x44, 'e': 0x45,
    'f': 0x46, 'g': 0x47, 'h': 0x48, 'i': 0x49, 'j': 0x4A,
    'k': 0x4B, 'l': 0x4C, 'm': 0x4D, 'n': 0x4E, 'o': 0x4F,
    'p': 0x50, 'q': 0x51, 'r': 0x52, 's': 0x53, 't': 0x54,
    'u': 0x55, 'v': 0x56, 'w': 0x57, 'x': 0x58, 'y': 0x59,
    'z': 0x5A,
}

SCAN = {
    'escape': 0x01,
    '1': 0x02, '2': 0x03, '3': 0x04, '4': 0x05, '5': 0x06,
    '6': 0x07, '7': 0x08, '8': 0x09, '9': 0x0A, '0': 0x0B,
    'backspace': 0x0E, 'tab': 0x0F,
    'q': 0x10, 'w': 0x11, 'e': 0x12, 'r': 0x13, 't': 0x14,
    'y': 0x15, 'u': 0x16, 'i': 0x17, 'o': 0x18, 'p': 0x19,
    'a': 0x1E, 's': 0x1F, 'd': 0x20, 'f': 0x21, 'g': 0x22,
    'h': 0x23, 'j': 0x24, 'k': 0x25, 'l': 0x26,
    'enter': 0x1C, 'return': 0x1C,
    'shift': 0x2A,
    'z': 0x2C, 'x': 0x2D, 'c': 0x2E, 'v': 0x2F, 'b': 0x30,
    'n': 0x31, 'm': 0x32,
    'space': 0x39,
    'f1':  0x3B, 'f2':  0x3C, 'f3':  0x3D, 'f4':  0x3E,
    'f5':  0x3F, 'f6':  0x40, 'f7':  0x41, 'f8':  0x42,
    'f9':  0x43, 'f10': 0x44, 'f11': 0x57, 'f12': 0x58,
}

def _vk_for_char(ch):
    """
    Ask Windows for the VK code + shift state needed to produce character ch.
    Returns (vk, needs_shift) or (None, False) if not mappable.
    VkKeyScanW returns low byte = VK, high byte = shift state (1 = shift required).
    """
    result = user32.VkKeyScanW(ord(ch))
    if result == -1:
        return None, False
    vk          = result & 0xFF
    shift_state = (result >> 8) & 0xFF
    needs_shift = bool(shift_state & 0x01)
    return vk, needs_shift

# ── ctypes structs for SendInput ──────────────────────────────────────────

KEYEVENTF_KEYUP    = 0x0002
KEYEVENTF_SCANCODE = 0x0008
INPUT_KEYBOARD     = 1

class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ('wVk',         ctypes.wintypes.WORD),
        ('wScan',       ctypes.wintypes.WORD),
        ('dwFlags',     ctypes.wintypes.DWORD),
        ('time',        ctypes.wintypes.DWORD),
        ('dwExtraInfo', ctypes.POINTER(ctypes.c_ulong)),
    ]

class _INPUTunion(ctypes.Union):
    _fields_ = [('ki', KEYBDINPUT)]

class INPUT(ctypes.Structure):
    _fields_ = [('type', ctypes.wintypes.DWORD), ('_input', _INPUTunion)]


# ── Focus management ──────────────────────────────────────────────────────

def _get_fg():
    return user32.GetForegroundWindow()

def _force_foreground(hwnd):
    """
    Aggressively set hwnd as foreground window.
    Uses multiple techniques to work around Windows focus-steal protection.
    Returns True if we confirmed focus was granted.
    """
    if not hwnd:
        return False

    current_fg = _get_fg()
    if current_fg == hwnd:
        return True  # already focused

    # Technique 1: AllowSetForegroundWindow — tell Windows our process is allowed
    pid = ctypes.c_ulong(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    user32.AllowSetForegroundWindow(pid.value)

    # Technique 2: AttachThreadInput — link our input queue to the target
    fg_tid  = user32.GetWindowThreadProcessId(current_fg, None)
    tgt_tid = user32.GetWindowThreadProcessId(hwnd, None)
    cur_tid = kernel32.GetCurrentThreadId()

    attached_fg  = False
    attached_cur = False
    if fg_tid and fg_tid != cur_tid:
        user32.AttachThreadInput(cur_tid, fg_tid, True)
        attached_fg = True
    if tgt_tid and tgt_tid != cur_tid:
        user32.AttachThreadInput(cur_tid, tgt_tid, True)
        attached_cur = True

    # Technique 3: BringWindowToTop + SetForegroundWindow + SetFocus
    user32.ShowWindow(hwnd, 9)       # SW_RESTORE (un-minimize)
    user32.BringWindowToTop(hwnd)
    user32.SetActiveWindow(hwnd)
    user32.SetForegroundWindow(hwnd)

    # Give the OS a moment to process
    time.sleep(0.15)

    # Verify
    got_focus = (_get_fg() == hwnd)

    # Detach
    if attached_fg:
        user32.AttachThreadInput(cur_tid, fg_tid, False)
    if attached_cur:
        user32.AttachThreadInput(cur_tid, tgt_tid, False)

    return got_focus

def _restore_foreground(hwnd):
    if hwnd and hwnd != _get_fg():
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.05)


# ── Strategy 1: keybd_event (legacy, most permissive) ────────────────────

def _keybd_press(vk):
    ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.05)
    ctypes.windll.user32.keybd_event(vk, 0, 2, 0)  # KEYEVENTF_KEYUP = 2
    time.sleep(0.03)

def _vk_for_char(ch):
    result = user32.VkKeyScanW(ord(ch))
    if result == -1:
        return None, False
    vk          = result & 0xFF
    shift_state = (result >> 8) & 0xFF
    needs_shift = bool(shift_state & 0x01)
    return vk, needs_shift

def _keybd_type(text):
    for ch in text:
        vk, needs_shift = _vk_for_char(ch)
        if vk is None:
            continue
        if needs_shift:
            ctypes.windll.user32.keybd_event(VK['shift'], 0, 0, 0)
            time.sleep(0.02)
        _keybd_press(vk)
        if needs_shift:
            ctypes.windll.user32.keybd_event(VK['shift'], 0, 2, 0)
            time.sleep(0.03)


# ── Strategy 2: SendInput with scan codes ────────────────────────────────

def _si_send(scan, flags):
    extra = ctypes.c_ulong(0)
    ki    = KEYBDINPUT(0, scan, flags, 0, ctypes.pointer(extra))
    inp   = INPUT(INPUT_KEYBOARD, _INPUTunion(ki=ki))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))

def _si_press(scan):
    _si_send(scan, KEYEVENTF_SCANCODE)
    time.sleep(0.05)
    _si_send(scan, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP)
    time.sleep(0.03)

def _si_type(text):
    for ch in text:
        if ch in SHIFT_CHARS:
            base  = SHIFT_MAP.get(ch, ch.lower())
            bscan = SCAN.get(base)
            if bscan is None:
                continue
            _si_send(SCAN['shift'], KEYEVENTF_SCANCODE)
            time.sleep(0.02)
            _si_press(bscan)
            _si_send(SCAN['shift'], KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP)
            time.sleep(0.03)
        elif ch == ' ':
            _si_press(SCAN['space'])
        else:
            sc = SCAN.get(ch.lower())
            if sc:
                _si_press(sc)


# ── Public InputEngine ────────────────────────────────────────────────────

class InputEngine:
    """
    Sends input to a target window using the most reliable method available.

    If hwnd is set, briefly brings the game window to front, sends input,
    then returns focus to the macro runner window.
    """

    def __init__(self, hwnd=None):
        self.hwnd = hwnd
        self.log_fn = None          # set to a callable(str) for debug output
        self._lock  = threading.Lock()

    def _log(self, msg):
        if self.log_fn:
            self.log_fn(msg)

    def _with_focus(self, fn):
        with self._lock:
            prev = _get_fg()

            if self.hwnd:
                ok = _force_foreground(self.hwnd)
                self._log(f"[input] focus granted: {ok}  fg={_get_fg():#010x}  target={self.hwnd:#010x}")
                if not ok:
                    self._log("[input] WARNING: could not steal focus — inputs may miss")
            try:
                fn()
            finally:
                if self.hwnd and prev:
                    _restore_foreground(prev)

    def press_key(self, key: str):
        key = key.lower().strip()
        vk  = VK.get(key)
        sc  = SCAN.get(key)
        if vk is None and sc is None:
            self._log(f"[input] unknown key: '{key}'")
            return
        self._log(f"[input] press_key '{key}'  vk={vk}  sc={sc}")

        def _do():
            # Try keybd_event first (most game-compatible), fallback to SendInput
            if vk:
                _keybd_press(vk)
            elif sc:
                _si_press(sc)

        self._with_focus(_do)

    def type_string(self, text: str):
        self._log(f"[input] type_string '{text}'")
        self._with_focus(lambda: _keybd_type(text))

    def send_chat_command(self, command: str):
        self._log(f"[input] chat_command '{command}'")
        self.press_key('enter')
        time.sleep(0.2)
        self.type_string(command)
        time.sleep(0.15)
        self.press_key('enter')