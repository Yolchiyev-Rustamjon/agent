"""
windows/overlay.py â€” Ikkilamchi monitorlar uchun overlay oynalarini boshqarish.
"""

import ctypes
import os
import threading
import time

import webview

_overlay_windows = []
_overlay_state = []
_lock = threading.Lock()


def _find_hwnd_by_title(title: str):
    user32 = ctypes.windll.user32
    return user32.FindWindowW(None, title)


def _topmost_loop(title: str, x: int, y: int, w: int, h: int, stop_event: threading.Event):
    user32 = ctypes.windll.user32
    hwnd_topmost = -1
    swp_framechanged = 0x0020
    swp_showwindow = 0x0040

    while not stop_event.is_set():
        hwnd = _find_hwnd_by_title(title)
        if hwnd:
            try:
                user32.SetWindowPos(
                    hwnd,
                    hwnd_topmost,
                    x,
                    y,
                    w,
                    h,
                    swp_framechanged | swp_showwindow,
                )
            except Exception:
                break
        time.sleep(0.5)


def create_overlays(secondary_monitors: list, base_dir: str) -> None:
    overlay_path = os.path.join(base_dir, "ui", "overlay.html")
    overlay_url = "file:///" + overlay_path.replace("\\", "/")

    destroy_overlays()

    for index, (x, y, w, h) in enumerate(secondary_monitors, start=1):
        title = f"AD BioGuard Overlay {index}"
        stop_event = threading.Event()

        window = webview.create_window(
            title,
            url=overlay_url,
            x=x,
            y=y,
            width=w,
            height=h,
            fullscreen=False,
            frameless=True,
            on_top=True,
            easy_drag=False,
            background_color="#020810",
        )

        def _on_shown(win_title=title, mx=x, my=y, mw=w, mh=h, evt=stop_event):
            time.sleep(0.3)
            threading.Thread(
                target=_topmost_loop,
                args=(win_title, mx, my, mw, mh, evt),
                daemon=True,
            ).start()

        window.events.shown += _on_shown

        with _lock:
            _overlay_windows.append(window)
            _overlay_state.append((title, stop_event))

        print(f"[overlay] ready @ {x},{y} {w}x{h} | {title}")


def destroy_overlays() -> None:
    with _lock:
        for title, stop_event in _overlay_state:
            stop_event.set()
            hwnd = _find_hwnd_by_title(title)
            if hwnd:
                ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)

        for window in _overlay_windows:
            try:
                window.destroy()
            except Exception:
                pass

        _overlay_windows.clear()
        _overlay_state.clear()


