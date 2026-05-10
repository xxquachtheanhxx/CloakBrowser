"""Profile management for CloakBrowser persistent browser identities."""

from __future__ import annotations

import csv
import json
import re
import secrets
import shutil
import sqlite3
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from .config import get_cache_dir

ProfilePlatform = Literal["windows", "macos", "linux"]
_VALID_PLATFORMS = {"windows", "macos", "linux"}
_GEOIP_MODES = {"manual", "proxy", "proxy-save", "public", "public-save"}
_WEBRTC_POLICIES = {"manual", "proxy", "disabled"}
_WINDOW_MODES = {"natural", "maximized", "fixed"}
GOOGLE_SEARCH_PROVIDER = {
    "enabled": True,
    "name": "Google",
    "keyword": "google.com",
    "search_url": "https://www.google.com/search?q={searchTerms}",
    "suggest_url": "https://www.google.com/complete/search?client=chrome&q={searchTerms}",
    "instant_url": "https://www.google.com/search?q={searchTerms}&sourceid=chrome&ie=UTF-8",
    "icon_url": "https://www.google.com/favicon.ico",
    "encodings": "UTF-8",
}
_PROFILE_EXTRA_COLUMNS = {
    "fingerprint_profile": "TEXT",
    "browser_family": "TEXT DEFAULT 'chrome'",
    "device_type": "TEXT DEFAULT 'desktop'",
    "screen_width": "INTEGER",
    "screen_height": "INTEGER",
    "viewport_width": "INTEGER",
    "viewport_height": "INTEGER",
    "window_mode": "TEXT DEFAULT 'natural'",
    "webrtc_policy": "TEXT DEFAULT 'proxy'",
    "geoip_mode": "TEXT DEFAULT 'manual'",
    "proxy_id": "TEXT",
    "tags": "TEXT",
}


@dataclass
class Profile:
    id: str
    name: str
    user_data_dir: str
    fingerprint_seed: int
    platform: ProfilePlatform = "windows"
    proxy: str | None = None
    timezone: str | None = None
    locale: str | None = None
    headless: bool = False
    humanize: bool = True
    notes: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    data_path: str | None = None
    fingerprint_profile: str | None = None
    browser_family: str = "chrome"
    device_type: str = "desktop"
    screen_width: int | None = None
    screen_height: int | None = None
    viewport_width: int | None = None
    viewport_height: int | None = None
    window_mode: str = "natural"
    webrtc_policy: str = "proxy"
    geoip_mode: str = "manual"
    proxy_id: str | None = None
    tags: str | None = None

    @classmethod
    def from_row(cls, row: sqlite3.Row, store: "ProfileStore") -> "Profile":
        data_path = row["data_path"]
        user_data_dir = data_path or str(store.profile_data_dir(row["id"]))
        return cls(
            id=row["id"],
            name=row["name"],
            user_data_dir=user_data_dir,
            fingerprint_seed=row["fingerprint_seed"],
            platform=row["platform"],
            proxy=row["proxy"],
            timezone=row["timezone"],
            locale=row["locale"],
            headless=bool(row["headless"]),
            humanize=bool(row["humanize"]),
            notes=row["notes"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            data_path=data_path,
            fingerprint_profile=row["fingerprint_profile"],
            browser_family=row["browser_family"] or "chrome",
            device_type=row["device_type"] or "desktop",
            screen_width=row["screen_width"],
            screen_height=row["screen_height"],
            viewport_width=row["viewport_width"],
            viewport_height=row["viewport_height"],
            window_mode=row["window_mode"] or "natural",
            webrtc_policy=row["webrtc_policy"] or "proxy",
            geoip_mode=row["geoip_mode"] or "manual",
            proxy_id=row["proxy_id"],
            tags=row["tags"],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "user_data_dir": self.user_data_dir,
            "fingerprint_seed": self.fingerprint_seed,
            "platform": self.platform,
            "proxy": self.proxy,
            "timezone": self.timezone,
            "locale": self.locale,
            "headless": self.headless,
            "humanize": self.humanize,
            "notes": self.notes,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "data_path": self.data_path,
            "fingerprint_profile": self.fingerprint_profile,
            "browser_family": self.browser_family,
            "device_type": self.device_type,
            "screen_width": self.screen_width,
            "screen_height": self.screen_height,
            "viewport_width": self.viewport_width,
            "viewport_height": self.viewport_height,
            "window_mode": self.window_mode,
            "webrtc_policy": self.webrtc_policy,
            "geoip_mode": self.geoip_mode,
            "proxy_id": self.proxy_id,
            "tags": self.tags,
        }


@dataclass
class ProxyProfile:
    id: str
    name: str
    server: str
    username: str | None = None
    password: str | None = None
    country: str | None = None
    timezone: str | None = None
    locale: str | None = None
    exit_ip: str | None = None
    status: str | None = None
    last_checked_at: str | None = None
    notes: str | None = None
    created_at: str | None = None
    updated_at: str | None = None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "ProxyProfile":
        return cls(
            id=row["id"],
            name=row["name"],
            server=row["server"],
            username=row["username"],
            password=row["password"],
            country=row["country"],
            timezone=row["timezone"],
            locale=row["locale"],
            exit_ip=row["exit_ip"],
            status=row["status"],
            last_checked_at=row["last_checked_at"],
            notes=row["notes"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    @property
    def url(self) -> str:
        if not self.username:
            return self.server
        from urllib.parse import quote, urlsplit, urlunsplit

        parts = urlsplit(self.server)
        netloc = parts.netloc
        if self.password:
            auth = f"{quote(self.username)}:{quote(self.password)}"
        else:
            auth = quote(self.username)
        if "@" not in netloc:
            netloc = f"{auth}@{netloc}"
        return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


class ProfileStore:
    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root) if root else get_profile_workspace()
        self.db_path = self.root / "profiles.db"
        self.data_dir = self.root / "data"
        self.init_db()
        self.migrate_json_if_needed()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS profiles (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL UNIQUE,
                    fingerprint_seed INTEGER NOT NULL,
                    platform TEXT NOT NULL DEFAULT 'windows',
                    proxy TEXT,
                    timezone TEXT,
                    locale TEXT,
                    headless INTEGER NOT NULL DEFAULT 0,
                    humanize INTEGER NOT NULL DEFAULT 1,
                    notes TEXT,
                    data_path TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    fingerprint_profile TEXT,
                    browser_family TEXT DEFAULT 'chrome',
                    device_type TEXT DEFAULT 'desktop',
                    screen_width INTEGER,
                    screen_height INTEGER,
                    viewport_width INTEGER,
                    viewport_height INTEGER,
                    window_mode TEXT DEFAULT 'natural',
                    webrtc_policy TEXT DEFAULT 'proxy',
                    geoip_mode TEXT DEFAULT 'manual',
                    proxy_id TEXT,
                    tags TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS proxies (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    server TEXT NOT NULL,
                    username TEXT,
                    password TEXT,
                    country TEXT,
                    timezone TEXT,
                    locale TEXT,
                    exit_ip TEXT,
                    status TEXT,
                    last_checked_at TEXT,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS fingerprint_templates (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    browser_family TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    device_type TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            self._add_missing_columns(conn, "profiles", _PROFILE_EXTRA_COLUMNS)

    def _add_missing_columns(self, conn: sqlite3.Connection, table: str, columns: dict[str, str]) -> None:
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        for name, definition in columns.items():
            if name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")

    def profile_data_dir(self, profile_id: str) -> Path:
        return self.data_dir / profile_id

    def create_profile(
        self,
        name: str,
        proxy: str | None = None,
        timezone: str | None = None,
        locale: str | None = None,
        platform: ProfilePlatform = "windows",
        headless: bool = False,
        humanize: bool = True,
        notes: str | None = None,
        profile_id: str | None = None,
        data_path: str | Path | None = None,
        fingerprint_profile: str | None = None,
        browser_family: str = "chrome",
        device_type: str = "desktop",
        screen_width: int | None = None,
        screen_height: int | None = None,
        viewport_width: int | None = None,
        viewport_height: int | None = None,
        window_mode: str = "natural",
        webrtc_policy: str = "proxy",
        geoip_mode: str = "manual",
        proxy_id: str | None = None,
        tags: str | None = None,
    ) -> Profile:
        name = _require_name(name)
        platform = _validate_platform(platform)
        if fingerprint_profile:
            from .fingerprints import get_fingerprint_preset

            preset = get_fingerprint_preset(fingerprint_profile)
            if preset:
                platform = preset.platform
                browser_family = preset.browser_family
                device_type = preset.device_type
                screen_width = screen_width if screen_width is not None else preset.screen_width
                screen_height = screen_height if screen_height is not None else preset.screen_height
                viewport_width = viewport_width if viewport_width is not None else preset.viewport_width
                viewport_height = viewport_height if viewport_height is not None else preset.viewport_height
                window_mode = preset.window_mode
                webrtc_policy = preset.webrtc_policy
                geoip_mode = preset.geoip_mode
        window_mode = _validate_choice("window_mode", window_mode, _WINDOW_MODES)
        webrtc_policy = _validate_choice("webrtc_policy", webrtc_policy, _WEBRTC_POLICIES)
        geoip_mode = _validate_choice("geoip_mode", geoip_mode, _GEOIP_MODES)
        pid = self._make_profile_id(name, profile_id)
        now = _now()
        resolved_data_path = str(Path(data_path)) if data_path else None
        self.profile_data_dir(pid).mkdir(parents=True, exist_ok=True)

        try:
            with self.connect() as conn:
                conn.execute(
                    """
                    INSERT INTO profiles (
                        id, name, fingerprint_seed, platform, proxy, timezone, locale,
                        headless, humanize, notes, data_path, created_at, updated_at,
                        fingerprint_profile, browser_family, device_type, screen_width,
                        screen_height, viewport_width, viewport_height, window_mode,
                        webrtc_policy, geoip_mode, proxy_id, tags
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pid,
                        name,
                        secrets.randbelow(90000) + 10000,
                        platform,
                        proxy,
                        timezone,
                        locale,
                        int(headless),
                        int(humanize),
                        notes,
                        resolved_data_path,
                        now,
                        now,
                        fingerprint_profile,
                        browser_family,
                        device_type,
                        screen_width,
                        screen_height,
                        viewport_width,
                        viewport_height,
                        window_mode,
                        webrtc_policy,
                        geoip_mode,
                        proxy_id,
                        tags,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Profile id or name already exists: {pid} / {name}") from exc
        return self.get_profile(pid)

    def bulk_create_profiles(
        self,
        count: int,
        name_prefix: str,
        id_prefix: str | None = None,
        proxy: str | None = None,
        timezone: str | None = None,
        locale: str | None = None,
        platform: ProfilePlatform = "windows",
        headless: bool = False,
        humanize: bool = True,
        notes: str | None = None,
        fingerprint_profile: str | None = None,
        proxy_id: str | None = None,
        tags: str | None = None,
    ) -> list[Profile]:
        if count < 1:
            raise ValueError("count must be at least 1")
        width = max(3, len(str(count)))
        created = []
        for idx in range(1, count + 1):
            suffix = str(idx).zfill(width)
            profile_id = f"{id_prefix or _slugify(name_prefix)}-{suffix}"
            name = f"{name_prefix} {suffix}"
            created.append(
                self.create_profile(
                    name=name,
                    proxy=proxy,
                    timezone=timezone,
                    locale=locale,
                    platform=platform,
                    headless=headless,
                    humanize=humanize,
                    notes=notes,
                    profile_id=profile_id,
                    fingerprint_profile=fingerprint_profile,
                    proxy_id=proxy_id,
                    tags=tags,
                )
            )
        return created

    def list_profiles(self) -> list[Profile]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM profiles ORDER BY id").fetchall()
        return [Profile.from_row(row, self) for row in rows]

    def get_profile(self, profile_id_or_name: str) -> Profile:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM profiles WHERE id = ?", (profile_id_or_name,)).fetchone()
            if row is None:
                row = conn.execute("SELECT * FROM profiles WHERE name = ?", (profile_id_or_name,)).fetchone()
        if row is None:
            raise KeyError(f"Profile not found: {profile_id_or_name}")
        return Profile.from_row(row, self)

    def update_profile(self, profile_id_or_name: str, **fields: Any) -> Profile:
        profile = self.get_profile(profile_id_or_name)
        allowed = {
            "name", "proxy", "timezone", "locale", "platform", "headless", "humanize", "notes", "data_path",
            "fingerprint_profile", "browser_family", "device_type", "screen_width", "screen_height",
            "viewport_width", "viewport_height", "window_mode", "webrtc_policy", "geoip_mode", "proxy_id", "tags",
        }
        unknown = set(fields) - allowed
        if unknown:
            raise ValueError(f"Unknown profile fields: {', '.join(sorted(unknown))}")

        updates: dict[str, Any] = {}
        for key, value in fields.items():
            if value is None:
                continue
            if key == "name":
                value = _require_name(value)
            if key == "platform":
                value = _validate_platform(value)
            if key == "fingerprint_profile" and value:
                from .fingerprints import get_fingerprint_preset

                get_fingerprint_preset(value)
            if key == "window_mode":
                value = _validate_choice("window_mode", value, _WINDOW_MODES)
            if key == "webrtc_policy":
                value = _validate_choice("webrtc_policy", value, _WEBRTC_POLICIES)
            if key == "geoip_mode":
                value = _validate_choice("geoip_mode", value, _GEOIP_MODES)
            if key in {"headless", "humanize"}:
                value = int(value)
            if key == "data_path":
                value = str(Path(value))
            updates[key] = value

        if not updates:
            return profile

        updates["updated_at"] = _now()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        values = list(updates.values()) + [profile.id]
        try:
            with self.connect() as conn:
                conn.execute(f"UPDATE profiles SET {assignments} WHERE id = ?", values)
        except sqlite3.IntegrityError as exc:
            raise ValueError("Profile name already exists") from exc
        return self.get_profile(profile.id)

    def delete_profile(self, profile_id_or_name: str, delete_data: bool = False) -> Profile:
        profile = self.get_profile(profile_id_or_name)
        with self.connect() as conn:
            conn.execute("DELETE FROM profiles WHERE id = ?", (profile.id,))
        if delete_data:
            shutil.rmtree(profile.user_data_dir, ignore_errors=True)
        return profile

    def create_proxy(
        self,
        name: str,
        server: str,
        proxy_id: str | None = None,
        username: str | None = None,
        password: str | None = None,
        country: str | None = None,
        timezone: str | None = None,
        locale: str | None = None,
        notes: str | None = None,
    ) -> ProxyProfile:
        name = _require_name(name)
        if not server.strip():
            raise ValueError("Proxy server is required")
        pid = self._make_proxy_id(name, proxy_id)
        now = _now()
        try:
            with self.connect() as conn:
                conn.execute(
                    """
                    INSERT INTO proxies (
                        id, name, server, username, password, country, timezone, locale,
                        status, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (pid, name, server.strip(), username, password, country, timezone, locale, "unchecked", notes, now, now),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Proxy id already exists: {pid}") from exc
        return self.get_proxy(pid)

    def list_proxies(self) -> list[ProxyProfile]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM proxies ORDER BY id").fetchall()
        return [ProxyProfile.from_row(row) for row in rows]

    def get_proxy(self, proxy_id: str) -> ProxyProfile:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM proxies WHERE id = ?", (proxy_id,)).fetchone()
        if row is None:
            raise KeyError(f"Proxy not found: {proxy_id}")
        return ProxyProfile.from_row(row)

    def update_proxy(self, proxy_id: str, **fields: Any) -> ProxyProfile:
        self.get_proxy(proxy_id)
        allowed = {"name", "server", "username", "password", "country", "timezone", "locale", "exit_ip", "status", "last_checked_at", "notes"}
        unknown = set(fields) - allowed
        if unknown:
            raise ValueError(f"Unknown proxy fields: {', '.join(sorted(unknown))}")
        updates = {key: value for key, value in fields.items() if value is not None}
        if "name" in updates:
            updates["name"] = _require_name(updates["name"])
        if not updates:
            return self.get_proxy(proxy_id)
        updates["updated_at"] = _now()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        values = list(updates.values()) + [proxy_id]
        with self.connect() as conn:
            conn.execute(f"UPDATE proxies SET {assignments} WHERE id = ?", values)
        return self.get_proxy(proxy_id)

    def delete_proxy(self, proxy_id: str) -> ProxyProfile:
        proxy = self.get_proxy(proxy_id)
        with self.connect() as conn:
            conn.execute("UPDATE profiles SET proxy_id = NULL WHERE proxy_id = ?", (proxy.id,))
            conn.execute("DELETE FROM proxies WHERE id = ?", (proxy.id,))
        return proxy

    def assign_proxy(self, profile_id_or_name: str, proxy_id: str | None) -> Profile:
        if proxy_id is not None:
            self.get_proxy(proxy_id)
        return self.update_profile(profile_id_or_name, proxy_id=proxy_id)

    def check_proxy(self, proxy_id: str, save: bool = True) -> ProxyProfile:
        proxy = self.get_proxy(proxy_id)
        try:
            from .geoip import resolve_proxy_geo_with_ip

            timezone, locale, exit_ip = resolve_proxy_geo_with_ip(proxy.url)
            fields = {
                "timezone": timezone,
                "locale": locale,
                "exit_ip": exit_ip,
                "status": "ok" if exit_ip else "unknown",
                "last_checked_at": _now(),
            }
        except Exception as exc:
            fields = {"status": f"error: {exc}", "last_checked_at": _now()}
        if save:
            return self.update_proxy(proxy.id, **fields)
        return ProxyProfile(**{**proxy.__dict__, **fields})

    def sync_profile_geo(self, profile_id_or_name: str) -> Profile:
        profile = self.get_profile(profile_id_or_name)
        proxy_url = self._profile_proxy_url(profile)
        if not proxy_url:
            raise ValueError(f"Profile has no proxy: {profile.id}")
        from .geoip import resolve_proxy_geo_with_ip

        timezone, locale, exit_ip = resolve_proxy_geo_with_ip(proxy_url)
        updates: dict[str, Any] = {}
        if timezone:
            updates["timezone"] = timezone
        if locale:
            updates["locale"] = locale
        if profile.proxy_id:
            self.update_proxy(profile.proxy_id, timezone=timezone, locale=locale, exit_ip=exit_ip, status="ok" if exit_ip else "unknown", last_checked_at=_now())
        return self.update_profile(profile.id, **updates) if updates else profile

    def _profile_proxy_url(self, profile: Profile) -> str | None:
        if profile.proxy_id:
            return self.get_proxy(profile.proxy_id).url
        return profile.proxy

    def build_profile_launch_kwargs(self, profile: Profile, **overrides: Any) -> dict[str, Any]:
        if profile.geoip_mode == "proxy-save":
            profile = self.sync_profile_geo(profile.id)
        elif profile.geoip_mode in {"public", "public-save"}:
            from .geoip import resolve_public_geo_with_ip

            timezone, locale, exit_ip = resolve_public_geo_with_ip()
            if profile.geoip_mode == "public-save":
                updates: dict[str, Any] = {}
                if timezone:
                    updates["timezone"] = timezone
                if locale:
                    updates["locale"] = locale
                if updates:
                    profile = self.update_profile(profile.id, **updates)
            if timezone and "timezone" not in overrides:
                overrides["timezone"] = timezone
            if locale and "locale" not in overrides:
                overrides["locale"] = locale
            if exit_ip:
                args = list(overrides.pop("args", []) or [])
                if not any(arg.startswith("--fingerprint-webrtc-ip") for arg in args):
                    args.append(f"--fingerprint-webrtc-ip={exit_ip}")
                overrides["args"] = args
        if "proxy" not in overrides:
            proxy_url = self._profile_proxy_url(profile)
            if proxy_url:
                overrides["proxy"] = proxy_url
        if profile.geoip_mode in {"proxy", "proxy-save"} and "geoip" not in overrides:
            overrides["geoip"] = True
        self.ensure_chromium_preferences(profile)
        return build_profile_launch_kwargs(profile, **overrides)

    def ensure_chromium_preferences(self, profile: Profile) -> None:
        preferences_path = Path(profile.user_data_dir) / "Default" / "Preferences"
        preferences_path.parent.mkdir(parents=True, exist_ok=True)
        preferences: dict[str, Any] = {}
        if preferences_path.exists():
            try:
                preferences = json.loads(preferences_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                preferences = {}
        preferences["default_search_provider"] = deepcopy(GOOGLE_SEARCH_PROVIDER)
        preferences.setdefault("search", {})["suggest_enabled"] = True
        preferences.setdefault("profile", {})["default_content_setting_values"] = preferences.get("profile", {}).get("default_content_setting_values", {})
        preferences_path.write_text(json.dumps(preferences, ensure_ascii=False, indent=2), encoding="utf-8")

    def export_profiles_csv(self, path: str | Path) -> None:
        fields = ["id", "name", "proxy_id", "proxy", "timezone", "locale", "platform", "fingerprint_profile", "headless", "humanize", "tags", "notes", "data_path"]
        with Path(path).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            for profile in self.list_profiles():
                data = profile.to_dict()
                writer.writerow({field: data.get(field) for field in fields})

    def import_profiles_csv(self, path: str | Path, update_existing: bool = False) -> list[Profile]:
        created: list[Profile] = []
        with Path(path).open("r", newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                profile_id = row.get("id") or None
                fields = {
                    "name": row.get("name") or profile_id or "Profile",
                    "proxy_id": row.get("proxy_id") or None,
                    "proxy": row.get("proxy") or None,
                    "timezone": row.get("timezone") or None,
                    "locale": row.get("locale") or None,
                    "platform": row.get("platform") or "windows",
                    "fingerprint_profile": row.get("fingerprint_profile") or None,
                    "headless": _parse_bool(row.get("headless"), False),
                    "humanize": _parse_bool(row.get("humanize"), True),
                    "tags": row.get("tags") or None,
                    "notes": row.get("notes") or None,
                    "data_path": row.get("data_path") or None,
                }
                if profile_id and self._profile_exists(profile_id):
                    if not update_existing:
                        raise ValueError(f"Profile already exists: {profile_id}")
                    created.append(self.update_profile(profile_id, **fields))
                else:
                    created.append(self.create_profile(profile_id=profile_id, **fields))
        return created

    def export_proxies_csv(self, path: str | Path, include_passwords: bool = False) -> None:
        fields = ["id", "name", "server", "username", "password", "country", "timezone", "locale", "notes"]
        with Path(path).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            for proxy in self.list_proxies():
                data = proxy.__dict__.copy()
                if not include_passwords:
                    data["password"] = None
                writer.writerow({field: data.get(field) for field in fields})

    def import_proxies_csv(self, path: str | Path, update_existing: bool = False) -> list[ProxyProfile]:
        imported: list[ProxyProfile] = []
        with Path(path).open("r", newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                proxy_id = row.get("id") or None
                fields = {
                    "name": row.get("name") or proxy_id or "Proxy",
                    "server": row.get("server") or "",
                    "username": row.get("username") or None,
                    "password": row.get("password") or None,
                    "country": row.get("country") or None,
                    "timezone": row.get("timezone") or None,
                    "locale": row.get("locale") or None,
                    "notes": row.get("notes") or None,
                }
                if proxy_id and self._proxy_exists(proxy_id):
                    if not update_existing:
                        raise ValueError(f"Proxy already exists: {proxy_id}")
                    imported.append(self.update_proxy(proxy_id, **fields))
                else:
                    imported.append(self.create_proxy(proxy_id=proxy_id, **fields))
        return imported

    def load_existing_profile_dir(
        self,
        path: str | Path,
        profile_id: str | None = None,
        name: str | None = None,
        proxy: str | None = None,
        timezone: str | None = None,
        locale: str | None = None,
        platform: ProfilePlatform = "windows",
        headless: bool = False,
        humanize: bool = True,
        notes: str | None = None,
        fingerprint_profile: str | None = None,
        proxy_id: str | None = None,
        tags: str | None = None,
    ) -> Profile:
        data_path = Path(path)
        if not data_path.exists() or not data_path.is_dir():
            raise FileNotFoundError(f"Profile directory not found: {data_path}")
        display_name = name or data_path.name
        return self.create_profile(
            name=display_name,
            proxy=proxy,
            timezone=timezone,
            locale=locale,
            platform=platform,
            headless=headless,
            humanize=humanize,
            notes=notes,
            profile_id=profile_id or data_path.name,
            data_path=data_path,
            fingerprint_profile=fingerprint_profile,
            proxy_id=proxy_id,
            tags=tags,
        )

    def migrate_json_if_needed(self) -> None:
        legacy = self.root / "profiles.json"
        if not legacy.exists():
            return
        with self.connect() as conn:
            existing = conn.execute("SELECT COUNT(*) FROM profiles").fetchone()[0]
        if existing:
            return

        data = json.loads(legacy.read_text(encoding="utf-8"))
        for item in data.values():
            pid = item["id"]
            now = _now()
            data_path = item.get("user_data_dir")
            if data_path:
                data_path = str(Path(data_path))
            with self.connect() as conn:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO profiles (
                        id, name, fingerprint_seed, platform, proxy, timezone, locale,
                        headless, humanize, notes, data_path, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pid,
                        item.get("name", pid),
                        item.get("fingerprint_seed", secrets.randbelow(90000) + 10000),
                        item.get("platform", "windows"),
                        item.get("proxy"),
                        item.get("timezone"),
                        item.get("locale"),
                        int(item.get("headless", False)),
                        int(item.get("humanize", True)),
                        item.get("notes"),
                        data_path,
                        now,
                        now,
                    ),
                )

    def _make_profile_id(self, name: str, profile_id: str | None) -> str:
        if profile_id:
            pid = _slugify(profile_id)
            if not pid:
                raise ValueError("Profile id must contain at least one letter or number")
            return pid
        base = _slugify(name) or "profile"
        pid = base
        while self._profile_exists(pid):
            pid = f"{base}-{secrets.token_hex(2)}"
        return pid

    def _profile_exists(self, profile_id: str) -> bool:
        with self.connect() as conn:
            row = conn.execute("SELECT 1 FROM profiles WHERE id = ?", (profile_id,)).fetchone()
        return row is not None

    def _make_proxy_id(self, name: str, proxy_id: str | None) -> str:
        if proxy_id:
            pid = _slugify(proxy_id)
            if not pid:
                raise ValueError("Proxy id must contain at least one letter or number")
            return pid
        base = _slugify(name) or "proxy"
        pid = base
        suffix = 1
        while self._proxy_exists(pid):
            suffix += 1
            pid = f"{base}-{suffix}"
        return pid

    def _proxy_exists(self, proxy_id: str) -> bool:
        with self.connect() as conn:
            row = conn.execute("SELECT 1 FROM proxies WHERE id = ?", (proxy_id,)).fetchone()
        return row is not None


def get_profile_workspace() -> Path:
    return Path(get_cache_dir()) / "profiles"


def create_profile(
    name: str,
    proxy: str | None = None,
    timezone: str | None = None,
    locale: str | None = None,
    platform: ProfilePlatform = "windows",
    headless: bool = False,
    humanize: bool = True,
    notes: str | None = None,
    profile_id: str | None = None,
    workspace: str | Path | None = None,
    **kwargs: Any,
) -> Profile:
    return ProfileStore(workspace).create_profile(name, proxy, timezone, locale, platform, headless, humanize, notes, profile_id, **kwargs)


def bulk_create_profiles(count: int, name_prefix: str, id_prefix: str | None = None, workspace: str | Path | None = None, **kwargs: Any) -> list[Profile]:
    return ProfileStore(workspace).bulk_create_profiles(count, name_prefix, id_prefix, **kwargs)


def load_profile_dir(path: str | Path, workspace: str | Path | None = None, **kwargs: Any) -> Profile:
    return ProfileStore(workspace).load_existing_profile_dir(path, **kwargs)


def list_profiles(workspace: str | Path | None = None) -> list[Profile]:
    return ProfileStore(workspace).list_profiles()


def get_profile(profile_id_or_name: str, workspace: str | Path | None = None) -> Profile:
    return ProfileStore(workspace).get_profile(profile_id_or_name)


def update_profile(profile_id_or_name: str, workspace: str | Path | None = None, **fields: Any) -> Profile:
    return ProfileStore(workspace).update_profile(profile_id_or_name, **fields)


def delete_profile(profile_id_or_name: str, delete_data: bool = False, workspace: str | Path | None = None) -> Profile:
    return ProfileStore(workspace).delete_profile(profile_id_or_name, delete_data=delete_data)


def create_proxy(name: str, server: str, workspace: str | Path | None = None, **kwargs: Any) -> ProxyProfile:
    return ProfileStore(workspace).create_proxy(name=name, server=server, **kwargs)


def list_proxies(workspace: str | Path | None = None) -> list[ProxyProfile]:
    return ProfileStore(workspace).list_proxies()


def get_proxy(proxy_id: str, workspace: str | Path | None = None) -> ProxyProfile:
    return ProfileStore(workspace).get_proxy(proxy_id)


def update_proxy(proxy_id: str, workspace: str | Path | None = None, **fields: Any) -> ProxyProfile:
    return ProfileStore(workspace).update_proxy(proxy_id, **fields)


def delete_proxy(proxy_id: str, workspace: str | Path | None = None) -> ProxyProfile:
    return ProfileStore(workspace).delete_proxy(proxy_id)


def assign_proxy(profile_id_or_name: str, proxy_id: str | None, workspace: str | Path | None = None) -> Profile:
    return ProfileStore(workspace).assign_proxy(profile_id_or_name, proxy_id)


def check_proxy(proxy_id: str, workspace: str | Path | None = None, save: bool = True) -> ProxyProfile:
    return ProfileStore(workspace).check_proxy(proxy_id, save=save)


def sync_profile_geo(profile_id_or_name: str, workspace: str | Path | None = None) -> Profile:
    return ProfileStore(workspace).sync_profile_geo(profile_id_or_name)


def export_profiles_csv(path: str | Path, workspace: str | Path | None = None) -> None:
    ProfileStore(workspace).export_profiles_csv(path)


def import_profiles_csv(path: str | Path, workspace: str | Path | None = None, update_existing: bool = False) -> list[Profile]:
    return ProfileStore(workspace).import_profiles_csv(path, update_existing=update_existing)


def export_proxies_csv(path: str | Path, workspace: str | Path | None = None, include_passwords: bool = False) -> None:
    ProfileStore(workspace).export_proxies_csv(path, include_passwords=include_passwords)


def import_proxies_csv(path: str | Path, workspace: str | Path | None = None, update_existing: bool = False) -> list[ProxyProfile]:
    return ProfileStore(workspace).import_proxies_csv(path, update_existing=update_existing)


def build_profile_launch_kwargs(profile: Profile, **overrides: Any) -> dict[str, Any]:
    preset = None
    if profile.fingerprint_profile:
        from .fingerprints import get_fingerprint_preset

        preset = get_fingerprint_preset(profile.fingerprint_profile)

    platform = overrides.pop("platform", profile.platform)
    if preset and not platform:
        platform = preset.platform
    if platform is not None:
        platform = _validate_platform(platform)

    from .user_agent import build_platform_init_script, build_sec_ch_ua_headers, build_user_agent, build_user_agent_arg

    args = list(preset.launch_args if preset else [])
    args.extend(overrides.pop("args", []) or [])
    version_override = None
    for arg in args:
        if arg.startswith("--fingerprint-brand-version="):
            version_override = arg.split("=", 1)[1]
            if version_override.isdigit():
                version_override = f"{version_override}.0.0.0"
            break
    user_agent = overrides.pop("user_agent", None) or build_user_agent(platform or profile.platform, version=version_override)
    extra_http_headers = overrides.pop("extra_http_headers", None) or {}
    extra_http_headers = {**build_sec_ch_ua_headers(platform or profile.platform, version=version_override), **extra_http_headers}
    platform_init_script = overrides.pop("platform_init_script", None) or build_platform_init_script(platform or profile.platform, version=version_override, seed=profile.fingerprint_seed)
    if not any(a.startswith("--fingerprint=") for a in args):
        args.append(f"--fingerprint={profile.fingerprint_seed}")
    if platform and not any(a.startswith("--fingerprint-platform=") for a in args):
        args.append(f"--fingerprint-platform={platform}")
    if not any(a.startswith("--user-agent=") for a in args):
        args.append(build_user_agent_arg(platform or profile.platform, version=version_override))

    viewport_override = overrides.pop("viewport", None)
    viewport: dict[str, int] | None
    if viewport_override is not None:
        viewport = viewport_override
    elif profile.viewport_width and profile.viewport_height:
        viewport = {"width": profile.viewport_width, "height": profile.viewport_height}
    elif preset and preset.viewport_width and preset.viewport_height:
        viewport = {"width": preset.viewport_width, "height": preset.viewport_height}
    else:
        viewport = None

    kwargs: dict[str, Any] = {
        "headless": overrides.pop("headless", profile.headless),
        "proxy": overrides.pop("proxy", profile.proxy),
        "timezone": overrides.pop("timezone", profile.timezone),
        "locale": overrides.pop("locale", profile.locale),
        "humanize": overrides.pop("humanize", profile.humanize),
        "viewport": viewport,
        "user_agent": user_agent,
        "extra_http_headers": extra_http_headers,
        "platform_init_script": platform_init_script,
        "args": _dedupe_args(args),
    }
    geoip = overrides.pop("geoip", None)
    if geoip is not None:
        kwargs["geoip"] = geoip
    kwargs.update(overrides)
    return kwargs


def launch_profile(profile_id_or_name: str, workspace: str | Path | None = None, **overrides: Any) -> Any:
    from .browser import launch_persistent_context

    store = ProfileStore(workspace)
    profile = store.get_profile(profile_id_or_name)
    kwargs = store.build_profile_launch_kwargs(profile, **overrides)
    return launch_persistent_context(profile.user_data_dir, **kwargs)


def _require_name(name: str) -> str:
    clean = name.strip()
    if not clean:
        raise ValueError("Profile name is required")
    return clean


def _validate_platform(platform: str) -> ProfilePlatform:
    if platform not in _VALID_PLATFORMS:
        raise ValueError(f"Invalid platform: {platform}. Expected one of: {', '.join(sorted(_VALID_PLATFORMS))}")
    return platform  # type: ignore[return-value]


def _validate_choice(name: str, value: str, valid: set[str]) -> str:
    if value not in valid:
        raise ValueError(f"Invalid {name}: {value}. Expected one of: {', '.join(sorted(valid))}")
    return value


def _dedupe_args(args: list[str]) -> list[str]:
    seen: dict[str, str] = {}
    for arg in args:
        seen[arg.split("=", 1)[0]] = arg
    return list(seen.values())


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
