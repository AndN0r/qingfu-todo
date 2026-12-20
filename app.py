# -*- coding: utf-8 -*-
"""
轻浮待办 v3.1 · Windows 原生桌面浮窗 (pywebview / Edge WebView2)
v3.1 修复：
  - 彻底移除 WebView2 透明窗口（transparent=False），避免 Windows 下渲染成纯黑矩形底框
  - 窗口背景色严格同步深浅主题，并用 Win32 SetWindowRgn 原生裁切左侧圆角
  - 显式设置 min_size=(56,140)，避免 pywebview 默认 200px 最小宽度把胶囊内容挤出屏幕
  - 关闭 pywebview 的 DWM 阴影边框（shadow=False），消除圆角外侧的白色亮边
v3 新增：
  - 后台到点提醒线程（每 10 秒检查一次），到点弹出 Windows 10/11 原生 Toast 通知（PowerShell WinRT，零额外依赖）
  - 严格去重（notified / notifiedAt 持久化到 todos.json），编辑时间到未来或取消完成自动重置
  - 点击右上角 × 或触发窗口关闭事件仅缩回右侧边缘胶囊，不杀进程，保持后台提醒常驻
  - 仅通过右上角「···」菜单中的「彻底退出」（或可选系统托盘菜单）真正退出
"""

from __future__ import annotations

import ctypes
import datetime
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

APP_DIR = os.path.dirname(os.path.abspath(__file__))
UI_FILE = os.path.join(APP_DIR, "ui.html")
TODOS_FILE = os.path.join(APP_DIR, "todos.json")
SETTINGS_FILE = os.path.join(APP_DIR, "settings.json")

# 窗口尺寸（无逐帧缩放，切换干净利落）
PILL_W = 56
PILL_H = 140
PANEL_W = 396
PANEL_H = 620
WINDOW_CORNER_RADIUS = 16

# 后台提醒轮询配置
REMINDER_POLL_SECONDS = 10
REMINDER_MISSED_WINDOW_MS = 5 * 60 * 1000  # 5 分钟内错过也会补发一次

# Windows 虚拟键码
VK_LWIN = 0x5B
VK_H = 0x48
KEYEVENTF_KEYUP = 0x0002
CREATE_NO_WINDOW = 0x08000000


def enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _get_hwnd(window: Any) -> Optional[int]:
    """获取 Windows 原生窗口句柄 HWND（仅 win32 有效）"""
    if sys.platform != "win32" or window is None:
        return None
    try:
        native = getattr(window, "native", None)
        if native is not None and hasattr(native, "Handle"):
            return int(native.Handle.ToInt64())
    except Exception:
        pass
    try:
        user32 = ctypes.windll.user32
        user32.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
        user32.FindWindowW.restype = ctypes.c_void_p
        hwnd = user32.FindWindowW(None, "轻浮待办")
        return int(hwnd) if hwnd else None
    except Exception:
        return None


def apply_rounded_window_region(
    window: Any,
    width: int,
    height: int,
    radius: int = WINDOW_CORNER_RADIUS,
    flush_right: bool = True,
) -> bool:
    """
    使用 Win32 原生 CreateRoundRectRgn + SetWindowRgn 裁切窗口左侧圆角，
    避免透明通道 (transparent=True) 在 Edge WebView2 下出现纯黑矩形底框。
    flush_right=True 时右侧保持直角紧贴屏幕边缘，左侧上下圆角清晰无黑边。
    """
    if sys.platform != "win32":
        return False
    try:
        hwnd = _get_hwnd(window)
        if not hwnd:
            return False
        gdi32 = ctypes.windll.gdi32
        user32 = ctypes.windll.user32

        class _RECT(ctypes.Structure):
            _fields_ = [
                ("left", ctypes.c_long),
                ("top", ctypes.c_long),
                ("right", ctypes.c_long),
                ("bottom", ctypes.c_long),
            ]

        user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(_RECT)]
        user32.GetWindowRect.restype = ctypes.c_bool
        rect = _RECT()
        if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            pw = max(1, rect.right - rect.left)
            ph = max(1, rect.bottom - rect.top)
        else:
            pw, ph = max(1, int(width)), max(1, int(height))

        scale = ph / max(1.0, float(height))
        r_px = max(4, int(round(radius * scale)))
        right_edge = pw + r_px if flush_right else pw

        gdi32.CreateRoundRectRgn.argtypes = [
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int,
        ]
        gdi32.CreateRoundRectRgn.restype = ctypes.c_void_p
        gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
        gdi32.DeleteObject.restype = ctypes.c_bool
        user32.SetWindowRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_bool]
        user32.SetWindowRgn.restype = ctypes.c_int

        rgn = gdi32.CreateRoundRectRgn(0, 0, right_edge + 1, ph + 1, r_px * 2, r_px * 2)
        if not rgn:
            return False
        if not user32.SetWindowRgn(hwnd, rgn, True):
            gdi32.DeleteObject(rgn)
            return False
        return True
    except Exception:
        return False


def get_primary_screen_size() -> Tuple[int, int]:
    """获取主屏幕逻辑宽高（优先 Windows user32）"""
    if sys.platform == "win32":
        try:
            user32 = ctypes.windll.user32
            return int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1))
        except Exception:
            pass
    return 1920, 1080


def load_json(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path: str, data: Any) -> None:
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


def seed_sample_tasks() -> List[Dict[str, Any]]:
    now = datetime.datetime.now()
    t1 = (now + datetime.timedelta(hours=1)).replace(minute=30, second=0, microsecond=0)
    t2 = (now + datetime.timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    t3 = (now + datetime.timedelta(days=2)).replace(hour=15, minute=0, second=0, microsecond=0)
    base_ms = now.timestamp() * 1000.0
    return [
        {
            "id": uuid.uuid4().hex[:10],
            "title": "回复设计团队的界面评审消息",
            "dueAt": t1.timestamp() * 1000.0,
            "completed": False,
            "notified": False,
            "notifiedAt": None,
            "createdAt": base_ms - 3600_000,
            "completedAt": None,
        },
        {
            "id": uuid.uuid4().hex[:10],
            "title": "整理并提交本周项目周报",
            "dueAt": t2.timestamp() * 1000.0,
            "completed": False,
            "notified": False,
            "notifiedAt": None,
            "createdAt": base_ms - 7200_000,
            "completedAt": None,
        },
        {
            "id": uuid.uuid4().hex[:10],
            "title": "预约牙科常规洗牙",
            "dueAt": t3.timestamp() * 1000.0,
            "completed": False,
            "notified": False,
            "notifiedAt": None,
            "createdAt": base_ms - 10800_000,
            "completedAt": None,
        },
    ]


# ---------------------------------------------------------------------------
# 提醒筛选与去重核心逻辑（纯函数，便于单元测试）
# ---------------------------------------------------------------------------
def find_due_tasks(
    tasks: List[Dict[str, Any]],
    now_ms: float,
    window_ms: float = REMINDER_MISSED_WINDOW_MS,
) -> List[Dict[str, Any]]:
    """
    找出所有应立即弹出通知的待办任务：
      - 未完成
      - 未通知过 (notified is not True)
      - 具有有效数值型 dueAt
      - dueAt 落在 [now_ms - window_ms, now_ms] 窗口内
    """
    due_list: List[Dict[str, Any]] = []
    lower_bound = now_ms - window_ms
    for task in tasks:
        if not isinstance(task, dict):
            continue
        if task.get("completed"):
            continue
        if task.get("notified") is True:
            continue
        due_at = task.get("dueAt")
        if not isinstance(due_at, (int, float)) or isinstance(due_at, bool):
            continue
        if lower_bound <= float(due_at) <= now_ms:
            due_list.append(task)
    return due_list


def mark_tasks_notified(tasks: List[Dict[str, Any]], task_ids: List[str], now_ms: float) -> bool:
    """将指定任务标记为已通知，返回是否有变更"""
    id_set = set(task_ids)
    changed = False
    for task in tasks:
        if isinstance(task, dict) and task.get("id") in id_set and not task.get("notified"):
            task["notified"] = True
            task["notifiedAt"] = now_ms
            changed = True
    return changed


def format_due_time_short(due_at_ms: Optional[float]) -> str:
    if not isinstance(due_at_ms, (int, float)):
        return "现在"
    try:
        dt = datetime.datetime.fromtimestamp(due_at_ms / 1000.0)
        return dt.strftime("%H:%M")
    except Exception:
        return "现在"


def _xml_escape(s: str) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def _ps_single_quote(s: str) -> str:
    return str(s).replace("'", "''")


def build_toast_powershell_script(title: str, body: str, sound: bool = True) -> str:
    """生成零依赖 Windows 10/11 WinRT Toast 通知 PowerShell 脚本"""
    t_esc = _ps_single_quote(_xml_escape(title))
    b_esc = _ps_single_quote(_xml_escape(body))
    audio_xml = (
        '<audio src="ms-winsoundevent:Notification.Reminder"/>'
        if sound
        else '<audio silent="true"/>'
    )
    return (
        "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null;"
        "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null;"
        f"$template = '<toast><visual><binding template=\"ToastGeneric\"><text>{t_esc}</text><text>{b_esc}</text></binding></visual>{audio_xml}</toast>';"
        "$xml = New-Object Windows.Data.Xml.Dom.XmlDocument;"
        "$xml.LoadXml($template);"
        "$toast = [Windows.UI.Notifications.ToastNotification]::new($xml);"
        "$appId = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe';"
        "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId).Show($toast);"
    )


def send_windows_toast(title: str, body: str, sound: bool = True) -> bool:
    """
    在 Windows 上通过无黑框 PowerShell 调用 WinRT ToastNotificationManager 弹原生通知。
    通过临时 UTF-8(BOM) .ps1 文件执行，避免中文经命令行传参乱码或 PowerShell 挂起。
    非 Windows 环境或执行失败时安全返回 False。
    """
    if sys.platform != "win32":
        return False
    ps_script = build_toast_powershell_script(title, body, sound=sound)
    script_path = None
    try:
        fd, script_path = tempfile.mkstemp(prefix="qingfu_toast_", suffix=".ps1")
        with os.fdopen(fd, "w", encoding="utf-8-sig") as f:
            f.write(ps_script)
        subprocess.Popen(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-WindowStyle",
                "Hidden",
                "-File",
                script_path,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
        )
        # 给 PowerShell 留出读取脚本的时间，随后清理临时文件
        def _cleanup() -> None:
            time.sleep(15)
            try:
                if script_path and os.path.exists(script_path):
                    os.remove(script_path)
            except Exception:
                pass
        threading.Thread(target=_cleanup, daemon=True).start()
        return True
    except Exception:
        if script_path:
            try:
                os.remove(script_path)
            except Exception:
                pass
        return False


def send_win_h_hotkey() -> bool:
    """触发 Windows 原生 Win + H 语音听写；非 Windows 环境安全返回 False"""
    if sys.platform != "win32":
        return False
    try:
        user32 = ctypes.windll.user32
        user32.keybd_event(VK_LWIN, 0, 0, 0)
        user32.keybd_event(VK_H, 0, 0, 0)
        time.sleep(0.02)
        user32.keybd_event(VK_H, 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(VK_LWIN, 0, KEYEVENTF_KEYUP, 0)
        return True
    except Exception:
        return False


class FloatingTodoApi:
    """暴露给 ui.html 的 Python JS-API 桥接层"""

    def __init__(self, screen_w: int, screen_h: int) -> None:
        self._window = None
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._allow_close = False
        self._reminder_thread: Optional[threading.Thread] = None
        self._tray = None

        self.screen_w = screen_w
        self.screen_h = screen_h
        self.panel_h = min(PANEL_H, max(460, screen_h - 90))
        self.is_expanded = False

        settings = load_json(SETTINGS_FILE, {})
        self.settings: Dict[str, Any] = {
            "theme": settings.get("theme", "light") if settings.get("theme") in ("light", "dark") else "light",
            "y_ratio": float(settings.get("y_ratio", 0.36)),
            "reminders_enabled": bool(settings.get("reminders_enabled", True)),
            "sound_enabled": bool(settings.get("sound_enabled", True)),
        }
        self._clamp_y_ratio()

        if not os.path.exists(TODOS_FILE):
            self._tasks: List[Dict[str, Any]] = seed_sample_tasks()
            save_json(TODOS_FILE, self._tasks)
        else:
            loaded = load_json(TODOS_FILE, [])
            self._tasks = loaded if isinstance(loaded, list) else []

    def attach_window(self, window: Any) -> None:
        self._window = window

    def _clamp_y_ratio(self) -> None:
        self.settings["y_ratio"] = max(0.08, min(0.82, float(self.settings.get("y_ratio", 0.36))))

    def _collapsed_pos(self) -> Tuple[int, int]:
        y = int(self.screen_h * self.settings["y_ratio"])
        y = max(24, min(self.screen_h - PILL_H - 56, y))
        x = max(0, self.screen_w - PILL_W)
        return x, y

    def _expanded_pos(self) -> Tuple[int, int]:
        _, pill_y = self._collapsed_pos()
        y = pill_y - (self.panel_h - PILL_H) // 2
        y = max(24, min(self.screen_h - self.panel_h - 56, y))
        x = max(0, self.screen_w - PANEL_W)
        return x, y

    # ---- 任务读写 ----
    def load_todos(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(t) for t in self._tasks]

    def save_todos(self, tasks: List[Dict[str, Any]]) -> bool:
        if not isinstance(tasks, list):
            return False
        with self._lock:
            self._tasks = [dict(t) for t in tasks if isinstance(t, dict)]
            save_json(TODOS_FILE, self._tasks)
        return True

    # ---- 设置读写 ----
    def load_settings(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self.settings)

    def save_settings(self, new_settings: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            if isinstance(new_settings, dict):
                if new_settings.get("theme") in ("light", "dark"):
                    self.settings["theme"] = new_settings["theme"]
                    if self._window is not None:
                        try:
                            bg = "#1e293b" if self.settings["theme"] == "dark" else "#f4f6fb"
                            self._window.background_color = bg
                        except Exception:
                            pass
                if "y_ratio" in new_settings:
                    try:
                        self.settings["y_ratio"] = float(new_settings["y_ratio"])
                        self._clamp_y_ratio()
                    except Exception:
                        pass
                if "reminders_enabled" in new_settings:
                    self.settings["reminders_enabled"] = bool(new_settings["reminders_enabled"])
                if "sound_enabled" in new_settings:
                    self.settings["sound_enabled"] = bool(new_settings["sound_enabled"])
                save_json(SETTINGS_FILE, self.settings)
            return dict(self.settings)

    # ---- 窗口展开 / 收起（零逐帧动画 resize，彻底杜绝卡顿）----
    def _apply_window_region(self) -> None:
        win = self._window
        if win is None:
            return
        if self.is_expanded:
            w, h = PANEL_W, self.panel_h
        else:
            w, h = PILL_W, PILL_H
        apply_rounded_window_region(win, w, h, WINDOW_CORNER_RADIUS, flush_right=True)

    def _schedule_window_region(self) -> None:
        self._apply_window_region()
        # resize/move 在 WebView2/WinForms 中可能异步完成，稍后再按当前状态刷新一次窗口区域
        def _later() -> None:
            try:
                self._apply_window_region()
            except Exception:
                pass
        threading.Timer(0.12, _later).start()

    def set_expanded(self, expanded: bool) -> Dict[str, Any]:
        self.is_expanded = bool(expanded)
        win = self._window
        if win is not None:
            try:
                if self.is_expanded:
                    x, y = self._expanded_pos()
                    win.resize(PANEL_W, self.panel_h)
                    win.move(x, y)
                    self._schedule_window_region()
                else:
                    try:
                        cur_y = int(getattr(win, "y", 0))
                        center_y = cur_y + self.panel_h // 2 - PILL_H // 2
                        with self._lock:
                            self.settings["y_ratio"] = center_y / max(1, self.screen_h)
                            self._clamp_y_ratio()
                            save_json(SETTINGS_FILE, self.settings)
                    except Exception:
                        pass
                    x, y = self._collapsed_pos()
                    win.resize(PILL_W, PILL_H)
                    win.move(x, y)
                    self._schedule_window_region()
            except Exception:
                pass
        return {"expanded": self.is_expanded}

    def toggle_drawer(self) -> Dict[str, Any]:
        return self.set_expanded(not self.is_expanded)

    def save_window_y(self) -> bool:
        win = self._window
        if win is None:
            return False
        try:
            cur_y = int(getattr(win, "y", 0))
            center_y = cur_y + self.panel_h // 2 - PILL_H // 2 if self.is_expanded else cur_y
            with self._lock:
                self.settings["y_ratio"] = center_y / max(1, self.screen_h)
                self._clamp_y_ratio()
                save_json(SETTINGS_FILE, self.settings)
            return True
        except Exception:
            return False

    # ---- 到点提醒后台监控 ----
    def start_reminder_watcher(self) -> None:
        if self._reminder_thread and self._reminder_thread.is_alive():
            return
        self._stop_event.clear()
        self._reminder_thread = threading.Thread(target=self._reminder_loop, daemon=True)
        self._reminder_thread.start()

    def stop_reminder_watcher(self) -> None:
        self._stop_event.set()

    def check_due_reminders_once(self, now_ms: Optional[float] = None) -> List[Dict[str, Any]]:
        """执行一次到期检查、去重标记、保存并触发通知（便于单元测试）"""
        ts = now_ms if now_ms is not None else time.time() * 1000.0
        with self._lock:
            if not self.settings.get("reminders_enabled", True):
                return []
            due = find_due_tasks(self._tasks, ts, REMINDER_MISSED_WINDOW_MS)
            if not due:
                return []
            due_ids = [str(t.get("id")) for t in due]
            mark_tasks_notified(self._tasks, due_ids, ts)
            save_json(TODOS_FILE, self._tasks)
            sound = bool(self.settings.get("sound_enabled", True))
            fired = [dict(t) for t in due]

        for task in fired:
            title = "轻浮待办 · 到点提醒"
            due_str = format_due_time_short(task.get("dueAt"))
            body = f"{due_str}  {task.get('title', '待办事项')}"
            send_windows_toast(title, body, sound=sound)
            self._push_reminder_to_ui(task, sound=sound)
        return fired

    def _push_reminder_to_ui(self, task: Dict[str, Any], sound: bool = True) -> None:
        win = self._window
        if win is None:
            return
        try:
            payload = json.dumps({"task": task, "sound": sound}, ensure_ascii=False)
            win.evaluate_js(f"window.__onDueReminder && window.__onDueReminder({payload});")
        except Exception:
            pass

    def _reminder_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.check_due_reminders_once()
            except Exception:
                pass
            self._stop_event.wait(REMINDER_POLL_SECONDS)

    def test_notification(self) -> Dict[str, Any]:
        with self._lock:
            sound = bool(self.settings.get("sound_enabled", True))
        ok = send_windows_toast(
            "轻浮待办 · 提醒测试",
            "如果你看到这条通知，说明 Windows 到点提醒已正常工作！",
            sound=sound,
        )
        return {"ok": ok, "sound": sound, "mode": "windows_toast" if ok else "fallback"}

    # ---- Windows 原生 Win + H 语音听写 ----
    def trigger_voice(self) -> Dict[str, Any]:
        if sys.platform != "win32":
            return {"ok": False, "reason": "non_windows"}

        def _worker() -> None:
            time.sleep(0.085)
            send_win_h_hotkey()

        threading.Thread(target=_worker, daemon=True).start()
        return {"ok": True}

    # ---- 关闭拦截：× 仅缩回右侧边缘胶囊，不杀进程 ----
    def on_window_closing(self) -> bool:
        if self._allow_close:
            return True
        self.set_expanded(False)
        try:
            if self._window is not None:
                self._window.evaluate_js("document.body.classList.remove('expanded');")
        except Exception:
            pass
        return False

    def close_app(self) -> Dict[str, Any]:
        """兼容旧调用：改为仅缩回右侧边缘胶囊"""
        return self.set_expanded(False)

    def quit_app(self) -> None:
        """真正退出程序（仅由菜单「彻底退出」或托盘退出触发）"""
        self._allow_close = True
        self.stop_reminder_watcher()
        self.save_window_y()
        if self._tray is not None:
            try:
                self._tray.stop()
            except Exception:
                pass
        win = self._window
        if win is not None:
            try:
                win.destroy()
            except Exception:
                os._exit(0)


def hide_window_from_taskbar(window: Any) -> None:
    """让浮窗不出现在底部任务栏（只在右下角托盘收纳区显示图标）"""
    if sys.platform != "win32":
        return
    try:
        hwnd = int(_get_hwnd(window) or 0)
        if not hwnd:
            return

        def _apply() -> None:
            try:
                user32 = ctypes.windll.user32
                GWL_EXSTYLE = -20
                WS_EX_TOOLWINDOW = 0x00000080
                WS_EX_APPWINDOW = 0x00040000
                ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                ex_style = (ex_style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex_style)
                user32.SetWindowPos(
                    hwnd, 0, 0, 0, 0, 0,
                    0x0001 | 0x0002 | 0x0004 | 0x0020,
                )
            except Exception:
                pass

        _apply()
        # WebView2 初始化完成后 WinForms 可能会重置窗口样式，稍后再加固一次
        threading.Timer(0.8, _apply).start()
        threading.Timer(2.0, _apply).start()
    except Exception:
        pass


def setup_tray(api: FloatingTodoApi) -> None:
    """在右下角托盘区域（展开箭头里）创建收纳图标"""
    if sys.platform != "win32":
        return
    try:
        import pystray
        from PIL import Image, ImageDraw

        icon_path = os.path.join(APP_DIR, "icon.ico")
        try:
            image = Image.open(icon_path).convert("RGBA")
        except Exception:
            image = Image.new("RGBA", (64, 64), (84, 104, 255, 255))
            draw = ImageDraw.Draw(image)
            draw.rounded_rectangle((12, 12, 52, 52), radius=10, fill=(255, 255, 255, 255))
            draw.line((22, 32, 30, 40, 44, 24), fill=(84, 104, 255, 255), width=5)

        def _on_toggle(_icon: Any, _item: Any) -> None:
            try:
                api.toggle_drawer()
            except Exception:
                pass

        def _on_test(_icon: Any, _item: Any) -> None:
            try:
                api.test_notification()
            except Exception:
                pass

        def _on_exit(icon: Any, _item: Any) -> None:
            try:
                icon.stop()
            except Exception:
                pass
            api._tray = None
            try:
                api.quit_app()
            except Exception:
                os._exit(0)

        menu = pystray.Menu(
            pystray.MenuItem("展开 / 收起待办", _on_toggle, default=True),
            pystray.MenuItem("测试通知", _on_test),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("彻底退出", _on_exit),
        )
        icon = pystray.Icon("QingfuTodoTray", image, "轻浮待办", menu)
        icon.run_detached()
        api._tray = icon
    except Exception:
        pass


_SINGLE_INSTANCE_MUTEX = None


def acquire_single_instance() -> bool:
    global _SINGLE_INSTANCE_MUTEX
    if sys.platform != "win32":
        return True
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        k32.CreateMutexW.restype = ctypes.c_void_p
        k32.CloseHandle.argtypes = [ctypes.c_void_p]
        k32.CloseHandle.restype = ctypes.c_bool
        handle = k32.CreateMutexW(None, False, "Local\\QingfuTodoFloatingWindowV3")
        if not handle:
            return True
        if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            k32.CloseHandle(handle)
            return False
        _SINGLE_INSTANCE_MUTEX = handle
        return True
    except Exception:
        return True


def main() -> None:
    try:
        import webview
    except ImportError:
        print("未检测到 pywebview，请先运行：pip install pywebview")
        sys.exit(1)

    enable_dpi_awareness()
    screen_w, screen_h = get_primary_screen_size()
    api = FloatingTodoApi(screen_w, screen_h)
    x, y = api._collapsed_pos()

    bg_color = "#1E293B" if api.settings.get("theme") == "dark" else "#F4F6FB"

    window = webview.create_window(
        title="轻浮待办",
        url=UI_FILE,
        js_api=api,
        width=PILL_W,
        height=PILL_H,
        min_size=(PILL_W, PILL_H),
        x=x,
        y=y,
        resizable=False,
        frameless=True,
        on_top=True,
        transparent=False,
        shadow=False,
        easy_drag=False,
        background_color=bg_color,
        text_select=True,
    )
    api.attach_window(window)

    # 拦截窗口关闭事件，确保按 Alt+F4 等操作也是缩回而不是杀死提醒进程
    try:
        window.events.closing += api.on_window_closing
    except Exception:
        pass

    api.start_reminder_watcher()
    if api._tray is None:
        setup_tray(api)

    def _fix_initial_bounds() -> None:
        try:
            if not api.is_expanded:
                window.resize(PILL_W, PILL_H)
                window.move(x, y)
        except Exception:
            pass
        api._schedule_window_region()
        try:
            window.evaluate_js("document.body.classList.add('desktop-app');")
        except Exception:
            pass
        # 隐藏任务栏按钮，只保留右下角托盘收纳图标
        hide_window_from_taskbar(window)
        if api._tray is None:
            setup_tray(api)

    try:
        window.events.loaded += _fix_initial_bounds
    except Exception:
        pass
    try:
        window.events.shown += _fix_initial_bounds
    except Exception:
        pass

    if sys.platform == "win32":
        webview.start(gui="edgechromium", debug=False)
    else:
        webview.start(debug=False)


if __name__ == "__main__":
    if acquire_single_instance():
        main()
