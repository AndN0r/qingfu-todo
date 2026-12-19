# -*- coding: utf-8 -*-
"""
轻浮待办 v2 · Windows 原生桌面浮窗 (pywebview / Edge WebView2)
特点：
  - 100% 复用 v1 现代毛玻璃 HTML/CSS/JS 界面，告别 Tkinter 老旧外观
  - 基于 Windows 内置 Edge WebView2 硬件加速渲染，60fps 流畅动画，零 GDI 重绘卡顿
  - 展开/收起直接切换窗口尺寸，无逐帧 resize() 动画循环
  - 点击麦克风按钮直接通过 ctypes 触发 Windows 原生 Win + H 语音听写（零 API 密钥）
  - 数据自动保存到同目录 todos.json / settings.json
"""

from __future__ import annotations

import ctypes
import datetime
import json
import os
import sys
import threading
import time
import uuid
from typing import Any, Dict, List, Optional

APP_DIR = os.path.dirname(os.path.abspath(__file__))
UI_FILE = os.path.join(APP_DIR, "ui.html")
TODOS_FILE = os.path.join(APP_DIR, "todos.json")
SETTINGS_FILE = os.path.join(APP_DIR, "settings.json")

# 窗口尺寸（无逐帧缩放，切换干净利落）
PILL_W = 58
PILL_H = 148
PANEL_W = 408
PANEL_H = 610

# Windows 虚拟键码
VK_LWIN = 0x5B
VK_H = 0x48
KEYEVENTF_KEYUP = 0x0002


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


def get_primary_screen_size() -> tuple[int, int]:
    """获取主屏幕逻辑宽高（pywebview 的坐标与尺寸按逻辑像素接收）"""
    if sys.platform == "win32":
        try:
            user32 = ctypes.windll.user32
            w, h = int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1))
            try:
                dpi = int(user32.GetDpiForSystem())
                if dpi > 96:
                    return int(round(w * 96 / dpi)), int(round(h * 96 / dpi))
            except Exception:
                pass
            return w, h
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
            "createdAt": base_ms - 3600_000,
            "completedAt": None,
        },
        {
            "id": uuid.uuid4().hex[:10],
            "title": "整理并提交本周项目周报",
            "dueAt": t2.timestamp() * 1000.0,
            "completed": False,
            "createdAt": base_ms - 7200_000,
            "completedAt": None,
        },
        {
            "id": uuid.uuid4().hex[:10],
            "title": "预约牙科常规洗牙",
            "dueAt": t3.timestamp() * 1000.0,
            "completed": False,
            "createdAt": base_ms - 10800_000,
            "completedAt": None,
        },
    ]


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
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.panel_h = min(PANEL_H, max(460, screen_h - 90))
        self.is_expanded = False
        self.tray_icon = None

        settings = load_json(SETTINGS_FILE, {})
        self.settings: Dict[str, Any] = {
            "theme": settings.get("theme", "light"),
            "y_ratio": float(settings.get("y_ratio", 0.36)),
        }
        self._clamp_y_ratio()

    def attach_window(self, window: Any) -> None:
        self._window = window

    def _clamp_y_ratio(self) -> None:
        self.settings["y_ratio"] = max(0.08, min(0.82, float(self.settings.get("y_ratio", 0.36))))

    def _collapsed_pos(self) -> tuple[int, int]:
        y = int(self.screen_h * self.settings["y_ratio"])
        y = max(24, min(self.screen_h - PILL_H - 56, y))
        x = max(0, self.screen_w - PILL_W)
        return x, y

    def _expanded_pos(self) -> tuple[int, int]:
        pill_x, pill_y = self._collapsed_pos()
        y = pill_y - (self.panel_h - PILL_H) // 2
        y = max(24, min(self.screen_h - self.panel_h - 56, y))
        x = max(0, self.screen_w - PANEL_W - 10)
        return x, y

    # ---- 任务读写 ----
    def load_todos(self) -> List[Dict[str, Any]]:
        if not os.path.exists(TODOS_FILE):
            seeded = seed_sample_tasks()
            save_json(TODOS_FILE, seeded)
            return seeded
        data = load_json(TODOS_FILE, [])
        return data if isinstance(data, list) else []

    def save_todos(self, tasks: List[Dict[str, Any]]) -> bool:
        if not isinstance(tasks, list):
            return False
        save_json(TODOS_FILE, tasks)
        return True

    # ---- 设置读写 ----
    def load_settings(self) -> Dict[str, Any]:
        return dict(self.settings)

    def save_settings(self, new_settings: Dict[str, Any]) -> bool:
        if isinstance(new_settings, dict):
            if "theme" in new_settings and new_settings["theme"] in ("light", "dark"):
                self.settings["theme"] = new_settings["theme"]
            if "y_ratio" in new_settings:
                try:
                    self.settings["y_ratio"] = float(new_settings["y_ratio"])
                    self._clamp_y_ratio()
                except Exception:
                    pass
            save_json(SETTINGS_FILE, self.settings)
        return True

    # ---- 窗口展开 / 收起（零逐帧动画 resize，彻底杜绝卡顿）----
    def set_expanded(self, expanded: bool) -> Dict[str, Any]:
        self.is_expanded = bool(expanded)
        win = self._window
        if win is not None:
            try:
                if self.is_expanded:
                    x, y = self._expanded_pos()
                    win.resize(PANEL_W, self.panel_h)
                    win.move(x, y)
                else:
                    # 收起前记住当前窗口垂直比例
                    try:
                        cur_y = int(getattr(win, "y", 0))
                        center_y = cur_y + self.panel_h // 2 - PILL_H // 2
                        self.settings["y_ratio"] = center_y / max(1, self.screen_h)
                        self._clamp_y_ratio()
                        save_json(SETTINGS_FILE, self.settings)
                    except Exception:
                        pass
                    x, y = self._collapsed_pos()
                    win.resize(PILL_W, PILL_H)
                    win.move(x, y)
            except Exception:
                pass
        return {"expanded": self.is_expanded}

    def toggle_drawer(self) -> Dict[str, Any]:
        return self.set_expanded(not self.is_expanded)

    def save_window_y(self) -> bool:
        """在拖动结束后保存窗口停靠高度"""
        win = self._window
        if win is None:
            return False
        try:
            cur_y = int(getattr(win, "y", 0))
            if self.is_expanded:
                center_y = cur_y + self.panel_h // 2 - PILL_H // 2
            else:
                center_y = cur_y
            self.settings["y_ratio"] = center_y / max(1, self.screen_h)
            self._clamp_y_ratio()
            save_json(SETTINGS_FILE, self.settings)
            return True
        except Exception:
            return False

    # ---- Windows 原生 Win + H 语音听写 ----
    def trigger_voice(self) -> Dict[str, Any]:
        if sys.platform != "win32":
            return {"ok": False, "reason": "non_windows"}

        def _worker() -> None:
            # 稍微等待 85ms 确保 WebView2 输入框已稳定获取系统焦点
            time.sleep(0.085)
            send_win_h_hotkey()

        threading.Thread(target=_worker, daemon=True).start()
        return {"ok": True}

    def stop_tray(self) -> None:
        icon = self.tray_icon
        self.tray_icon = None
        if icon is not None:
            try:
                icon.stop()
            except Exception:
                pass

    def close_app(self) -> None:
        self.save_window_y()
        self.stop_tray()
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
        native = getattr(window, "native", None)
        hwnd = native.Handle.ToInt32() if native is not None else 0
        if not hwnd:
            hwnd = int(ctypes.windll.user32.FindWindowW(None, "轻浮待办") or 0)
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
                # 刷新窗口样式，让任务栏立即移除按钮（不影响置顶与位置）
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


def setup_tray(api: "FloatingTodoApi") -> None:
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
            image = Image.new("RGBA", (64, 64), (37, 99, 235, 255))
            draw = ImageDraw.Draw(image)
            draw.ellipse((12, 12, 52, 52), fill=(255, 255, 255, 255))

        def _on_toggle(icon: Any, item: Any) -> None:
            try:
                api.toggle_drawer()
            except Exception:
                pass

        def _on_exit(icon: Any, item: Any) -> None:
            try:
                icon.stop()
            except Exception:
                pass
            api.tray_icon = None
            try:
                api.close_app()
            except Exception:
                os._exit(0)

        menu = pystray.Menu(
            pystray.MenuItem("展开 / 收起待办", _on_toggle, default=True),
            pystray.MenuItem("退出程序", _on_exit),
        )
        icon = pystray.Icon("QingfuTodoTray", image, "轻浮待办", menu)
        icon.run_detached()
        api.tray_icon = icon
    except Exception:
        pass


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

    bg_color = "#111827" if api.settings.get("theme") == "dark" else "#F4F6FB"

    window = webview.create_window(
        title="轻浮待办",
        url=UI_FILE,
        js_api=api,
        width=PILL_W,
        height=PILL_H,
        x=x,
        y=y,
        resizable=False,
        frameless=True,
        on_top=True,
        easy_drag=False,
        min_size=(PILL_W, PILL_H),
        background_color=bg_color,
        text_select=True,
    )
    api.attach_window(window)

    def _fix_initial_bounds() -> None:
        try:
            if not api.is_expanded:
                window.resize(PILL_W, PILL_H)
                window.move(x, y)
        except Exception:
            pass
        # 隐藏任务栏按钮，只保留右下角托盘收纳图标
        hide_window_from_taskbar(window)
        if api.tray_icon is None:
            setup_tray(api)

    def _on_closed() -> None:
        api.stop_tray()

    window.events.loaded += _fix_initial_bounds
    window.events.closed += _on_closed

    # 优先使用 Windows 内置 Edge WebView2 (Chromium)
    if sys.platform == "win32":
        webview.start(gui="edgechromium", debug=False)
    else:
        webview.start(debug=False)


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
        handle = k32.CreateMutexW(None, False, "Local\\QingfuTodoFloatingWindowV2")
        if not handle:
            return True
        if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            k32.CloseHandle(handle)
            return False
        _SINGLE_INSTANCE_MUTEX = handle
        return True
    except Exception:
        return True


if __name__ == "__main__":
    if acquire_single_instance():
        main()
