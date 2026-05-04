"""
windows/overlay.py â€” Ikkilamchi monitorlar uchun overlay oynalarini boshqarish.
"""

import ctypes
import os
import threading
import time

import webview

_overlay_windows = []
_overlay_threads = []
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


def _run_overlay(x: int, y: int, w: int, h: int, overlay_url: str,
                 title: str, stop_event: threading.Event, win_holder: list):
    win = webview.create_window(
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
    win_holder[0] = win

    def _on_shown():
        time.sleep(0.3)
        threading.Thread(
            target=_topmost_loop,
            args=(title, x, y, w, h, stop_event),
            daemon=True,
        ).start()

    win.events.shown += _on_shown
    webview.start(gui="edgechromium", debug=False, private_mode=False)


def create_overlays(secondary_monitors: list, base_dir: str) -> None:
    global _overlay_windows, _overlay_threads

    overlay_path = os.path.join(base_dir, "ui", "overlay.html")
    overlay_url = "file:///" + overlay_path.replace("\\", "/")

    with _lock:
        _overlay_windows.clear()
        _overlay_threads.clear()

    for index, (x, y, w, h) in enumerate(secondary_monitors, start=1):
        stop_event = threading.Event()
        win_holder = [None]
        title = f"AD BioGuard Overlay {index}"

        thread = threading.Thread(
            target=_run_overlay,
            args=(x, y, w, h, overlay_url, title, stop_event, win_holder),
            daemon=True,
        )
        thread.start()

        with _lock:
            _overlay_windows.append((title, win_holder, stop_event))
            _overlay_threads.append(thread)

        print(f"[overlay] started @ {x},{y} {w}x{h} | {title}")


def destroy_overlays() -> None:
    with _lock:
        for title, win_holder, stop_event in _overlay_windows:
            stop_event.set()
            win = win_holder[0]
            if win:
                try:
                    win.destroy()
                except Exception:
                    pass

            hwnd = _find_hwnd_by_title(title)
            if hwnd:
                ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)

        _overlay_windows.clear()
        _overlay_threads.clear()
