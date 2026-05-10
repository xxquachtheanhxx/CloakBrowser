"""User-Agent helpers that keep profile claims aligned with the Chromium binary."""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

from .config import get_binary_path, get_effective_version, get_local_binary_override

ProfilePlatform = Literal["windows", "macos", "linux"]


@dataclass(frozen=True)
class PlatformFingerprint:
    id: ProfilePlatform
    ua_platform_token: str
    navigator_platform: str
    user_agent_data_platform: str
    sec_ch_ua_platform: str
    architecture: str = "x86"
    bitness: str = "64"
    mobile: bool = False


PLATFORM_FINGERPRINTS: dict[ProfilePlatform, PlatformFingerprint] = {
    "windows": PlatformFingerprint(
        id="windows",
        ua_platform_token="Windows NT 10.0; Win64; x64",
        navigator_platform="Win32",
        user_agent_data_platform="Windows",
        sec_ch_ua_platform='"Windows"',
    ),
    "macos": PlatformFingerprint(
        id="macos",
        ua_platform_token="Macintosh; Intel Mac OS X 10_15_7",
        navigator_platform="MacIntel",
        user_agent_data_platform="macOS",
        sec_ch_ua_platform='"macOS"',
    ),
    "linux": PlatformFingerprint(
        id="linux",
        ua_platform_token="X11; Linux x86_64",
        navigator_platform="Linux x86_64",
        user_agent_data_platform="Linux",
        sec_ch_ua_platform='"Linux"',
    ),
}

_VERSION_RE = re.compile(r"(\d+)\.\d+\.\d+\.\d+")


@lru_cache(maxsize=4)
def get_chromium_version_for_user_agent() -> str:
    forced = os.environ.get("CLOAKBROWSER_UA_CHROME_VERSION")
    if forced and _VERSION_RE.search(forced):
        return _VERSION_RE.search(forced).group(1)  # type: ignore[union-attr]
    forced_major = os.environ.get("CLOAKBROWSER_UA_CHROME_MAJOR")
    if forced_major and forced_major.isdigit():
        return f"{forced_major}.0.0.0"

    override = get_local_binary_override()
    if override:
        detected = _read_binary_version(Path(override))
        if detected:
            return detected

    effective = get_effective_version()
    detected = _read_binary_version(get_binary_path(effective))
    return detected or effective


def get_chromium_major_version() -> str:
    return get_chromium_version_for_user_agent().split(".", 1)[0]


def get_platform_fingerprint(platform: ProfilePlatform) -> PlatformFingerprint:
    return PLATFORM_FINGERPRINTS[platform]


def build_user_agent(platform: ProfilePlatform = "windows", version: str | None = None) -> str:
    chromium_version = version or get_chromium_version_for_user_agent()
    major = chromium_version.split(".", 1)[0]
    platform_token = get_platform_fingerprint(platform).ua_platform_token
    return f"Mozilla/5.0 ({platform_token}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{major}.0.0.0 Safari/537.36"


def build_user_agent_arg(platform: ProfilePlatform = "windows", version: str | None = None) -> str:
    return f"--user-agent={build_user_agent(platform, version)}"


def build_sec_ch_ua_headers(platform: ProfilePlatform = "windows", version: str | None = None) -> dict[str, str]:
    chromium_version = version or get_chromium_version_for_user_agent()
    major = chromium_version.split(".", 1)[0]
    metadata = get_platform_fingerprint(platform)
    return {
        "sec-ch-ua": f'"Google Chrome";v="{major}", "Chromium";v="{major}", "Not=A?Brand";v="24"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": metadata.sec_ch_ua_platform,
    }


def build_platform_init_script(platform: ProfilePlatform = "windows", version: str | None = None, seed: int | None = None) -> str:
    metadata = get_platform_fingerprint(platform)
    chromium_version = version or get_chromium_version_for_user_agent()
    major = chromium_version.split(".", 1)[0]
    full_version = chromium_version
    brands = [
        {"brand": "Google Chrome", "version": major},
        {"brand": "Chromium", "version": major},
        {"brand": "Not=A?Brand", "version": "24"},
    ]
    full_version_list = [
        {"brand": "Google Chrome", "version": full_version},
        {"brand": "Chromium", "version": full_version},
        {"brand": "Not=A?Brand", "version": "24.0.0.0"},
    ]
    high_entropy_values = {
        "architecture": metadata.architecture,
        "bitness": metadata.bitness,
        "brands": brands,
        "fullVersionList": full_version_list,
        "mobile": metadata.mobile,
        "model": "",
        "platform": metadata.user_agent_data_platform,
        "platformVersion": "10.0.0" if platform == "windows" else "10.15.7" if platform == "macos" else "6.8.0",
        "uaFullVersion": full_version,
    }
    payload = {
        "navigatorPlatform": metadata.navigator_platform,
        "uaDataPlatform": metadata.user_agent_data_platform,
        "mobile": metadata.mobile,
        "maxTouchPoints": 0,
        "touchEvent": False,
        "brands": brands,
        "highEntropyValues": high_entropy_values,
    }
    payload_json = json.dumps(payload, ensure_ascii=False)
    return f"""
(() => {{
  const payload = {payload_json};
  const defineGetter = (target, property, value) => {{
    try {{ Object.defineProperty(target, property, {{ get: () => value, configurable: true }}); }} catch (_) {{}}
  }};
  const clone = (value) => JSON.parse(JSON.stringify(value));

  defineGetter(Navigator.prototype, 'platform', payload.navigatorPlatform);
  defineGetter(Navigator.prototype, 'maxTouchPoints', payload.maxTouchPoints);
  defineGetter(Navigator.prototype, 'msMaxTouchPoints', payload.maxTouchPoints);

  const userAgentData = {{
    get brands() {{ return clone(payload.brands); }},
    get mobile() {{ return payload.mobile; }},
    get platform() {{ return payload.uaDataPlatform; }},
    getHighEntropyValues: async (hints = []) => {{
      const values = {{}};
      for (const hint of hints) {{
        if (hint in payload.highEntropyValues) values[hint] = clone(payload.highEntropyValues[hint]);
      }}
      values.brands = clone(payload.brands);
      values.mobile = payload.mobile;
      values.platform = payload.uaDataPlatform;
      return values;
    }},
    toJSON: () => ({{
      brands: clone(payload.brands),
      mobile: payload.mobile,
      platform: payload.uaDataPlatform,
    }}),
  }};
  try {{
    Object.defineProperty(userAgentData.getHighEntropyValues, 'toString', {{
      value: () => 'function getHighEntropyValues() {{ [native code] }}',
      configurable: true,
    }});
  }} catch (_) {{}}
  defineGetter(Navigator.prototype, 'userAgentData', userAgentData);

  const chromeObject = window.chrome || {{}};
  if (!chromeObject.runtime) {{
    const runtime = {{
      OnInstalledReason: {{ CHROME_UPDATE: 'chrome_update', INSTALL: 'install', SHARED_MODULE_UPDATE: 'shared_module_update', UPDATE: 'update' }},
      OnRestartRequiredReason: {{ APP_UPDATE: 'app_update', OS_UPDATE: 'os_update', PERIODIC: 'periodic' }},
      PlatformArch: {{ ARM: 'arm', ARM64: 'arm64', MIPS: 'mips', MIPS64: 'mips64', X86_32: 'x86-32', X86_64: 'x86-64' }},
      PlatformNaclArch: {{ ARM: 'arm', MIPS: 'mips', MIPS64: 'mips64', X86_32: 'x86-32', X86_64: 'x86-64' }},
      PlatformOs: {{ ANDROID: 'android', CROS: 'cros', LINUX: 'linux', MAC: 'mac', OPENBSD: 'openbsd', WIN: 'win' }},
      RequestUpdateCheckStatus: {{ NO_UPDATE: 'no_update', THROTTLED: 'throttled', UPDATE_AVAILABLE: 'update_available' }},
      connect: () => ({{ onDisconnect: {{ addListener: () => undefined, removeListener: () => undefined }}, onMessage: {{ addListener: () => undefined, removeListener: () => undefined }}, postMessage: () => undefined }}),
      sendMessage: () => undefined,
    }};
    Object.defineProperty(chromeObject, 'runtime', {{ value: runtime, configurable: true }});
  }}
  Object.defineProperty(window, 'chrome', {{ value: chromeObject, configurable: true }});

}})();
""".strip()


def _read_binary_version(binary_path: Path) -> str | None:
    if not binary_path.exists():
        return None
    try:
        result = subprocess.run(
            [str(binary_path), "--version"],
            text=True,
            capture_output=True,
            timeout=5,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        return None
    text = f"{result.stdout}\n{result.stderr}"
    match = _VERSION_RE.search(text)
    return match.group(1) if match else None
