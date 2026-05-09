"""CLI for cloakbrowser — download, manage binaries, and manage profiles.

Usage:
    python -m cloakbrowser install      # Download binary (with progress)
    python -m cloakbrowser info         # Show binary version, path, platform
    python -m cloakbrowser update       # Check for and download newer binary
    python -m cloakbrowser clear-cache  # Remove cached binaries
"""

from __future__ import annotations

import argparse
import logging
import sys


def _setup_logging() -> None:
    """Route cloakbrowser logger to stderr with clean output."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        stream=sys.stderr,
        force=True,
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)


def cmd_install(args: argparse.Namespace) -> None:
    from .download import ensure_binary

    path = ensure_binary()
    print(path)


def cmd_info(args: argparse.Namespace) -> None:
    from .config import get_local_binary_override
    from .download import binary_info

    info = binary_info()
    override = get_local_binary_override()

    print(f"Version:   {info['version']}")
    print(f"Platform:  {info['platform']}")
    print(f"Binary:    {info['binary_path']}")
    print(f"Installed: {info['installed']}")
    print(f"Cache:     {info['cache_dir']}")
    if override:
        print(f"Override:  {override} (CLOAKBROWSER_BINARY_PATH)")


def cmd_update(args: argparse.Namespace) -> None:
    from .download import check_for_update

    logger = logging.getLogger("cloakbrowser")
    logger.info("Checking for updates...")
    new_version = check_for_update()
    if new_version:
        print(f"Updated to Chromium {new_version}")
    else:
        print("Already up to date.")


def cmd_clear_cache(args: argparse.Namespace) -> None:
    from .config import get_cache_dir
    from .download import clear_cache

    if not get_cache_dir().exists():
        print("No cache to clear.")
        return
    clear_cache()
    print("Cache cleared.")


def cmd_profile_create(args: argparse.Namespace) -> None:
    from .profiles import create_profile

    profile = create_profile(
        name=args.name,
        proxy=args.proxy,
        timezone=args.timezone,
        locale=args.locale,
        platform=args.platform,
        headless=args.headless,
        humanize=not args.no_humanize,
        notes=args.notes,
        profile_id=args.id,
        workspace=args.workspace,
    )
    print(f"Created profile {profile.id}: {profile.name}")
    print(f"Data: {profile.user_data_dir}")


def cmd_profile_bulk_create(args: argparse.Namespace) -> None:
    from .profiles import bulk_create_profiles

    profiles = bulk_create_profiles(
        count=args.count,
        name_prefix=args.name_prefix,
        id_prefix=args.id_prefix,
        proxy=args.proxy,
        timezone=args.timezone,
        locale=args.locale,
        platform=args.platform,
        headless=args.headless,
        humanize=not args.no_humanize,
        notes=args.notes,
        workspace=args.workspace,
    )
    print(f"Created {len(profiles)} profiles")
    for profile in profiles:
        print(f"{profile.id}\t{profile.name}\t{profile.user_data_dir}")


def cmd_profile_load_dir(args: argparse.Namespace) -> None:
    from .profiles import load_profile_dir

    profile = load_profile_dir(
        args.path,
        workspace=args.workspace,
        profile_id=args.id,
        name=args.name,
        proxy=args.proxy,
        timezone=args.timezone,
        locale=args.locale,
        platform=args.platform,
        headless=args.headless,
        humanize=not args.no_humanize,
        notes=args.notes,
    )
    print(f"Loaded profile {profile.id}: {profile.name}")
    print(f"Data: {profile.user_data_dir}")


def cmd_profile_list(args: argparse.Namespace) -> None:
    from .profiles import list_profiles

    profiles = list_profiles(workspace=args.workspace)
    if not profiles:
        print("No profiles found.")
        return
    for profile in profiles:
        proxy = profile.proxy or "-"
        print(f"{profile.id}\t{profile.name}\tdata={profile.user_data_dir}\tproxy={proxy}\theadless={profile.headless}\thumanize={profile.humanize}")


def cmd_profile_info(args: argparse.Namespace) -> None:
    from .profiles import get_profile

    profile = get_profile(args.profile, workspace=args.workspace)
    print(f"ID:          {profile.id}")
    print(f"Name:        {profile.name}")
    print(f"Data:        {profile.user_data_dir}")
    print(f"Fingerprint: {profile.fingerprint_seed}")
    print(f"Platform:    {profile.platform}")
    print(f"Proxy:       {profile.proxy or '-'}")
    print(f"Timezone:    {profile.timezone or '-'}")
    print(f"Locale:      {profile.locale or '-'}")
    print(f"Headless:    {profile.headless}")
    print(f"Humanize:    {profile.humanize}")
    print(f"Notes:       {profile.notes or '-'}")


def cmd_profile_update(args: argparse.Namespace) -> None:
    from .profiles import update_profile

    fields = {
        "name": args.name,
        "proxy": args.proxy,
        "timezone": args.timezone,
        "locale": args.locale,
        "platform": args.platform,
        "notes": args.notes,
    }
    if args.headless is not None:
        fields["headless"] = args.headless
    if args.humanize is not None:
        fields["humanize"] = args.humanize

    fields = {key: value for key, value in fields.items() if value is not None}
    profile = update_profile(args.profile, workspace=args.workspace, **fields)
    print(f"Updated profile {profile.id}: {profile.name}")


def cmd_profile_delete(args: argparse.Namespace) -> None:
    from .profiles import delete_profile

    profile = delete_profile(args.profile, delete_data=args.delete_data, workspace=args.workspace)
    print(f"Deleted profile {profile.id}: {profile.name}")
    if args.delete_data:
        print("Profile data deleted.")
    else:
        print("Profile data kept.")


def cmd_profile_launch(args: argparse.Namespace) -> None:
    from .profiles import launch_profile

    overrides = {"geoip": args.geoip}
    if args.headless is not None:
        overrides["headless"] = args.headless
    if args.proxy:
        overrides["proxy"] = args.proxy

    context = launch_profile(args.profile, workspace=args.workspace, **overrides)
    try:
        pages = context.pages
        page = pages[0] if pages else context.new_page()
        if args.url:
            page.goto(args.url)
        input("Profile launched. Press Enter to close...")
    finally:
        context.close()


def cmd_profile_gui(args: argparse.Namespace) -> None:
    from .profile_gui import run_profile_gui

    run_profile_gui(args.workspace)


def _add_profile_commands(sub: argparse._SubParsersAction) -> None:
    profile = sub.add_parser("profile", help="Create and manage persistent browser profiles")
    profile_sub = profile.add_subparsers(dest="profile_command")

    def add_workspace_arg(parser: argparse.ArgumentParser) -> None:
        parser.add_argument("--workspace", help="Profile workspace directory")

    def add_profile_fields(parser: argparse.ArgumentParser, require_name: bool = False) -> None:
        parser.add_argument("--name", required=require_name)
        parser.add_argument("--proxy")
        parser.add_argument("--timezone")
        parser.add_argument("--locale")
        parser.add_argument("--platform", choices=["windows", "macos", "linux"], default="windows")
        parser.add_argument("--headless", action="store_true")
        parser.add_argument("--no-humanize", action="store_true")
        parser.add_argument("--notes")

    create = profile_sub.add_parser("create", help="Create a profile")
    add_workspace_arg(create)
    add_profile_fields(create, require_name=True)
    create.add_argument("--id")
    create.set_defaults(func=cmd_profile_create)

    bulk = profile_sub.add_parser("bulk-create", help="Create many profiles")
    add_workspace_arg(bulk)
    bulk.add_argument("--count", type=int, required=True)
    bulk.add_argument("--name-prefix", required=True)
    bulk.add_argument("--id-prefix")
    add_profile_fields(bulk)
    bulk.set_defaults(func=cmd_profile_bulk_create)

    load_dir = profile_sub.add_parser("load-dir", help="Register an existing profile data directory")
    add_workspace_arg(load_dir)
    load_dir.add_argument("path")
    load_dir.add_argument("--id", required=True)
    add_profile_fields(load_dir, require_name=True)
    load_dir.set_defaults(func=cmd_profile_load_dir)

    list_cmd = profile_sub.add_parser("list", help="List profiles")
    add_workspace_arg(list_cmd)
    list_cmd.set_defaults(func=cmd_profile_list)

    gui = profile_sub.add_parser("gui", help="Open the PyQt6 profile manager GUI")
    add_workspace_arg(gui)
    gui.set_defaults(func=cmd_profile_gui)

    info = profile_sub.add_parser("info", help="Show profile details")
    add_workspace_arg(info)
    info.add_argument("profile")
    info.set_defaults(func=cmd_profile_info)

    update = profile_sub.add_parser("update", help="Update a profile")
    add_workspace_arg(update)
    update.add_argument("profile")
    update.add_argument("--name")
    update.add_argument("--proxy")
    update.add_argument("--timezone")
    update.add_argument("--locale")
    update.add_argument("--platform", choices=["windows", "macos", "linux"])
    headless_group = update.add_mutually_exclusive_group()
    headless_group.add_argument("--headless", dest="headless", action="store_true")
    headless_group.add_argument("--headed", dest="headless", action="store_false")
    update.set_defaults(headless=None)
    humanize_group = update.add_mutually_exclusive_group()
    humanize_group.add_argument("--humanize", dest="humanize", action="store_true")
    humanize_group.add_argument("--no-humanize", dest="humanize", action="store_false")
    update.set_defaults(humanize=None)
    update.add_argument("--notes")
    update.set_defaults(func=cmd_profile_update)

    delete = profile_sub.add_parser("delete", help="Delete a profile")
    add_workspace_arg(delete)
    delete.add_argument("profile")
    delete.add_argument("--delete-data", action="store_true")
    delete.set_defaults(func=cmd_profile_delete)

    launch = profile_sub.add_parser("launch", help="Launch a profile")
    add_workspace_arg(launch)
    launch.add_argument("profile")
    launch.add_argument("--url")
    launch.add_argument("--proxy")
    launch.add_argument("--geoip", action="store_true")
    launch_headless = launch.add_mutually_exclusive_group()
    launch_headless.add_argument("--headless", dest="headless", action="store_true")
    launch_headless.add_argument("--headed", dest="headless", action="store_false")
    launch.set_defaults(headless=None, func=cmd_profile_launch)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="cloakbrowser",
        description="Manage the CloakBrowser stealth Chromium binary.",
    )
    sub = parser.add_subparsers(dest="command")

    install = sub.add_parser("install", help="Download the Chromium binary")
    install.set_defaults(func=cmd_install)
    info = sub.add_parser("info", help="Show binary version, path, and platform")
    info.set_defaults(func=cmd_info)
    update = sub.add_parser("update", help="Check for and download a newer binary")
    update.set_defaults(func=cmd_update)
    clear_cache = sub.add_parser("clear-cache", help="Remove all cached binaries")
    clear_cache.set_defaults(func=cmd_clear_cache)
    _add_profile_commands(sub)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(2)
    if args.command == "profile" and not args.profile_command:
        parser.parse_args(["profile", "--help"])

    _setup_logging()

    try:
        args.func(args)
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
