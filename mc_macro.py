#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Minecraft 掛機小工具
- 重複操作:左鍵 / 右鍵 / 蹲下 / 跳躍 / 前進 / 自訂按鍵,可設定連點或持續按住
- 錄製回放:記錄一段時間內的鍵盤與滑鼠按鍵操作,然後重複執行
- 背景模式:直接把操作送到 Minecraft 視窗,遊戲不必在最前面(需先按 F3+P 關閉失焦暫停)

熱鍵(在遊戲中也有效):
  F6  開始/停止 重複操作
  F8  開始/停止 錄製
  F9  開始/停止 回放
  F10 全部停止
"""

import ctypes
import ctypes.wintypes as wt
import json
import os
import queue
import random
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from pynput import keyboard, mouse

# ---------------------------------------------------------------------------
# Win32 SendInput(用掃描碼送出,遊戲才收得到)
# ---------------------------------------------------------------------------
user32 = ctypes.WinDLL("user32", use_last_error=True)

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
MOUSEEVENTF_WHEEL = 0x0800

ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]


user32.SendInput.argtypes = (wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = wt.UINT
user32.MapVirtualKeyW.argtypes = (wt.UINT, wt.UINT)
user32.MapVirtualKeyW.restype = wt.UINT
user32.VkKeyScanW.argtypes = (wt.WCHAR,)
user32.VkKeyScanW.restype = ctypes.c_short

WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
user32.EnumWindows.argtypes = (WNDENUMPROC, wt.LPARAM)
user32.GetClassNameW.argtypes = (wt.HWND, wt.LPWSTR, ctypes.c_int)
user32.GetWindowTextW.argtypes = (wt.HWND, wt.LPWSTR, ctypes.c_int)
user32.IsWindowVisible.argtypes = (wt.HWND,)
user32.IsWindow.argtypes = (wt.HWND,)
user32.GetForegroundWindow.restype = wt.HWND
user32.GetClientRect.argtypes = (wt.HWND, ctypes.POINTER(wt.RECT))
user32.ClientToScreen.argtypes = (wt.HWND, ctypes.POINTER(wt.POINT))
user32.PostMessageW.argtypes = (wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

EXTENDED_VKS = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E,
                0x5B, 0x5C, 0x6F, 0x90, 0xA3, 0xA5}

# 滑鼠按鍵: (按下旗標, 放開旗標)
MOUSE_FLAGS = {
    "mouse_left": (0x0002, 0x0004),
    "mouse_right": (0x0008, 0x0010),
    "mouse_middle": (0x0020, 0x0040),
}

# ---------------------------------------------------------------------------
# 按鍵名稱
# ---------------------------------------------------------------------------
VK_F6, VK_F8, VK_F9, VK_F10 = 0x75, 0x77, 0x78, 0x79
HOTKEYS = {VK_F6, VK_F8, VK_F9, VK_F10}

VK_NAMES = {
    0x08: "backspace", 0x09: "tab", 0x0D: "enter", 0x10: "shift", 0x11: "ctrl",
    0x12: "alt", 0x14: "capslock", 0x1B: "esc", 0x20: "space", 0x21: "pageup",
    0x22: "pagedown", 0x23: "end", 0x24: "home", 0x25: "arrow_left",
    0x26: "arrow_up", 0x27: "arrow_right", 0x28: "arrow_down", 0x2D: "insert",
    0x2E: "delete", 0xA0: "lshift", 0xA1: "rshift", 0xA2: "lctrl",
    0xA3: "rctrl", 0xA4: "lalt", 0xA5: "ralt",
}
for _i in range(24):
    VK_NAMES[0x70 + _i] = f"f{_i + 1}"
for _c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    VK_NAMES[ord(_c)] = _c.lower()
for _i in range(10):
    VK_NAMES[0x60 + _i] = f"num{_i}"

NAME_TO_VK = {v: k for k, v in VK_NAMES.items()}
NAME_TO_VK.update({"shift": 0xA0, "ctrl": 0xA2, "alt": 0xA4, "空白": 0x20,
                   "空白鍵": 0x20, "escape": 0x1B, "return": 0x0D})

MOUSE_ALIASES = {
    "左鍵": "mouse_left", "mouse_left": "mouse_left", "lmb": "mouse_left",
    "右鍵": "mouse_right", "mouse_right": "mouse_right", "rmb": "mouse_right",
    "中鍵": "mouse_middle", "mouse_middle": "mouse_middle", "mmb": "mouse_middle",
}
MOUSE_DISPLAY = {"mouse_left": "左鍵", "mouse_right": "右鍵", "mouse_middle": "中鍵"}


def parse_button(text):
    """把使用者輸入的文字轉成按鍵(滑鼠字串或 VK 整數)。"""
    t = text.strip()
    if not t:
        raise ValueError("按鍵不可為空")
    low = t.lower()
    if low in MOUSE_ALIASES:
        return MOUSE_ALIASES[low]
    if low in NAME_TO_VK:
        vk = NAME_TO_VK[low]
    elif len(t) == 1:
        r = user32.VkKeyScanW(t)
        if r == -1:
            raise ValueError(f"無法辨識的按鍵:{text}")
        vk = r & 0xFF
    elif low.startswith("vk"):
        try:
            vk = int(low[2:], 16)
        except ValueError:
            raise ValueError(f"無法辨識的按鍵:{text}")
    else:
        raise ValueError(f"無法辨識的按鍵:{text}")
    if vk in HOTKEYS:
        raise ValueError("F6 / F8 / F9 / F10 是本程式熱鍵,不能當作操作按鍵")
    return vk


def button_name(b):
    if isinstance(b, str):
        return MOUSE_DISPLAY.get(b, b)
    if b in VK_NAMES:
        return VK_NAMES[b]
    ch = user32.MapVirtualKeyW(b, 2) & 0xFFFF
    if ch:
        return chr(ch).lower()
    return f"vk{b:02x}"


def key_to_vk(key):
    if isinstance(key, keyboard.Key):
        return key.value.vk
    if getattr(key, "vk", None) is not None:
        return key.vk
    if getattr(key, "char", None):
        r = user32.VkKeyScanW(key.char)
        if r != -1:
            return r & 0xFF
    return None


# ---------------------------------------------------------------------------
# 輸入送出器
# ---------------------------------------------------------------------------
class InputSender:
    def __init__(self):
        self.lock = threading.Lock()
        self.held = set()

    @staticmethod
    def _send(inp):
        user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def _key(self, vk, up):
        scan = user32.MapVirtualKeyW(vk, 0)
        flags = KEYEVENTF_KEYUP if up else 0
        if scan:
            flags |= KEYEVENTF_SCANCODE
            if vk in EXTENDED_VKS:
                flags |= KEYEVENTF_EXTENDEDKEY
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.u.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
        self._send(inp)

    def _mouse(self, flags, data=0):
        inp = INPUT(type=INPUT_MOUSE)
        inp.u.mi = MOUSEINPUT(dx=0, dy=0, mouseData=data & 0xFFFFFFFF,
                              dwFlags=flags, time=0, dwExtraInfo=0)
        self._send(inp)

    def press(self, b):
        with self.lock:
            self.held.add(b)
            if isinstance(b, str):
                self._mouse(MOUSE_FLAGS[b][0])
            else:
                self._key(b, False)

    def release(self, b):
        with self.lock:
            self.held.discard(b)
            if isinstance(b, str):
                self._mouse(MOUSE_FLAGS[b][1])
            else:
                self._key(b, True)

    def scroll(self, dy):
        with self.lock:
            self._mouse(MOUSEEVENTF_WHEEL, int(dy) * 120)

    def release_all(self):
        for b in list(self.held):
            self.release(b)

    def close(self):
        pass


# ---------------------------------------------------------------------------
# 背景輸入:直接把訊息送到 Minecraft 視窗,視窗不必在最前面
# ---------------------------------------------------------------------------
WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x0100, 0x0101, 0x0104, 0x0105
WM_MOUSEWHEEL = 0x020A
# 滑鼠按鍵: (按下訊息, 放開訊息, MK_ 旗標)
MOUSE_MSGS = {
    "mouse_left": (0x0201, 0x0202, 0x0001),
    "mouse_right": (0x0204, 0x0205, 0x0002),
    "mouse_middle": (0x0207, 0x0208, 0x0010),
}
GENERIC_VK = {0xA0: 0x10, 0xA1: 0x10, 0xA2: 0x11, 0xA3: 0x11, 0xA4: 0x12, 0xA5: 0x12}


def list_game_windows():
    """列出可能是 Minecraft 的視窗:[(hwnd, 標題)],GLFW 視窗(Java 版)排前面。"""
    found = []

    @WNDENUMPROC
    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        cls = ctypes.create_unicode_buffer(256)
        title = ctypes.create_unicode_buffer(512)
        user32.GetClassNameW(hwnd, cls, 256)
        user32.GetWindowTextW(hwnd, title, 512)
        is_glfw = cls.value.startswith("GLFW")
        if title.value and (is_glfw or ("minecraft" in title.value.lower() and cls.value != "TkTopLevel")):
            found.append((0 if is_glfw else 1, hwnd, title.value))
        return True

    user32.EnumWindows(cb, 0)
    found.sort(key=lambda x: x[0])
    return [(h, t) for _, h, t in found]


class BackgroundSender:
    """用 PostMessage 送到指定視窗。Minecraft 失去焦點時會自動放開所有按鍵,
    所以這裡會偵測焦點變化,並把仍應按住的鍵重新按下。"""

    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.lock = threading.Lock()
        self.held = set()
        self._closed = threading.Event()
        threading.Thread(target=self._watch_focus, daemon=True).start()

    def _post(self, msg, wp, lp):
        user32.PostMessageW(self.hwnd, msg, wp, ctypes.c_ssize_t(lp).value)

    def _key(self, vk, up):
        gvk = GENERIC_VK.get(vk, vk)
        scan = user32.MapVirtualKeyW(vk, 0) & 0xFF
        lp = 1 | (scan << 16)
        if vk in EXTENDED_VKS:
            lp |= 1 << 24
        if up:
            lp |= (1 << 30) | (1 << 31)
        if gvk == 0x12:
            msg = WM_SYSKEYUP if up else WM_SYSKEYDOWN
        else:
            msg = WM_KEYUP if up else WM_KEYDOWN
        self._post(msg, gvk, lp)

    def _center(self, screen=False):
        rc = wt.RECT()
        user32.GetClientRect(self.hwnd, ctypes.byref(rc))
        pt = wt.POINT(rc.right // 2, rc.bottom // 2)
        if screen:
            user32.ClientToScreen(self.hwnd, ctypes.byref(pt))
        return ((pt.y & 0xFFFF) << 16) | (pt.x & 0xFFFF)

    def press(self, b):
        with self.lock:
            self.held.add(b)
            if isinstance(b, str):
                down, _, mk = MOUSE_MSGS[b]
                self._post(down, mk, self._center())
            else:
                self._key(b, False)

    def release(self, b):
        with self.lock:
            self.held.discard(b)
            if isinstance(b, str):
                self._post(MOUSE_MSGS[b][1], 0, self._center())
            else:
                self._key(b, True)

    def scroll(self, dy):
        with self.lock:
            self._post(WM_MOUSEWHEEL, ((int(dy) * 120) & 0xFFFF) << 16, self._center(True))

    def release_all(self):
        for b in list(self.held):
            self.release(b)

    def close(self):
        self._closed.set()

    def _is_fg(self):
        return (user32.GetForegroundWindow() or 0) == self.hwnd

    def _watch_focus(self):
        was_fg = self._is_fg()
        while not self._closed.wait(0.1):
            fg = self._is_fg()
            if was_fg and not fg:
                time.sleep(0.05)
                for b in list(self.held):
                    if self._closed.is_set():
                        break
                    self.press(b)
            was_fg = fg


# ---------------------------------------------------------------------------
# 重複操作
# ---------------------------------------------------------------------------
MODE_CLICK = "連點"
MODE_HOLD = "持續按住"
MODES = [MODE_CLICK, MODE_HOLD]


class RepeatRunner:
    def __init__(self, sender, tasks, jitter_ms, duration_s, on_done):
        self.sender = sender
        self.tasks = tasks
        self.jitter = jitter_ms
        self.duration = duration_s
        self.on_done = on_done
        self.stop_event = threading.Event()

    def start(self):
        threading.Thread(target=self._monitor, daemon=True).start()

    def stop(self):
        self.stop_event.set()

    def _task(self, b, hold_mode, hold_ms, interval_ms):
        se = self.sender
        if hold_mode:
            se.press(b)
            self.stop_event.wait()
            se.release(b)
            return
        while not self.stop_event.is_set():
            se.press(b)
            self.stop_event.wait(hold_ms / 1000)
            se.release(b)
            wait = interval_ms + random.uniform(-self.jitter, self.jitter)
            if self.stop_event.wait(max(1, wait) / 1000):
                break

    def _monitor(self):
        threads = [threading.Thread(target=self._task, args=t, daemon=True) for t in self.tasks]
        for th in threads:
            th.start()
        self.stop_event.wait(self.duration if self.duration > 0 else None)
        self.stop_event.set()
        for th in threads:
            th.join(timeout=2)
        self.sender.release_all()
        self.sender.close()
        self.on_done()


# ---------------------------------------------------------------------------
# 錄製 / 回放
# ---------------------------------------------------------------------------
class Recorder:
    def __init__(self):
        self.lock = threading.Lock()
        self.active = False
        self.events = []
        self.pressed = set()
        self.t0 = 0.0
        self.record_scroll = True

    def start(self, record_scroll):
        with self.lock:
            self.events = []
            self.pressed = set()
            self.record_scroll = record_scroll
            self.t0 = time.perf_counter()
            self.active = True

    def add(self, kind, val):
        with self.lock:
            if not self.active:
                return
            if kind == "down":
                if val in self.pressed:  # 忽略按住時的自動重複
                    return
                self.pressed.add(val)
            elif kind == "up":
                if val not in self.pressed:
                    return
                self.pressed.discard(val)
            elif kind == "scroll" and not self.record_scroll:
                return
            self.events.append([round(time.perf_counter() - self.t0, 4), kind, val])

    def stop(self, trim_click=False):
        with self.lock:
            if not self.active:
                return None
            self.active = False
            dur = time.perf_counter() - self.t0
            # 用介面按鈕停止時,去掉最後那一下點擊「停止」按鈕的動作
            if trim_click and self.events and self.events[-1][1:] == ["down", "mouse_left"]:
                self.events.pop()
                self.pressed.discard("mouse_left")
            for v in list(self.pressed):
                self.events.append([round(dur, 4), "up", v])
            return {"duration": round(dur, 4), "events": self.events}


class Player:
    def __init__(self, sender, macro, loops, gap_s, speed, on_progress, on_done):
        self.sender = sender
        self.events = macro["events"]
        self.duration = max(macro["duration"], 0.05)
        self.loops = loops
        self.gap = gap_s
        self.speed = speed
        self.on_progress = on_progress
        self.on_done = on_done
        self.stop_event = threading.Event()

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self.stop_event.set()

    def _run(self):
        se = self.stop_event
        try:
            i = 0
            while not se.is_set() and (self.loops == 0 or i < self.loops):
                i += 1
                self.on_progress(i)
                start = time.perf_counter()
                for t, kind, val in self.events:
                    d = start + t / self.speed - time.perf_counter()
                    if d > 0 and se.wait(d):
                        break
                    if se.is_set():
                        break
                    if kind == "down":
                        self.sender.press(val)
                    elif kind == "up":
                        self.sender.release(val)
                    elif kind == "scroll":
                        self.sender.scroll(val)
                else:
                    d = start + self.duration / self.speed - time.perf_counter()
                    if d > 0:
                        se.wait(d)
                self.sender.release_all()
                if se.is_set():
                    break
                if (self.loops == 0 or i < self.loops) and self.gap > 0 and se.wait(self.gap):
                    break
        finally:
            self.sender.release_all()
            self.sender.close()
            self.on_done()


# ---------------------------------------------------------------------------
# 介面
# ---------------------------------------------------------------------------
DEFAULT_ROWS = [
    ("左鍵 攻擊/挖掘", "左鍵", MODE_CLICK, 30, 625),
    ("右鍵 使用/放置", "右鍵", MODE_CLICK, 30, 200),
    ("蹲下", "shift", MODE_HOLD, 50, 1000),
    ("跳躍", "space", MODE_CLICK, 50, 1000),
    ("前進", "w", MODE_HOLD, 50, 1000),
    ("自訂 1", "", MODE_CLICK, 50, 1000),
    ("自訂 2", "", MODE_CLICK, 50, 1000),
]
# 打包成 exe 後 __file__ 在暫存資料夾,設定檔要放在 exe 旁邊
APP_PATH = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
CONFIG_PATH = os.path.join(os.path.dirname(APP_PATH), "mc_macro_config.json")
MOUSE_BTN_MAP = {mouse.Button.left: "mouse_left", mouse.Button.right: "mouse_right",
                 mouse.Button.middle: "mouse_middle"}


class App:
    def __init__(self, root):
        self.root = root
        self.sender = InputSender()
        self.ui_q = queue.Queue()
        self.repeat = None
        self.player = None
        self.recorder = Recorder()
        self.macro = {"duration": 0.0, "events": []}
        self.capture_var = None
        self._countdown_id = None

        self._pref_title = None
        self._build()
        self._load_config()
        self._refresh_windows(prefer_title=self._pref_title)
        self._start_listeners()
        self.root.after(30, self._poll)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- 介面建立 ----------
    def _build(self):
        r = self.root
        r.title("Minecraft 掛機小工具")
        r.resizable(False, False)

        nb = ttk.Notebook(r)
        nb.pack(fill="both", expand=True, padx=8, pady=(8, 4))

        # --- 重複操作 ---
        t1 = ttk.Frame(nb, padding=8)
        nb.add(t1, text="  重複操作  ")
        for c, h in enumerate(["啟用", "名稱", "按鍵", "", "模式", "按住(ms)", "間隔(ms)"]):
            ttk.Label(t1, text=h).grid(row=0, column=c, padx=3, sticky="w")
        self.rows = []
        for i, (name, key, mode, hold, interval) in enumerate(DEFAULT_ROWS, start=1):
            row = {
                "enabled": tk.BooleanVar(value=False),
                "name": tk.StringVar(value=name),
                "key": tk.StringVar(value=key),
                "mode": tk.StringVar(value=mode),
                "hold": tk.StringVar(value=str(hold)),
                "interval": tk.StringVar(value=str(interval)),
            }
            ttk.Checkbutton(t1, variable=row["enabled"]).grid(row=i, column=0)
            ttk.Entry(t1, textvariable=row["name"], width=15).grid(row=i, column=1, padx=3, pady=2)
            ttk.Entry(t1, textvariable=row["key"], width=9).grid(row=i, column=2, padx=3)
            ttk.Button(t1, text="偵測", width=5,
                       command=lambda v=row["key"]: self._begin_capture(v)).grid(row=i, column=3)
            ttk.Combobox(t1, textvariable=row["mode"], values=MODES, state="readonly",
                         width=8).grid(row=i, column=4, padx=3)
            ttk.Spinbox(t1, textvariable=row["hold"], from_=1, to=600000, increment=10,
                        width=7).grid(row=i, column=5, padx=3)
            ttk.Spinbox(t1, textvariable=row["interval"], from_=1, to=3600000, increment=50,
                        width=8).grid(row=i, column=6, padx=3)
            self.rows.append(row)

        n = len(DEFAULT_ROWS) + 1
        opt = ttk.Frame(t1)
        opt.grid(row=n, column=0, columnspan=7, sticky="w", pady=(10, 0))
        self.jitter_var = tk.StringVar(value="0")
        self.duration_var = tk.StringVar(value="0")
        ttk.Label(opt, text="隨機抖動 ±ms").pack(side="left")
        ttk.Spinbox(opt, textvariable=self.jitter_var, from_=0, to=10000, increment=10,
                    width=6).pack(side="left", padx=(3, 12))
        ttk.Label(opt, text="運行時長(分鐘,0=無限)").pack(side="left")
        ttk.Spinbox(opt, textvariable=self.duration_var, from_=0, to=100000, increment=5,
                    width=6).pack(side="left", padx=3)

        b1 = ttk.Frame(t1)
        b1.grid(row=n + 1, column=0, columnspan=7, sticky="w", pady=(10, 0))
        ttk.Button(b1, text="開始 (F6)", command=lambda: self.start_repeat(self._delay())).pack(side="left")
        ttk.Button(b1, text="停止", command=self.stop_repeat).pack(side="left", padx=6)

        ttk.Label(t1, foreground="#555", justify="left", wraplength=520, text=(
            "連點:按下 → 按住指定毫秒 → 放開 → 等待間隔,不斷循環。\n"
            "持續按住:一直按著直到停止(適合蹲下、前進、長按挖掘)。\n"
            "按鍵可輸入:左鍵 / 右鍵 / 中鍵 / shift / ctrl / space / a~z / 0~9 / f1~f12 …,或按「偵測」後直接按下想要的鍵。"
        )).grid(row=n + 2, column=0, columnspan=7, sticky="w", pady=(10, 0))

        # --- 錄製回放 ---
        t2 = ttk.Frame(nb, padding=8)
        nb.add(t2, text="  錄製 / 回放  ")

        c1 = ttk.Frame(t2)
        c1.pack(fill="x")
        ttk.Button(c1, text="開始錄製 (F8)", command=lambda: self.start_record(self._delay())).pack(side="left")
        ttk.Button(c1, text="停止錄製", command=lambda: self.stop_record(trim_click=True)).pack(side="left", padx=6)
        ttk.Separator(c1, orient="vertical").pack(side="left", fill="y", padx=8)
        ttk.Button(c1, text="回放 (F9)", command=lambda: self.start_play(self._delay())).pack(side="left")
        ttk.Button(c1, text="停止回放", command=self.stop_play).pack(side="left", padx=6)

        c2 = ttk.Frame(t2)
        c2.pack(fill="x", pady=(8, 0))
        self.loops_var = tk.StringVar(value="0")
        self.gap_var = tk.StringVar(value="0")
        self.speed_var = tk.StringVar(value="1.0")
        self.scroll_var = tk.BooleanVar(value=True)
        ttk.Label(c2, text="重複次數(0=無限)").pack(side="left")
        ttk.Spinbox(c2, textvariable=self.loops_var, from_=0, to=1000000, width=6).pack(side="left", padx=(3, 10))
        ttk.Label(c2, text="每輪間隔(秒)").pack(side="left")
        ttk.Spinbox(c2, textvariable=self.gap_var, from_=0, to=86400, increment=0.5,
                    width=6).pack(side="left", padx=(3, 10))
        ttk.Label(c2, text="速度倍率").pack(side="left")
        ttk.Spinbox(c2, textvariable=self.speed_var, from_=0.1, to=10, increment=0.1,
                    width=5).pack(side="left", padx=(3, 10))
        ttk.Checkbutton(c2, text="錄製滾輪", variable=self.scroll_var).pack(side="left")

        lf = ttk.Frame(t2)
        lf.pack(fill="both", expand=True, pady=(8, 0))
        self.ev_list = tk.Listbox(lf, height=12, font=("Consolas", 10))
        sb = ttk.Scrollbar(lf, orient="vertical", command=self.ev_list.yview)
        self.ev_list.configure(yscrollcommand=sb.set)
        self.ev_list.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        c3 = ttk.Frame(t2)
        c3.pack(fill="x", pady=(8, 0))
        self.macro_info = ttk.Label(c3, text="尚未錄製")
        self.macro_info.pack(side="left")
        ttk.Button(c3, text="清除", command=self._clear_macro).pack(side="right")
        ttk.Button(c3, text="載入…", command=self._load_macro).pack(side="right", padx=6)
        ttk.Button(c3, text="儲存…", command=self._save_macro).pack(side="right")

        ttk.Label(t2, foreground="#555", wraplength=520, justify="left", text=(
            "會記錄鍵盤按鍵、滑鼠左/中/右鍵與滾輪(含時間間隔)。"
            "不會記錄滑鼠移動/視角轉動。建議在遊戲中用 F8 開始與結束錄製。"
        )).pack(anchor="w", pady=(8, 0))

        # --- 輸出方式 ---
        outf = ttk.LabelFrame(r, text="輸出方式", padding=(8, 4))
        outf.pack(fill="x", padx=8, pady=(0, 6))
        self.bg_var = tk.BooleanVar(value=False)
        self.win_var = tk.StringVar()
        self._windows = []
        ttk.Radiobutton(outf, text="前景(模擬真實按鍵)", variable=self.bg_var,
                        value=False).pack(side="left")
        ttk.Radiobutton(outf, text="背景(送到指定視窗)", variable=self.bg_var,
                        value=True).pack(side="left", padx=(10, 4))
        self.win_combo = ttk.Combobox(outf, textvariable=self.win_var, state="readonly", width=34)
        self.win_combo.pack(side="left", padx=4)
        ttk.Button(outf, text="重新整理", command=self._refresh_windows).pack(side="left")

        # --- 底部 ---
        bottom = ttk.Frame(r, padding=(8, 0, 8, 8))
        bottom.pack(fill="x")
        self.delay_var = tk.StringVar(value="3")
        self.topmost_var = tk.BooleanVar(value=False)
        ttk.Label(bottom, text="按鈕啟動前倒數(秒)").pack(side="left")
        ttk.Spinbox(bottom, textvariable=self.delay_var, from_=0, to=60, width=4).pack(side="left", padx=(3, 10))
        ttk.Checkbutton(bottom, text="視窗置頂", variable=self.topmost_var,
                        command=lambda: r.attributes("-topmost", self.topmost_var.get())).pack(side="left")
        ttk.Button(bottom, text="全部停止 (F10)", command=self.stop_all).pack(side="right")

        self.status = ttk.Label(r, text="就緒", relief="sunken", anchor="w", padding=(6, 3))
        self.status.pack(fill="x", side="bottom")
        ttk.Label(r, foreground="#0a5", padding=(8, 0, 8, 4), text=(
            "熱鍵:F6 重複操作 | F8 錄製 | F9 回放 | F10 全部停止"
        )).pack(fill="x", side="bottom")

    # ---------- 小工具 ----------
    def _set_status(self, text):
        self.status.config(text=text)

    @staticmethod
    def _num(var, default, cast=float, minimum=None):
        try:
            v = cast(var.get())
        except (ValueError, tk.TclError):
            v = default
        if minimum is not None:
            v = max(minimum, v)
        return v

    def _delay(self):
        return self._num(self.delay_var, 3, int, 0)

    # ---------- 背景視窗 ----------
    def _refresh_windows(self, prefer_title=None):
        self._windows = list_game_windows()
        labels = [f"{t}  [{h:X}]" for h, t in self._windows]
        self.win_combo["values"] = labels
        cur = self.win_var.get()
        if cur in labels:
            return
        idx = 0
        if prefer_title:
            idx = next((i for i, (_, t) in enumerate(self._windows) if t == prefer_title), 0)
        self.win_var.set(labels[idx] if labels else "")

    def _resolve_target(self):
        """前景模式回傳 None;背景模式回傳 hwnd;找不到視窗則回傳 False。"""
        if not self.bg_var.get():
            return None
        labels = list(self.win_combo["values"])
        cur = self.win_var.get()
        if cur in labels:
            hwnd = self._windows[labels.index(cur)][0]
            if user32.IsWindow(hwnd):
                return hwnd
        self._refresh_windows()
        if not self._windows:
            messagebox.showerror("找不到視窗", "找不到 Minecraft 視窗,請先開啟遊戲再按「重新整理」")
            return False
        messagebox.showinfo("請確認視窗", "原本選擇的視窗已不存在,已重新整理清單,請確認後再開始一次")
        return False

    def _make_sender(self, target):
        return self.sender if target is None else BackgroundSender(target)

    def _mode_text(self, target):
        return "" if target is None else "(背景模式)"

    def busy(self):
        return (self.repeat is not None or self.player is not None
                or self.recorder.active or self._countdown_id is not None)

    def _run_after_delay(self, delay, fn, what):
        if delay <= 0:
            fn()
            return

        def tick(n):
            if n <= 0:
                self._countdown_id = None
                fn()
                return
            self._set_status(f"{n} 秒後開始{what}… 請切換到 Minecraft 視窗")
            self._countdown_id = self.root.after(1000, tick, n - 1)

        tick(delay)

    def _poll(self):
        try:
            while True:
                self.ui_q.get_nowait()()
        except queue.Empty:
            pass
        self.root.after(30, self._poll)

    # ---------- 全域監聽 ----------
    def _start_listeners(self):
        self.kb_listener = keyboard.Listener(on_press=self._on_key_press, on_release=self._on_key_release)
        self.ms_listener = mouse.Listener(on_click=self._on_click, on_scroll=self._on_scroll)
        self.kb_listener.daemon = True
        self.ms_listener.daemon = True
        self.kb_listener.start()
        self.ms_listener.start()

    def _on_key_press(self, key):
        vk = key_to_vk(key)
        if vk is None:
            return
        if vk in HOTKEYS:
            self.ui_q.put(lambda: self._hotkey(vk))
            return
        if self.capture_var is not None:
            self.ui_q.put(lambda: self._finish_capture(vk))
            return
        self.recorder.add("down", vk)

    def _on_key_release(self, key):
        vk = key_to_vk(key)
        if vk is None or vk in HOTKEYS:
            return
        self.recorder.add("up", vk)

    def _on_click(self, x, y, button, pressed):
        b = MOUSE_BTN_MAP.get(button)
        if b is None:
            return
        if pressed and self.capture_var is not None:
            self.ui_q.put(lambda: self._finish_capture(b))
            return
        self.recorder.add("down" if pressed else "up", b)

    def _on_scroll(self, x, y, dx, dy):
        if dy:
            self.recorder.add("scroll", int(dy))

    def _hotkey(self, vk):
        if vk == VK_F10:
            self.stop_all()
        elif vk == VK_F6:
            if self.repeat:
                self.stop_repeat()
            elif not self.busy():
                self.start_repeat(0)
        elif vk == VK_F8:
            if self.recorder.active:
                self.stop_record()
            elif not self.busy():
                self.start_record(0)
        elif vk == VK_F9:
            if self.player:
                self.stop_play()
            elif not self.busy():
                self.start_play(0)

    def _begin_capture(self, var):
        if self.busy():
            return
        self.capture_var = var
        self._set_status("請按下想要的鍵盤按鍵或滑鼠按鍵…")

    def _finish_capture(self, b):
        if self.capture_var is None:
            return
        if b in HOTKEYS:
            return
        self.capture_var.set(button_name(b))
        self.capture_var = None
        self._set_status(f"已設定按鍵:{button_name(b)}")

    # ---------- 重複操作 ----------
    def start_repeat(self, delay=0):
        if self.busy():
            self._set_status("目前已有任務在執行中")
            return
        tasks = []
        for row in self.rows:
            if not row["enabled"].get():
                continue
            try:
                b = parse_button(row["key"].get())
            except ValueError as e:
                messagebox.showerror("按鍵錯誤", f"「{row['name'].get()}」:{e}")
                return
            hold = self._num(row["hold"], 50, int, 1)
            interval = self._num(row["interval"], 1000, int, 1)
            tasks.append((b, row["mode"].get() == MODE_HOLD, hold, interval))
        if not tasks:
            messagebox.showwarning("提示", "請至少勾選一個要執行的動作")
            return
        jitter = self._num(self.jitter_var, 0, int, 0)
        duration = self._num(self.duration_var, 0, float, 0) * 60
        target = self._resolve_target()
        if target is False:
            return

        def go():
            self.repeat = RepeatRunner(self._make_sender(target), tasks, jitter, duration,
                                       on_done=lambda: self.ui_q.put(self._repeat_done))
            self.repeat.start()
            self._set_status(f"重複操作執行中{self._mode_text(target)}({len(tasks)} 個動作)… 按 F6 停止")

        self._run_after_delay(0 if target else delay, go, "重複操作")

    def stop_repeat(self):
        if self.repeat:
            self.repeat.stop()

    def _repeat_done(self):
        self.repeat = None
        self._set_status("重複操作已停止")

    # ---------- 錄製 ----------
    def start_record(self, delay=0):
        if self.busy():
            self._set_status("目前已有任務在執行中")
            return

        def go():
            self.recorder.start(self.scroll_var.get())
            self._set_status("● 錄製中… 按 F8 結束錄製")

        self._run_after_delay(delay, go, "錄製")

    def stop_record(self, trim_click=False):
        result = self.recorder.stop(trim_click=trim_click)
        if result is None:
            return
        self.macro = result
        self._refresh_macro()
        self._set_status(f"錄製完成:{len(result['events'])} 個事件,{result['duration']:.2f} 秒")

    def _refresh_macro(self):
        self.ev_list.delete(0, "end")
        names = {"down": "按下", "up": "放開", "scroll": "滾輪"}
        for t, kind, val in self.macro["events"][:5000]:
            v = f"{val:+d}" if kind == "scroll" else button_name(val)
            self.ev_list.insert("end", f"{t:9.3f}s  {names.get(kind, kind)}  {v}")
        n = len(self.macro["events"])
        self.macro_info.config(text=f"共 {n} 個事件,長度 {self.macro['duration']:.2f} 秒" if n else "尚未錄製")

    def _clear_macro(self):
        if self.recorder.active or self.player:
            return
        self.macro = {"duration": 0.0, "events": []}
        self._refresh_macro()

    def _save_macro(self):
        if not self.macro["events"]:
            messagebox.showwarning("提示", "目前沒有錄製內容")
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("巨集檔", "*.json")])
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"version": 1, **self.macro}, f, ensure_ascii=False, indent=1)
            self._set_status(f"已儲存:{path}")

    def _load_macro(self):
        if self.recorder.active or self.player:
            return
        path = filedialog.askopenfilename(filetypes=[("巨集檔", "*.json")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            events = [[float(t), str(k), v] for t, k, v in data["events"]]
            self.macro = {"duration": float(data["duration"]), "events": events}
        except Exception as e:
            messagebox.showerror("載入失敗", str(e))
            return
        self._refresh_macro()
        self._set_status(f"已載入:{path}")

    # ---------- 回放 ----------
    def start_play(self, delay=0):
        if self.busy():
            self._set_status("目前已有任務在執行中")
            return
        if not self.macro["events"]:
            self._set_status("沒有可回放的錄製內容")
            return
        loops = self._num(self.loops_var, 0, int, 0)
        gap = self._num(self.gap_var, 0, float, 0)
        speed = self._num(self.speed_var, 1.0, float, 0.1)
        target = self._resolve_target()
        if target is False:
            return
        mode = self._mode_text(target)

        def progress(i):
            total = "∞" if loops == 0 else str(loops)
            self.ui_q.put(lambda: self._set_status(f"▶ 回放中{mode}:第 {i} / {total} 輪… 按 F9 停止"))

        def go():
            self.player = Player(self._make_sender(target), self.macro, loops, gap, speed, progress,
                                 on_done=lambda: self.ui_q.put(self._play_done))
            self.player.start()

        self._run_after_delay(0 if target else delay, go, "回放")

    def stop_play(self):
        if self.player:
            self.player.stop()

    def _play_done(self):
        self.player = None
        self._set_status("回放已結束")

    # ---------- 全部停止 ----------
    def stop_all(self):
        if self._countdown_id is not None:
            self.root.after_cancel(self._countdown_id)
            self._countdown_id = None
            self._set_status("已取消")
        self.capture_var = None
        self.stop_repeat()
        self.stop_play()
        if self.recorder.active:
            self.stop_record()

    # ---------- 設定檔 ----------
    def _load_config(self):
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            return
        for row, saved in zip(self.rows, cfg.get("rows", [])):
            for k, var in row.items():
                if k in saved:
                    var.set(saved[k])
        for name in ("jitter", "duration", "loops", "gap", "speed", "delay"):
            if name in cfg:
                getattr(self, f"{name}_var").set(cfg[name])
        self.scroll_var.set(cfg.get("scroll", True))
        self.topmost_var.set(cfg.get("topmost", False))
        self.root.attributes("-topmost", self.topmost_var.get())
        self.bg_var.set(cfg.get("background", False))
        self._pref_title = cfg.get("window_title")

    def _save_config(self):
        cfg = {"rows": [{k: v.get() for k, v in row.items()} for row in self.rows]}
        for name in ("jitter", "duration", "loops", "gap", "speed", "delay"):
            cfg[name] = getattr(self, f"{name}_var").get()
        cfg["scroll"] = self.scroll_var.get()
        cfg["topmost"] = self.topmost_var.get()
        cfg["background"] = self.bg_var.get()
        labels = list(self.win_combo["values"])
        if self.win_var.get() in labels:
            cfg["window_title"] = self._windows[labels.index(self.win_var.get())][1]
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=1)
        except OSError:
            pass

    def _on_close(self):
        self.stop_all()
        self.sender.release_all()
        self._save_config()
        self.root.destroy()


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    try:
        ctypes.WinDLL("winmm").timeBeginPeriod(1)  # 提高計時精度
    except Exception:
        pass
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
