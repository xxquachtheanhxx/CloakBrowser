"""Unit tests for User-Agent synchronization."""

from cloakbrowser.user_agent import (
    build_platform_init_script,
    build_sec_ch_ua_headers,
    build_user_agent,
    build_user_agent_arg,
    get_chromium_version_for_user_agent,
)


def test_build_user_agent_uses_chromium_major_version():
    ua = build_user_agent("windows", version="148.0.7600.1")

    assert "Windows NT 10.0; Win64; x64" in ua
    assert "Chrome/148.0.0.0" in ua


def test_build_user_agent_platform_tokens():
    assert "Macintosh; Intel Mac OS X 10_15_7" in build_user_agent("macos", version="148.0.7600.1")
    assert "X11; Linux x86_64" in build_user_agent("linux", version="148.0.7600.1")


def test_build_sec_ch_ua_headers_follow_platform():
    headers = build_sec_ch_ua_headers("macos", version="148.0.7600.1")

    assert headers["sec-ch-ua-platform"] == '"macOS"'
    assert 'v="148"' in headers["sec-ch-ua"]


def test_build_platform_init_script_sets_runtime_platform_and_client_hints():
    script = build_platform_init_script("linux", version="148.0.7600.1")

    assert "Navigator.prototype" in script
    assert "Linux x86_64" in script
    assert "userAgentData" in script
    assert "fullVersionList" in script
    assert "Chrome" in script
    assert "148.0.7600.1" in script


def test_build_platform_init_script_adds_chrome_runtime():
    script = build_platform_init_script("windows", version="148.0.7600.1")

    assert "chromeObject" in script
    assert "runtime" in script
    assert "sendMessage" in script


def test_build_platform_init_script_sets_desktop_touch_claims():
    script = build_platform_init_script("windows", version="148.0.7600.1")

    assert '"maxTouchPoints": 0' in script
    assert "Navigator.prototype, 'maxTouchPoints'" in script
    assert "Navigator.prototype, 'msMaxTouchPoints'" in script


def test_build_platform_init_script_does_not_patch_audio():
    script = build_platform_init_script("windows", version="148.0.7600.1", seed=12345)

    assert "audioSeed" not in script
    assert "AudioBuffer.prototype" not in script
    assert "AnalyserNode.prototype" not in script


def test_build_user_agent_arg():
    arg = build_user_agent_arg("windows", version="148.0.7600.1")

    assert arg.startswith("--user-agent=Mozilla/5.0")
    assert "Chrome/148.0.0.0" in arg


def test_user_agent_version_can_be_forced(monkeypatch):
    get_chromium_version_for_user_agent.cache_clear()
    monkeypatch.setenv("CLOAKBROWSER_UA_CHROME_MAJOR", "148")

    try:
        assert get_chromium_version_for_user_agent() == "148.0.0.0"
    finally:
        get_chromium_version_for_user_agent.cache_clear()
