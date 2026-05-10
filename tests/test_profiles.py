"""Unit tests for profile management."""

import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from cloakbrowser.profiles import (
    ProfileStore,
    build_profile_launch_kwargs,
    bulk_create_profiles,
    create_profile,
    delete_profile,
    get_profile,
    launch_profile,
    list_profiles,
    load_profile_dir,
    update_profile,
)


@pytest.fixture(autouse=True)
def _profile_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOAKBROWSER_CACHE_DIR", str(tmp_path))


def test_create_profile_creates_sqlite_metadata_and_data_dir(tmp_path):
    store = ProfileStore(tmp_path / "workspace")

    profile = store.create_profile("Account 1", proxy="http://proxy:8080", timezone="Asia/Tokyo", locale="ja-JP")

    assert (tmp_path / "workspace" / "profiles.db").exists()
    assert profile.id == "account-1"
    assert profile.name == "Account 1"
    assert profile.proxy == "http://proxy:8080"
    assert profile.timezone == "Asia/Tokyo"
    assert profile.locale == "ja-JP"
    assert profile.platform == "windows"
    assert profile.headless is False
    assert profile.humanize is True
    assert 10000 <= profile.fingerprint_seed <= 99999
    assert Path(profile.user_data_dir).exists()
    assert Path(profile.user_data_dir) == tmp_path / "workspace" / "data" / "account-1"


def test_list_and_get_profiles_by_id():
    create_profile("Bravo")
    alpha = create_profile("Alpha")

    assert [p.id for p in list_profiles()] == ["alpha", "bravo"]
    assert get_profile(alpha.id).name == "Alpha"
    assert get_profile("Alpha").id == alpha.id


def test_duplicate_profile_name_rejected():
    create_profile("Account")

    with pytest.raises(ValueError, match="already exists"):
        create_profile("Account")


def test_update_profile_keeps_id_stable():
    profile = create_profile("Old", platform="windows")

    updated = update_profile(profile.id, name="New", platform="macos", headless=True, humanize=False, notes="hello")

    assert updated.id == profile.id
    assert updated.name == "New"
    assert updated.platform == "macos"
    assert updated.headless is True
    assert updated.humanize is False
    assert updated.notes == "hello"
    assert get_profile("New").id == profile.id


def test_delete_profile_keeps_data_by_default():
    profile = create_profile("Account")
    data_dir = Path(profile.user_data_dir)

    deleted = delete_profile(profile.id)

    assert deleted.id == profile.id
    assert data_dir.exists()
    with pytest.raises(KeyError):
        get_profile(profile.id)


def test_delete_profile_can_delete_data():
    profile = create_profile("Account")
    data_dir = Path(profile.user_data_dir)

    delete_profile(profile.id, delete_data=True)

    assert not data_dir.exists()


def test_bulk_create_profiles():
    profiles = bulk_create_profiles(
        3,
        "Batch",
        id_prefix="batch",
        fingerprint_profile="windows_chrome_desktop_1080p",
        proxy_id=None,
        tags="batch, windows",
    )

    assert [p.id for p in profiles] == ["batch-001", "batch-002", "batch-003"]
    assert [p.name for p in profiles] == ["Batch 001", "Batch 002", "Batch 003"]
    assert len({p.fingerprint_seed for p in profiles}) == 3
    assert all(Path(p.user_data_dir).exists() for p in profiles)
    assert all(p.fingerprint_profile == "windows_chrome_desktop_1080p" for p in profiles)
    assert all(p.viewport_width == 1920 for p in profiles)
    assert all(p.tags == "batch, windows" for p in profiles)


def test_load_profile_dir_registers_external_data_path(tmp_path):
    external = tmp_path / "external-profile"
    external.mkdir()

    profile = load_profile_dir(external, profile_id="imported-001", name="Imported")

    assert profile.id == "imported-001"
    assert profile.user_data_dir == str(external)
    assert get_profile("imported-001").user_data_dir == str(external)


def test_json_migration(tmp_path):
    workspace = tmp_path / "profiles"
    workspace.mkdir()
    legacy_data = workspace / "legacy"
    legacy_data.mkdir()
    (workspace / "profiles.json").write_text(
        '{"legacy": {"id": "legacy", "name": "Legacy", "user_data_dir": "'
        + str(legacy_data).replace("\\", "\\\\")
        + '", "fingerprint_seed": 12345, "platform": "windows", "headless": false, "humanize": true}}',
        encoding="utf-8",
    )

    store = ProfileStore(workspace)
    profile = store.get_profile("legacy")

    assert profile.name == "Legacy"
    assert profile.fingerprint_seed == 12345
    assert profile.user_data_dir == str(legacy_data)


def test_build_profile_launch_kwargs():
    profile = create_profile(
        "Account",
        proxy="http://proxy:8080",
        timezone="Europe/Berlin",
        locale="de-DE",
        platform="windows",
        headless=False,
        humanize=True,
    )

    kwargs = build_profile_launch_kwargs(profile)

    assert kwargs["proxy"] == "http://proxy:8080"
    assert kwargs["timezone"] == "Europe/Berlin"
    assert kwargs["locale"] == "de-DE"
    assert kwargs["headless"] is False
    assert kwargs["humanize"] is True
    assert kwargs["viewport"] is None
    assert "Chrome/" in kwargs["user_agent"]
    assert kwargs["extra_http_headers"]["sec-ch-ua-platform"] == '"Windows"'
    assert "Win32" in kwargs["platform_init_script"]
    assert f"--fingerprint={profile.fingerprint_seed}" in kwargs["args"]
    assert "--fingerprint-platform=windows" in kwargs["args"]
    assert any(arg.startswith("--user-agent=") for arg in kwargs["args"])


def test_build_profile_launch_kwargs_runtime_overrides_do_not_mutate_profile():
    profile = create_profile("Account", proxy="http://stored:8080", headless=False)

    kwargs = build_profile_launch_kwargs(profile, proxy="http://runtime:8080", headless=True, geoip=True)

    assert kwargs["proxy"] == "http://runtime:8080"
    assert kwargs["headless"] is True
    assert kwargs["geoip"] is True
    assert get_profile(profile.id).proxy == "http://stored:8080"
    assert get_profile(profile.id).headless is False


def test_store_launch_kwargs_syncs_proxy_save_geo(monkeypatch, tmp_path):
    store = ProfileStore(tmp_path / "workspace")
    profile = store.create_profile("Account", proxy="http://proxy:8080", geoip_mode="proxy-save")

    def fake_resolve_proxy_geo_with_ip(_proxy_url):
        return "America/Los_Angeles", "en-US", "15.181.1.51"

    monkeypatch.setattr("cloakbrowser.geoip.resolve_proxy_geo_with_ip", fake_resolve_proxy_geo_with_ip)

    kwargs = store.build_profile_launch_kwargs(profile)
    updated = store.get_profile(profile.id)

    assert kwargs["timezone"] == "America/Los_Angeles"
    assert kwargs["locale"] == "en-US"
    assert kwargs["geoip"] is True
    assert updated.timezone == "America/Los_Angeles"
    assert updated.locale == "en-US"


def test_store_launch_kwargs_syncs_public_save_geo(monkeypatch, tmp_path):
    store = ProfileStore(tmp_path / "workspace")
    profile = store.create_profile("Account", geoip_mode="public-save")

    def fake_resolve_public_geo_with_ip():
        return "America/Los_Angeles", "en-US", "15.181.1.51"

    monkeypatch.setattr("cloakbrowser.geoip.resolve_public_geo_with_ip", fake_resolve_public_geo_with_ip)

    kwargs = store.build_profile_launch_kwargs(profile)
    updated = store.get_profile(profile.id)

    assert kwargs["timezone"] == "America/Los_Angeles"
    assert kwargs["locale"] == "en-US"
    assert "--fingerprint-webrtc-ip=15.181.1.51" in kwargs["args"]
    assert updated.timezone == "America/Los_Angeles"
    assert updated.locale == "en-US"


def test_store_launch_kwargs_uses_public_geo_without_saving(monkeypatch, tmp_path):
    store = ProfileStore(tmp_path / "workspace")
    profile = store.create_profile("Account", geoip_mode="public")

    def fake_resolve_public_geo_with_ip():
        return "America/Los_Angeles", "en-US", "15.181.1.51"

    monkeypatch.setattr("cloakbrowser.geoip.resolve_public_geo_with_ip", fake_resolve_public_geo_with_ip)

    kwargs = store.build_profile_launch_kwargs(profile)
    updated = store.get_profile(profile.id)

    assert kwargs["timezone"] == "America/Los_Angeles"
    assert kwargs["locale"] == "en-US"
    assert updated.timezone is None
    assert updated.locale is None


def test_store_launch_kwargs_sets_google_search_provider(tmp_path):
    store = ProfileStore(tmp_path / "workspace")
    profile = store.create_profile("Account")

    store.build_profile_launch_kwargs(profile)

    preferences = json.loads((Path(profile.user_data_dir) / "Default" / "Preferences").read_text(encoding="utf-8"))
    assert preferences["default_search_provider"]["name"] == "Google"
    assert preferences["default_search_provider"]["search_url"] == "https://www.google.com/search?q={searchTerms}"


def test_launch_profile_uses_persistent_context(monkeypatch):
    profile = create_profile("Account")
    context = MagicMock()
    calls = []

    def fake_launch_persistent_context(user_data_dir, **kwargs):
        calls.append((user_data_dir, kwargs))
        return context

    monkeypatch.setattr("cloakbrowser.browser.launch_persistent_context", fake_launch_persistent_context)

    result = launch_profile(profile.id, headless=True)

    assert result is context
    assert calls[0][0] == profile.user_data_dir
    assert calls[0][1]["headless"] is True
    assert f"--fingerprint={profile.fingerprint_seed}" in calls[0][1]["args"]


def test_cli_profile_smoke(tmp_path):
    workspace = tmp_path / "workspace"
    env = os.environ.copy()

    create = subprocess.run(
        [sys.executable, "-m", "cloakbrowser", "profile", "create", "--workspace", str(workspace), "--id", "test-001", "--name", "Test", "--notes", "hello"],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
    assert "Created profile test-001: Test" in create.stdout

    bulk = subprocess.run(
        [sys.executable, "-m", "cloakbrowser", "profile", "bulk-create", "--workspace", str(workspace), "--count", "2", "--name-prefix", "Batch", "--id-prefix", "batch"],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
    assert "Created 2 profiles" in bulk.stdout

    external = tmp_path / "external"
    external.mkdir()
    load = subprocess.run(
        [sys.executable, "-m", "cloakbrowser", "profile", "load-dir", "--workspace", str(workspace), str(external), "--id", "imported", "--name", "Imported"],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
    assert "Loaded profile imported: Imported" in load.stdout

    list_result = subprocess.run(
        [sys.executable, "-m", "cloakbrowser", "profile", "list", "--workspace", str(workspace)],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
    assert "test-001\tTest" in list_result.stdout
    assert "batch-001\tBatch 001" in list_result.stdout
    assert "imported\tImported" in list_result.stdout
