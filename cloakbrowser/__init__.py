"""cloakbrowser — Stealth Chromium that passes every bot detection test.

Drop-in Playwright replacement with source-level fingerprint patches.

Usage:
    from cloakbrowser import launch

    browser = launch()
    page = browser.new_page()
    page.goto("https://protected-site.com")
    browser.close()
"""

from .browser import launch, launch_async, launch_context, launch_context_async, launch_persistent_context, launch_persistent_context_async, ProxySettings, build_args, maybe_resolve_geoip
from .config import CHROMIUM_VERSION, get_default_stealth_args
from .download import binary_info, check_for_update, clear_cache, ensure_binary
from .profiles import Profile, ProfileStore, bulk_create_profiles, create_profile, delete_profile, get_profile, get_profile_workspace, launch_profile, list_profiles, load_profile_dir, update_profile
from ._version import __version__

# Human-like behavioral layer (optional)
def __getattr__(name):
    if name == "HumanConfig":
        from .human.config import HumanConfig
        globals()["HumanConfig"] = HumanConfig
        return HumanConfig
    if name == "resolve_human_config":
        from .human.config import resolve_config
        globals()["resolve_human_config"] = resolve_config
        return resolve_config
    if name == "run_profile_gui":
        from .profile_gui import run_profile_gui
        globals()["run_profile_gui"] = run_profile_gui
        return run_profile_gui
    raise AttributeError(f"module 'cloakbrowser' has no attribute {name}")

__all__ = [
    "launch",
    "launch_async",
    "launch_context",
    "launch_context_async",
    "launch_persistent_context",
    "launch_persistent_context_async",
    "ensure_binary",
    "clear_cache",
    "binary_info",
    "check_for_update",
    "CHROMIUM_VERSION",
    "get_default_stealth_args",
    "build_args",
    "maybe_resolve_geoip",
    "ProxySettings",
    "Profile",
    "ProfileStore",
    "get_profile_workspace",
    "create_profile",
    "bulk_create_profiles",
    "load_profile_dir",
    "list_profiles",
    "get_profile",
    "update_profile",
    "delete_profile",
    "launch_profile",
    "run_profile_gui",
    "HumanConfig",
    "resolve_human_config",
    "__version__",
]

