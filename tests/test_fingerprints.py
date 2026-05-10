"""Unit tests for fingerprint presets."""

import pytest

from cloakbrowser.fingerprints import get_fingerprint_preset, list_fingerprint_presets
from cloakbrowser.profiles import build_profile_launch_kwargs, create_profile


def test_builtin_fingerprint_presets_are_valid():
    presets = list_fingerprint_presets()

    assert {preset.id for preset in presets} >= {
        "windows_chrome_desktop_default",
        "windows_chrome_desktop_1080p",
        "macos_chrome_desktop_default",
        "linux_chrome_desktop_default",
    }
    assert all(preset.browser_family == "chrome" for preset in presets)
    assert all(preset.device_type == "desktop" for preset in presets)


def test_unknown_fingerprint_preset_rejected():
    with pytest.raises(ValueError, match="Unknown fingerprint preset"):
        get_fingerprint_preset("missing")


def test_profile_launch_kwargs_apply_fingerprint_preset():
    profile = create_profile("Account", fingerprint_profile="windows_chrome_desktop_1080p")

    kwargs = build_profile_launch_kwargs(profile)

    assert kwargs["viewport"] == {"width": 1920, "height": 947}
    assert "--window-size=1920,1080" in kwargs["args"]
    assert "--fingerprint-platform=windows" in kwargs["args"]


def test_runtime_args_override_template_args():
    profile = create_profile("Account", fingerprint_profile="windows_chrome_desktop_1080p")

    kwargs = build_profile_launch_kwargs(profile, args=["--window-size=1366,768"])

    assert "--window-size=1366,768" in kwargs["args"]
    assert "--window-size=1920,1080" not in kwargs["args"]
