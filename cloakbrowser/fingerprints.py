"""Built-in fingerprint presets for local profile management."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

BrowserFamily = Literal["chrome"]
DeviceType = Literal["desktop"]
ProfilePlatform = Literal["windows", "macos", "linux"]
WindowMode = Literal["natural", "maximized", "fixed"]


@dataclass(frozen=True)
class FingerprintPreset:
    id: str
    name: str
    browser_family: BrowserFamily
    platform: ProfilePlatform
    device_type: DeviceType
    window_mode: WindowMode = "natural"
    screen_width: int | None = None
    screen_height: int | None = None
    viewport_width: int | None = None
    viewport_height: int | None = None
    webrtc_policy: str = "proxy"
    geoip_mode: str = "manual"
    launch_args: tuple[str, ...] = field(default_factory=tuple)

    def to_profile_fields(self) -> dict[str, object]:
        return {
            "fingerprint_profile": self.id,
            "browser_family": self.browser_family,
            "platform": self.platform,
            "device_type": self.device_type,
            "screen_width": self.screen_width,
            "screen_height": self.screen_height,
            "viewport_width": self.viewport_width,
            "viewport_height": self.viewport_height,
            "window_mode": self.window_mode,
            "webrtc_policy": self.webrtc_policy,
            "geoip_mode": self.geoip_mode,
        }


BUILTIN_PRESETS: dict[str, FingerprintPreset] = {
    "windows_chrome_desktop_default": FingerprintPreset(
        id="windows_chrome_desktop_default",
        name="Windows Chrome Desktop",
        browser_family="chrome",
        platform="windows",
        device_type="desktop",
        window_mode="maximized",
        launch_args=("--start-maximized",),
    ),
    "windows_chrome_desktop_1080p": FingerprintPreset(
        id="windows_chrome_desktop_1080p",
        name="Windows Chrome Desktop 1080p",
        browser_family="chrome",
        platform="windows",
        device_type="desktop",
        window_mode="fixed",
        screen_width=1920,
        screen_height=1080,
        launch_args=(
            "--window-size=1920,1080",
            "--fingerprint-screen-width=1920",
            "--fingerprint-screen-height=1080",
            "--fingerprint-storage-quota=20000",
            "--fingerprint-brand-version=148",
        ),
    ),
    "macos_chrome_desktop_default": FingerprintPreset(
        id="macos_chrome_desktop_default",
        name="macOS Chrome Desktop",
        browser_family="chrome",
        platform="macos",
        device_type="desktop",
        window_mode="natural",
    ),
    "linux_chrome_desktop_default": FingerprintPreset(
        id="linux_chrome_desktop_default",
        name="Linux Chrome Desktop",
        browser_family="chrome",
        platform="linux",
        device_type="desktop",
        window_mode="natural",
    ),
}


def list_fingerprint_presets() -> list[FingerprintPreset]:
    return list(BUILTIN_PRESETS.values())


def get_fingerprint_preset(preset_id: str | None) -> FingerprintPreset | None:
    if not preset_id:
        return None
    try:
        return BUILTIN_PRESETS[preset_id]
    except KeyError as exc:
        raise ValueError(f"Unknown fingerprint preset: {preset_id}") from exc
