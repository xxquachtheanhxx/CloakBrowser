# CloakBrowser local customization notes

This checkout contains local custom work on a dedicated Git branch. Read this file first when opening Claude Code in this repo.

## Project overview

CloakBrowser is a Python + JavaScript/TypeScript wrapper around a patched stealth Chromium binary. The upstream project provides Playwright/Puppeteer-compatible launch APIs, binary download/cache management, proxy/geoip/fingerprint flags, persistent contexts, and humanized mouse/keyboard/scroll behavior.

The local goal of this checkout is to turn CloakBrowser into a desktop antidetect-style profile manager while preserving compatibility with upstream updates.

## Implemented local features

- Python profile storage layer using SQLite workspaces instead of JSON.
- Workspace layout: `<workspace>/profiles.db` plus `<workspace>/data/<profile-id>/`.
- Profile management by stable ID.
- Bulk profile creation with ID/name prefixes.
- Loading/registering existing profile folders without copying them.
- Launching profiles through CloakBrowser persistent contexts.
- PyQt6 desktop GUI for create/edit/delete/launch/stop/bulk-create/load-folder/open-workspace.
- CLI commands under `python -m cloakbrowser profile ...`.
- Local Windows launcher script: `run_profile_manager.bat`.
- Local venv at `.venv` with PyQt6/playwright installed.

## Upgrade note rule

Whenever the user confirms that an upgrade or feature is complete, update this file with a short note under "Completed local upgrades" before committing. Include what changed, important files, and how to verify it. Keep notes concise and chronological.

## Completed local upgrades

- 2026-05-09: Added local profile manager branch with SQLite workspace storage, PyQt6 GUI, bulk create, load existing profile folder, profile CLI commands, and Windows launcher. Key files: `cloakbrowser/profiles.py`, `cloakbrowser/profile_gui.py`, `cloakbrowser/__main__.py`, `run_profile_manager.bat`.


## Current custom branch

Use this branch for all local profile-manager/GUI work:

```powershell
git checkout feature/profile-manager-gui
```

The custom branch currently contains commit:

```text
09fbbf6 feat: add local profile manager gui
```

Do not make local customization work directly on `main`. Keep `main` reserved for tracking the upstream author repository.

## What was customized

Local customizations include:

- SQLite-backed profile workspace manager.
- PyQt6 desktop profile manager GUI.
- Bulk profile creation.
- Loading/registering existing profile folders.
- CLI commands under `python -m cloakbrowser profile ...`.
- Windows launcher: `run_profile_manager.bat`.

Key files:

```text
cloakbrowser/profiles.py
cloakbrowser/profile_gui.py
cloakbrowser/__main__.py
cloakbrowser/__init__.py
pyproject.toml
tests/test_profiles.py
tests/test_profile_gui.py
run_profile_manager.bat
```

## Safe upstream update workflow

When asked to update from the original author/upstream, do not reclone over this folder and do not discard local changes.

Use this workflow:

```powershell
git status
```

If there are uncommitted changes, commit them first on `feature/profile-manager-gui`.

Then update upstream `main`:

```powershell
git checkout main
git pull origin main
```

Then re-apply local custom work on top of the updated upstream code:

```powershell
git checkout feature/profile-manager-gui
git rebase main
```

If conflicts occur, resolve them carefully and continue:

```powershell
git add <resolved-files>
git rebase --continue
```

After the rebase, run verification:

```powershell
.\.venv\Scripts\python.exe -m compileall cloakbrowser tests/test_profiles.py tests/test_profile_gui.py
.\.venv\Scripts\python.exe -m cloakbrowser profile gui --help
```

If pytest is installed:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_profiles.py tests/test_profile_gui.py
```

## Running the local tool

Preferred launcher:

```powershell
.\run_profile_manager.bat
```

Direct command:

```powershell
.\.venv\Scripts\python.exe -m cloakbrowser profile gui
```

With explicit workspace:

```powershell
.\.venv\Scripts\python.exe -m cloakbrowser profile gui --workspace D:\Profiles
```

## Profile data safety

Profile runtime data is not stored in Git. Back up the selected workspace folder separately.

A workspace has this structure:

```text
<workspace>\
  profiles.db
  data\
    <profile-id>\
```

Copy the whole workspace folder to preserve profile metadata and browser data.
