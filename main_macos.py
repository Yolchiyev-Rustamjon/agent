"""macOS demo entrypoint for the cross-platform BioGuard Agent.

This launcher deliberately omits Windows lock/session APIs. It exercises the
same UI, API client, face provider, and remote approval provider using the
macOS platform adapter. It is not Windows login integration.
"""

import os

import webview

from platform_adapters.macos import MacOSPlatformAdapter
from windows.bioguard_api import BioGuardAPI


def main() -> None:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    ui_path = os.path.join(base_dir, "ui", "index.html")
    window = webview.create_window(
        "AD BioGuard — macOS Demo",
        url="file:///" + ui_path.replace("\\", "/"),
        width=1280,
        height=800,
        frameless=False,
        on_top=False,
        background_color="#040812",
        min_size=(800, 500),
    )

    platform_adapter = MacOSPlatformAdapter()
    api = BioGuardAPI(window, platform_adapter=platform_adapter)
    for name in (
        "get_config", "start_session", "capture_face", "start_face_qr_poll",
        "generate_qr_data_url", "stop_face_poll", "start_finger_poll",
        "stop_finger_poll", "hide_lock", "dev_exit", "offline_login",
        "start_autolock_monitor", "extend_session", "activate_org",
        "activate_personal", "start_internet_monitor", "set_personal_offline_password",
        "personal_offline_login", "set_admin_password", "admin_login",
        "get_lan_peers", "refresh_lan_peer", "lan_command", "lan_command_all",
    ):
        window.expose(getattr(api, name))

    platform_adapter.start_service()
    # Keep WebKit inspector disabled for the normal demo window. Enabling it
    # on Cocoa can emit NSWindow/WebInspector subview warnings and is not
    # needed to exercise the authentication flow.
    webview.start(debug=False)


if __name__ == "__main__":
    main()
