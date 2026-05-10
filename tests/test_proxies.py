"""Unit tests for proxy profile management."""

from cloakbrowser.profiles import ProfileStore, assign_proxy, create_profile, create_proxy, get_profile, get_proxy


def test_proxy_crud_and_assignment():
    proxy = create_proxy("Proxy 1", "http://host:8080", proxy_id="p1", username="user", password="pass")
    profile = create_profile("Account")

    assigned = assign_proxy(profile.id, proxy.id)

    assert proxy.url == "http://user:pass@host:8080"
    assert assigned.proxy_id == "p1"
    assert get_profile(profile.id).proxy_id == "p1"
    assert get_proxy("p1").server == "http://host:8080"


def test_store_launch_kwargs_use_assigned_proxy():
    store = ProfileStore()
    proxy = store.create_proxy("Proxy 1", "http://host:8080", proxy_id="p1")
    profile = store.create_profile("Account", proxy_id=proxy.id)

    kwargs = store.build_profile_launch_kwargs(profile)

    assert kwargs["proxy"] == "http://host:8080"


def test_sync_profile_geo_updates_profile_and_proxy(monkeypatch):
    store = ProfileStore()
    proxy = store.create_proxy("Proxy 1", "http://host:8080", proxy_id="p1")
    profile = store.create_profile("Account", proxy_id=proxy.id)

    def fake_resolve(proxy_url):
        return "Asia/Tokyo", "ja-JP", "1.2.3.4"

    monkeypatch.setattr("cloakbrowser.geoip.resolve_proxy_geo_with_ip", fake_resolve)

    synced = store.sync_profile_geo(profile.id)
    checked_proxy = store.get_proxy(proxy.id)

    assert synced.timezone == "Asia/Tokyo"
    assert synced.locale == "ja-JP"
    assert checked_proxy.exit_ip == "1.2.3.4"
    assert checked_proxy.status == "ok"


def test_proxy_csv_export_omits_password_by_default(tmp_path):
    store = ProfileStore(tmp_path / "workspace")
    store.create_proxy("Proxy 1", "http://host:8080", proxy_id="p1", username="user", password="secret")
    csv_path = tmp_path / "proxies.csv"

    store.export_proxies_csv(csv_path)

    assert "secret" not in csv_path.read_text(encoding="utf-8")


def test_profile_csv_roundtrip(tmp_path):
    source = ProfileStore(tmp_path / "source")
    source.create_profile("Account", profile_id="account", fingerprint_profile="windows_chrome_desktop_default", tags="tag1")
    csv_path = tmp_path / "profiles.csv"
    source.export_profiles_csv(csv_path)

    target = ProfileStore(tmp_path / "target")
    imported = target.import_profiles_csv(csv_path)

    assert imported[0].id == "account"
    assert imported[0].fingerprint_profile == "windows_chrome_desktop_default"
    assert imported[0].tags == "tag1"
