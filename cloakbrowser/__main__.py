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
        fingerprint_profile=args.fingerprint_profile,
        proxy_id=args.proxy_id,
        tags=args.tags,
        geoip_mode=args.geoip_mode,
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
        fingerprint_profile=args.fingerprint_profile,
        proxy_id=args.proxy_id,
        tags=args.tags,
        geoip_mode=args.geoip_mode,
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
        fingerprint_profile=args.fingerprint_profile,
        proxy_id=args.proxy_id,
        tags=args.tags,
        geoip_mode=args.geoip_mode,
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
    print(f"Fingerprint profile: {profile.fingerprint_profile or '-'}")
    print(f"Proxy ID:    {profile.proxy_id or '-'}")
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
        "fingerprint_profile": args.fingerprint_profile,
        "proxy_id": args.proxy_id,
        "tags": args.tags,
        "geoip_mode": args.geoip_mode,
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

    overrides = {}
    if args.geoip:
        overrides["geoip"] = True
    if args.headless is not None:
        overrides["headless"] = args.headless
    if args.proxy:
        overrides["proxy"] = args.proxy

    context = launch_profile(args.profile, workspace=args.workspace, **overrides)
    try:
        page = context.new_page()
        if args.url:
            page.goto(args.url)
        input("Profile launched. Press Enter to close...")
    finally:
        context.close()


def cmd_profile_gui(args: argparse.Namespace) -> None:
    from .profile_gui import run_profile_gui

    run_profile_gui(args.workspace)


def cmd_profile_fingerprints(args: argparse.Namespace) -> None:
    from .fingerprints import list_fingerprint_presets

    for preset in list_fingerprint_presets():
        print(f"{preset.id}\t{preset.name}\tplatform={preset.platform}\twindow={preset.window_mode}")


def cmd_profile_diagnose(args: argparse.Namespace) -> None:
    from .profiles import ProfileStore
    from .user_agent import get_chromium_version_for_user_agent

    store = ProfileStore(args.workspace)
    profile = store.get_profile(args.profile)
    kwargs = store.build_profile_launch_kwargs(profile)
    print(f"ID:          {profile.id}")
    print(f"Name:        {profile.name}")
    print(f"Fingerprint: {profile.fingerprint_seed}")
    print(f"Preset:      {profile.fingerprint_profile or '-'}")
    print(f"Platform:    {profile.platform}")
    print(f"Proxy ID:    {profile.proxy_id or '-'}")
    print(f"Proxy:       {kwargs.get('proxy') or '-'}")
    print(f"Timezone:    {kwargs.get('timezone') or '-'}")
    print(f"Locale:      {kwargs.get('locale') or '-'}")
    print(f"Viewport:    {kwargs.get('viewport')}")
    print(f"Chromium:    {get_chromium_version_for_user_agent()}")
    print(f"User-Agent:  {kwargs.get('user_agent') or '-'}")
    print(f"Runtime JS:  {'enabled' if kwargs.get('platform_init_script') else 'disabled'}")
    print("CH Headers:")
    for key, value in (kwargs.get("extra_http_headers") or {}).items():
        print(f"  {key}: {value}")
    print("Args:")
    for arg in kwargs["args"]:
        print(f"  {arg}")


def cmd_profile_audio_diagnose(args: argparse.Namespace) -> None:
    from .browser import launch_persistent_context
    from .profiles import ProfileStore

    store = ProfileStore(args.workspace)
    profile = store.get_profile(args.profile)
    kwargs = store.build_profile_launch_kwargs(profile, viewport=None)
    context = launch_persistent_context(profile.user_data_dir, **kwargs)
    try:
        page = context.new_page()
        page.goto("about:blank")
        result = page.evaluate(
            """async () => {
              const ctx = new OfflineAudioContext(1, 5000, 44100);
              const osc = ctx.createOscillator();
              const compressor = ctx.createDynamicsCompressor();
              osc.type = 'triangle';
              osc.frequency.value = 10000;
              osc.connect(compressor);
              compressor.connect(ctx.destination);
              osc.start(0);
              const buffer = await ctx.startRendering();
              const data = buffer.getChannelData(0);
              let denseSum = 0;
              let nonZeroSamples = 0;
              let minSample = Infinity;
              let maxSample = -Infinity;
              for (let i = 0; i < data.length; i++) {
                const value = data[i];
                denseSum += Math.abs(value);
                if (value !== 0) nonZeroSamples += 1;
                if (value < minSample) minSample = value;
                if (value > maxSample) maxSample = value;
              }
              return {
                sampleRate: ctx.sampleRate,
                length: data.length,
                denseSum,
                nonZeroSamples,
                minSample,
                maxSample,
                status: denseSum > 0 && nonZeroSamples > 0 ? 'ok' : 'zero-output',
                hasUAData: !!navigator.userAgentData,
                hasRuntime: !!(window.chrome && window.chrome.runtime),
              };
            }"""
        )
    finally:
        context.close()
    for key, value in result.items():
        print(f"{key}: {value}")


def cmd_profile_sync_geo(args: argparse.Namespace) -> None:
    from .profiles import sync_profile_geo

    profile = sync_profile_geo(args.profile, workspace=args.workspace)
    print(f"Synced {profile.id}: timezone={profile.timezone or '-'} locale={profile.locale or '-'}")


def cmd_profile_import_csv(args: argparse.Namespace) -> None:
    from .profiles import import_profiles_csv

    profiles = import_profiles_csv(args.path, workspace=args.workspace, update_existing=args.update_existing)
    print(f"Imported {len(profiles)} profiles")


def cmd_profile_export_csv(args: argparse.Namespace) -> None:
    from .profiles import export_profiles_csv

    export_profiles_csv(args.path, workspace=args.workspace)
    print(f"Exported profiles to {args.path}")


def cmd_proxy_add(args: argparse.Namespace) -> None:
    from .profiles import create_proxy

    proxy = create_proxy(
        name=args.name,
        server=args.server,
        proxy_id=args.id,
        username=args.username,
        password=args.password,
        country=args.country,
        timezone=args.timezone,
        locale=args.locale,
        notes=args.notes,
        workspace=args.workspace,
    )
    print(f"Created proxy {proxy.id}: {proxy.name}")


def cmd_proxy_list(args: argparse.Namespace) -> None:
    from .profiles import list_proxies

    proxies = list_proxies(workspace=args.workspace)
    if not proxies:
        print("No proxies found.")
        return
    for proxy in proxies:
        print(f"{proxy.id}\t{proxy.name}\t{proxy.server}\tstatus={proxy.status or '-'}\texit_ip={proxy.exit_ip or '-'}")


def cmd_proxy_check(args: argparse.Namespace) -> None:
    from .profiles import check_proxy

    proxy = check_proxy(args.proxy, workspace=args.workspace, save=args.save)
    print(f"Proxy {proxy.id}: status={proxy.status or '-'} exit_ip={proxy.exit_ip or '-'} timezone={proxy.timezone or '-'} locale={proxy.locale or '-'}")


def cmd_proxy_delete(args: argparse.Namespace) -> None:
    from .profiles import delete_proxy

    proxy = delete_proxy(args.proxy, workspace=args.workspace)
    print(f"Deleted proxy {proxy.id}: {proxy.name}")


def cmd_proxy_import_csv(args: argparse.Namespace) -> None:
    from .profiles import import_proxies_csv

    proxies = import_proxies_csv(args.path, workspace=args.workspace, update_existing=args.update_existing)
    print(f"Imported {len(proxies)} proxies")


def cmd_proxy_export_csv(args: argparse.Namespace) -> None:
    from .profiles import export_proxies_csv

    export_proxies_csv(args.path, workspace=args.workspace, include_passwords=args.include_passwords)
    print(f"Exported proxies to {args.path}")


def cmd_profile_assign_proxy(args: argparse.Namespace) -> None:
    from .profiles import assign_proxy

    profile = assign_proxy(args.profile, args.proxy, workspace=args.workspace)
    print(f"Assigned proxy {args.proxy} to profile {profile.id}")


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
        parser.add_argument("--fingerprint-profile")
        parser.add_argument("--proxy-id")
        parser.add_argument("--tags")
        parser.add_argument("--geoip-mode", choices=["manual", "proxy", "proxy-save", "public", "public-save"])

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
    update.add_argument("--fingerprint-profile")
    update.add_argument("--proxy-id")
    update.add_argument("--tags")
    update.add_argument("--geoip-mode", choices=["manual", "proxy", "proxy-save", "public", "public-save"])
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

    fingerprints = profile_sub.add_parser("fingerprints", help="List built-in fingerprint presets")
    fingerprints.set_defaults(func=cmd_profile_fingerprints)

    diagnose = profile_sub.add_parser("diagnose", help="Show resolved launch configuration for a profile")
    add_workspace_arg(diagnose)
    diagnose.add_argument("profile")
    diagnose.set_defaults(func=cmd_profile_diagnose)

    audio_diagnose = profile_sub.add_parser("audio-diagnose", help="Measure runtime audio fingerprint sums for a profile")
    add_workspace_arg(audio_diagnose)
    audio_diagnose.add_argument("profile")
    audio_diagnose.set_defaults(func=cmd_profile_audio_diagnose)

    sync_geo = profile_sub.add_parser("sync-geo", help="Sync profile timezone and locale from its proxy")
    add_workspace_arg(sync_geo)
    sync_geo.add_argument("profile")
    sync_geo.set_defaults(func=cmd_profile_sync_geo)

    assign_proxy_cmd = profile_sub.add_parser("assign-proxy", help="Assign a saved proxy to a profile")
    add_workspace_arg(assign_proxy_cmd)
    assign_proxy_cmd.add_argument("profile")
    assign_proxy_cmd.add_argument("proxy")
    assign_proxy_cmd.set_defaults(func=cmd_profile_assign_proxy)

    import_csv = profile_sub.add_parser("import-csv", help="Import profiles from CSV")
    add_workspace_arg(import_csv)
    import_csv.add_argument("path")
    import_csv.add_argument("--update-existing", action="store_true")
    import_csv.set_defaults(func=cmd_profile_import_csv)

    export_csv = profile_sub.add_parser("export-csv", help="Export profiles to CSV")
    add_workspace_arg(export_csv)
    export_csv.add_argument("path")
    export_csv.set_defaults(func=cmd_profile_export_csv)

    proxy = profile_sub.add_parser("proxy", help="Manage saved proxies")
    proxy_sub = proxy.add_subparsers(dest="proxy_command")

    proxy_add = proxy_sub.add_parser("add", help="Add a proxy")
    add_workspace_arg(proxy_add)
    proxy_add.add_argument("--id")
    proxy_add.add_argument("--name", required=True)
    proxy_add.add_argument("--server", required=True)
    proxy_add.add_argument("--username")
    proxy_add.add_argument("--password")
    proxy_add.add_argument("--country")
    proxy_add.add_argument("--timezone")
    proxy_add.add_argument("--locale")
    proxy_add.add_argument("--notes")
    proxy_add.set_defaults(func=cmd_proxy_add)

    proxy_list = proxy_sub.add_parser("list", help="List proxies")
    add_workspace_arg(proxy_list)
    proxy_list.set_defaults(func=cmd_proxy_list)

    proxy_check = proxy_sub.add_parser("check", help="Check proxy exit IP and GeoIP")
    add_workspace_arg(proxy_check)
    proxy_check.add_argument("proxy")
    proxy_check.add_argument("--save", action="store_true")
    proxy_check.set_defaults(func=cmd_proxy_check)

    proxy_delete = proxy_sub.add_parser("delete", help="Delete proxy")
    add_workspace_arg(proxy_delete)
    proxy_delete.add_argument("proxy")
    proxy_delete.set_defaults(func=cmd_proxy_delete)

    proxy_import = proxy_sub.add_parser("import-csv", help="Import proxies from CSV")
    add_workspace_arg(proxy_import)
    proxy_import.add_argument("path")
    proxy_import.add_argument("--update-existing", action="store_true")
    proxy_import.set_defaults(func=cmd_proxy_import_csv)

    proxy_export = proxy_sub.add_parser("export-csv", help="Export proxies to CSV")
    add_workspace_arg(proxy_export)
    proxy_export.add_argument("path")
    proxy_export.add_argument("--include-passwords", action="store_true")
    proxy_export.set_defaults(func=cmd_proxy_export_csv)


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
