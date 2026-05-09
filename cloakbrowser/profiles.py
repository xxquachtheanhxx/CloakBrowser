"""Profile management for CloakBrowser persistent browser identities."""

from __future__ import annotations

import json
import re
import secrets
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from .config import get_cache_dir

ProfilePlatform = Literal["windows", "macos", "linux"]
_VALID_PLATFORMS = {"windows", "macos", "linux"}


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
        }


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
    ) -> Profile:
        name = _require_name(name)
        platform = _validate_platform(platform)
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
                        headless, humanize, notes, data_path, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
        allowed = {"name", "proxy", "timezone", "locale", "platform", "headless", "humanize", "notes", "data_path"}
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
) -> Profile:
    return ProfileStore(workspace).create_profile(name, proxy, timezone, locale, platform, headless, humanize, notes, profile_id)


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


def build_profile_launch_kwargs(profile: Profile, **overrides: Any) -> dict[str, Any]:
    platform = overrides.pop("platform", profile.platform)
    if platform is not None:
        platform = _validate_platform(platform)

    args = list(overrides.pop("args", []) or [])
    if not any(a.startswith("--fingerprint=") for a in args):
        args.append(f"--fingerprint={profile.fingerprint_seed}")
    if platform and not any(a.startswith("--fingerprint-platform=") for a in args):
        args.append(f"--fingerprint-platform={platform}")

    kwargs: dict[str, Any] = {
        "headless": overrides.pop("headless", profile.headless),
        "proxy": overrides.pop("proxy", profile.proxy),
        "timezone": overrides.pop("timezone", profile.timezone),
        "locale": overrides.pop("locale", profile.locale),
        "humanize": overrides.pop("humanize", profile.humanize),
        "args": args,
    }
    geoip = overrides.pop("geoip", None)
    if geoip is not None:
        kwargs["geoip"] = geoip
    kwargs.update(overrides)
    return kwargs


def launch_profile(profile_id_or_name: str, workspace: str | Path | None = None, **overrides: Any) -> Any:
    from .browser import launch_persistent_context

    profile = get_profile(profile_id_or_name, workspace=workspace)
    kwargs = build_profile_launch_kwargs(profile, **overrides)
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


def _slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
