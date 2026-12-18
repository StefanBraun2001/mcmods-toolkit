# Written by Claude Sonnet 4.6 / Claude Sonnet 5
#!/usr/bin/env python3
"""
Mcmods_server.py - Minecraft server mod/datapack manager (Modrinth)

Version: 1.13.1 (2026-12-18)

Multi-profile server variant of Mcmods_templatev2.py (each profile is one
server's mod/datapack set). The profile is the first CLI argument, e.g.
'python Mcmods_server.py survival upgrade'. Each profile gets its own config
(Mcmods_server_<profile>.json) and, same as Mcmods.py, its download directory
is a full path typed in at 'init' rather than auto-derived from where this
script lives — so the script's own location never needs to match where mods
are actually stored, and moving the script elsewhere is safe.
Resource packs and shader packs are not supported.

legacy_on and friends now take one or more MC versions (space-separated),
tried in order until one has a release — first entry = highest priority.
There's also a profile-wide legacy_on_global/legacy_off_global list that
applies to every mod/datapack and takes priority over any per-entry list —
handy for e.g. probing known release-candidate tags right when a new MC
version drops, before the "real" tagged release shows up on Modrinth,
without configuring every entry by hand. Older single-version configs are
migrated automatically. Modrinth API calls are now throttled (a flat
minimum delay plus a rolling per-minute cap) since legacy fallback can mean
several extra lookups per entry.

add_own / remove_own: mods you build yourself. Register a name plus the
project's build folder (e.g. build/libs); every 'upgrade' copies the most
recently built matching JAR from there into the download folder if it's new.

condemn / uncondemn: your own fix for a version with a bug. The file is used
instead of that version; upgrade asks before installing anything newer
(install / condemn too / skip), quarantines your file on install and asks the
next time whether to delete it.

Usage:
  python Mcmods_server.py <profile> init
  python Mcmods_server.py <profile> scan            # adopt files already in the folder
  python Mcmods_server.py <profile> upgrade [slug ...] # omit slugs to upgrade everything
  python Mcmods_server.py -p survival,creative upgrade -wait   # several profiles; preview, then ask
  python Mcmods_server.py <profile> set-version <version>
  python Mcmods_server.py <profile> config <preset>  # batch-add every slug from a preset file

  python Mcmods_server.py <profile> add <slug> [slug2 ...]  # mods
  python Mcmods_server.py <profile> remove <slug>
  python Mcmods_server.py <profile> add-manual <filename> [name]
  python Mcmods_server.py <profile> remove-manual <name|filename>
  python Mcmods_server.py <profile> update-manual <name|filename> <new_filename>
  python Mcmods_server.py <profile> legacy_on <slug> <version1> [version2 ...]
  python Mcmods_server.py <profile> legacy_off <slug>
  python Mcmods_server.py <profile> link <slug> <filename>

  python Mcmods_server.py <profile> condemn <slug> <filename>  # your fixed file instead of a buggy version
  python Mcmods_server.py <profile> condemn <slug>             # the version on trial is bad too: back to your file
  python Mcmods_server.py <profile> uncondemn <slug>

  python Mcmods_server.py <profile> add_own <name> <build-folder> [pattern ...]  # your own builds
  python Mcmods_server.py <profile> remove_own <name>

  python Mcmods_server.py <profile> add_dp <slug> [slug2 ...]  # datapacks
  python Mcmods_server.py <profile> remove_dp <slug>
  python Mcmods_server.py <profile> add_manual_dp <filename> [name]
  python Mcmods_server.py <profile> remove_manual_dp <name|filename>
  python Mcmods_server.py <profile> update_manual_dp <name|filename> <new_filename>
  python Mcmods_server.py <profile> legacy_on_dp <slug> <version1> [version2 ...]
  python Mcmods_server.py <profile> legacy_off_dp <slug>
  python Mcmods_server.py <profile> link_dp <slug> <filename>

  python Mcmods_server.py <profile> legacy_on_global <version1> [version2 ...]  # applies to everything, priority over per-entry lists
  python Mcmods_server.py <profile> legacy_off_global
  python Mcmods_server.py <profile> legacy_on_global_rc [version] [--pre]  # fill the global list with Modrinth's known RCs

  python Mcmods_server.py <profile> freeze <slug|all>
  python Mcmods_server.py <profile> unfreeze <slug|all>
  python Mcmods_server.py <profile> clear <slug|all|mods|dp>

  python Mcmods_server.py <profile> choose <slug>
  python Mcmods_server.py <profile> unchoose <slug>
  python Mcmods_server.py <profile> unchoose_all
  python Mcmods_server.py <profile> choose_dp <slug>
  python Mcmods_server.py <profile> unchoose_dp <slug>
  python Mcmods_server.py <profile> unchoose_all_dp
  python Mcmods_server.py <profile> upgrade_chooseall
  python Mcmods_server.py <profile> upgrade_masterchoose

  python Mcmods_server.py <profile> list

  python Mcmods_server.py help                             # this text (no profile needed)

A profile is deleted simply by deleting its Mcmods_server_<profile>.json file.
"""

import json
import os
import subprocess
import sys
import time
import shutil
import fnmatch
import re
import collections
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path

# Windows consoles often default to a legacy codepage (e.g. cp1252) that can't
# encode the icons used below (❄ ✎ etc.) — reconfigure to UTF-8 so printing
# them degrades gracefully instead of crashing with UnicodeEncodeError.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_VERSION      = "1.13.1"
SCRIPT_VERSION_DATE = "2026-12-18"
SCRIPT_DIR          = Path(__file__).parent

CONFIG_FILE    = None  # set in main() once the profile is known
MODRINTH_API   = "https://api.modrinth.com/v2"
USER_AGENT     = "mcmods-script/2.0-server"
DP_LOADER      = "datapack"

# ANSI color helpers
def _ansi(code): return f"\033[{code}m"
_RESET  = _ansi(0)
_GREEN  = _ansi(32)
_YELLOW = _ansi(33)
_CYAN   = _ansi(36)
_BOLD   = _ansi(1)

def _supports_color():
    if os.environ.get("NO_COLOR"):
        return False
    if sys.platform == "win32":
        try:
            import ctypes
            kernel = ctypes.windll.kernel32
            kernel.SetConsoleMode(kernel.GetStdHandle(-11), 7)
            return True
        except Exception:
            return False
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()

_COLOR = _supports_color()

def green(s):  return f"{_GREEN}{s}{_RESET}"  if _COLOR else s
def yellow(s): return f"{_YELLOW}{s}{_RESET}" if _COLOR else s
def cyan(s):   return f"{_CYAN}{s}{_RESET}"   if _COLOR else s
def bold(s):   return f"{_BOLD}{s}{_RESET}"   if _COLOR else s


# ---------------------------------------------------------------------------
# Transient status line — a "what's happening right now" message (e.g. while
# waiting out the rate limit, or checking a slug against Modrinth) that gets
# overwritten in place instead of permanently cluttering scrollback. No-op
# when stdout isn't a live terminal (piped/redirected/logged), so redirected
# output stays clean plain text with no stray carriage returns.
# ---------------------------------------------------------------------------

_status_len = 0
_status_context = ""   # last non-rate-limit status text, e.g. "Checking X..."


def _status_tty():
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


def _status(msg, is_context=True):
    """is_context=True (the default) remembers `msg` so a rate-limit wait
    that interrupts it can say what it's actually waiting to do, instead of
    replacing it with a bare 'Waiting...' that erases that information."""
    global _status_len, _status_context
    if is_context:
        _status_context = msg
    if not _status_tty():
        return
    pad = max(_status_len - len(msg), 0)
    print(f"\r{msg}{' ' * pad}", end="", flush=True)
    _status_len = len(msg)


def _status_clear():
    global _status_len, _status_context
    if _status_len and _status_tty():
        print(f"\r{' ' * _status_len}\r", end="", flush=True)
    _status_len = 0
    _status_context = ""


def _progress(msg):
    """Start a permanent (non-overwritten) progress line, first wiping out
    any transient status line so the two don't run together on one line."""
    _status_clear()
    print(msg, end="", flush=True)


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------

def load_config():
    if not CONFIG_FILE.exists():
        print("No config file found. Run 'init' first.")
        sys.exit(1)
    with open(CONFIG_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_config(config):
    if DRY_RUN:
        return
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Modrinth API (stdlib only)
# ---------------------------------------------------------------------------

# Client-side throttling for api.modrinth.com metadata calls (not the CDN
# download URLs the API hands back — those go through download_file() and
# hit a different host entirely). Two independent caps: a flat minimum gap
# between any two requests, and a rolling-window cap as a backstop that still
# holds even if the flat delay is ever changed. Whichever demands the longer
# wait wins.
_RATE_LIMIT_MIN_DELAY = 2.0    # seconds between consecutive requests
_RATE_LIMIT_MAX_CALLS = 30     # max requests allowed in the rolling window
_RATE_LIMIT_WINDOW    = 60.0   # seconds

_rate_limit_last_call = None
_rate_limit_call_times = collections.deque()


def _rate_limit_status(reason):
    """Build a rate-limit wait message that keeps whatever context was
    already showing (e.g. 'Checking SomeMod on Modrinth...') instead of
    blanking it out with a bare 'Waiting...' that says nothing useful."""
    context = _status_context.rstrip(".").strip()
    return f"{context} — {reason}" if context else reason.capitalize()


def _rate_limit_wait():
    global _rate_limit_last_call
    now = time.monotonic()

    if _rate_limit_last_call is not None:
        elapsed = now - _rate_limit_last_call
        if elapsed < _RATE_LIMIT_MIN_DELAY:
            wait = _RATE_LIMIT_MIN_DELAY - elapsed
            _status(_rate_limit_status(f"waiting {wait:.1f}s (rate limit)..."), is_context=False)
            time.sleep(wait)
            now = time.monotonic()

    while _rate_limit_call_times and now - _rate_limit_call_times[0] >= _RATE_LIMIT_WINDOW:
        _rate_limit_call_times.popleft()
    if len(_rate_limit_call_times) >= _RATE_LIMIT_MAX_CALLS:
        sleep_for = _RATE_LIMIT_WINDOW - (now - _rate_limit_call_times[0])
        if sleep_for > 0:
            reason = f"waiting {sleep_for:.1f}s ({_RATE_LIMIT_MAX_CALLS} requests/min reached)..."
            _status(_rate_limit_status(reason), is_context=False)
            time.sleep(sleep_for)
            now = time.monotonic()
        while _rate_limit_call_times and now - _rate_limit_call_times[0] >= _RATE_LIMIT_WINDOW:
            _rate_limit_call_times.popleft()

    _rate_limit_call_times.append(now)
    _rate_limit_last_call = now


_api_cache = {}   # url -> answer, so a preview and the real run see the same data


def modrinth_get(path, params=None):
    url = f"{MODRINTH_API}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    if url in _api_cache:
        return _api_cache[url]
    _rate_limit_wait()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
        _api_cache[url] = data
        return data
    finally:
        # Whatever status line was showing (this call's own, or a
        # 'Checking ...' one set by the caller before making it) is stale
        # the moment the request finishes — success or failure alike.
        _status_clear()


def get_all_versions(slug, mc_version, loader):
    try:
        params = {
            "game_versions": json.dumps([mc_version]),
            "loaders":       json.dumps([loader]),
        }
        versions = modrinth_get(f"/project/{slug}/version", params)
        if not versions:
            return None, "not_available"
        return versions, None
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, f"not_available (slug '{slug}' not found on Modrinth)"
        return None, f"HTTP {e.code}: {e.reason}"
    except Exception as e:
        return None, f"error: {e}"


def get_latest_version(slug, mc_version, loader):
    versions, error = get_all_versions(slug, mc_version, loader)
    if error:
        return None, error
    return versions[0], None


def lookup_project(slug):
    """
    Resolve a slug to its Modrinth project title, reporting failure instead of
    hiding it. Returns (title, None) or (None, reason). Used by 'scan', where a
    typo'd slug must be caught at the prompt — get_project_name() falls back to
    the slug itself, which would silently bake the typo into the config.
    """
    try:
        data = modrinth_get(f"/project/{slug}")
        return data.get("title", slug), None
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, f"no project '{slug}' on Modrinth"
        return None, f"HTTP {e.code}: {e.reason}"
    except Exception as e:
        return None, str(e)


def get_project_name(slug):
    try:
        data = modrinth_get(f"/project/{slug}")
        return data.get("title", slug)
    except Exception:
        return slug


# ---------------------------------------------------------------------------
# File helpers
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Preview mode (-wait) and the "is the game running?" check
# ---------------------------------------------------------------------------

WAIT            = False   # -wait: preview an upgrade first, then ask
DRY_RUN         = False   # True while that preview runs: nothing is written
IGNORE_RUNNING  = False   # the user chose [I] for this profile
PLAN            = []      # file changes the preview would make


def _dl_verb():
    return "Would download" if DRY_RUN else "Downloading"


def _dl_ok():
    return "  (preview)" if DRY_RUN else "  OK"

def _is_locked(path):
    """True if another process holds a lock on this existing file."""
    try:
        with open(path, "r+b") as f:
            if sys.platform == "win32":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.lockf(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.lockf(f, fcntl.LOCK_UN)
        return False
    except OSError:
        return True


def _running_reason(config):
    """Why files shouldn't be touched right now (a message), or None.
    A running server holds a lock on <world>/session.lock. Only applies when
    the download folder is inside a server folder (or is one)."""
    if IGNORE_RUNNING or not config.get("mods_dir"):
        return None
    mods = Path(config["mods_dir"]).resolve()
    for root in (mods, mods.parent):
        if not (root / "server.properties").is_file():
            continue
        for lock in root.glob("*/session.lock"):
            if _is_locked(lock):
                return f"A server is running in this folder: {root}"
    return None


def _guard(config):
    """True to go on. While the game is running, asks [R]/[A]/[I]."""
    global IGNORE_RUNNING
    reason = _running_reason(config)
    while reason:
        print(yellow(f"⚠  {reason}"))
        try:
            ans = input("[R] check again   [A] abort   [I] ignore and try anyway: ").strip().lower()
        except EOFError:
            return False
        if ans == "a":
            return False
        if ans == "i":
            IGNORE_RUNNING = True
            return True
        if ans == "r":
            reason = _running_reason(config)
    return True


def cmd_upgrade(config, targets=None, on_apply=None):
    """upgrade - with a preview first for -wait or while the game is running.
    on_apply runs right before anything is really changed."""
    global DRY_RUN
    if isinstance(targets, str):
        targets = [targets]
    reason = _running_reason(config)
    if reason:
        print(yellow(f"⚠  {reason}"))
        print("Switching to -wait mode: preview first, nothing is changed yet.\n")
    if not (WAIT or reason):
        if on_apply:
            on_apply()
        _run_upgrade(config, targets)
        return

    snapshot = json.dumps(config)
    PLAN.clear()
    print(bold("=== PREVIEW - nothing is downloaded or changed yet ===\n"))
    DRY_RUN = True
    try:
        _run_upgrade(config, targets)
    finally:
        DRY_RUN = False
    config.clear()
    config.update(json.loads(snapshot))
    print()
    if not PLAN:
        print("Preview: nothing to download or replace.")
        if on_apply:
            on_apply()
        return
    print(bold("=== End of preview ==="))
    if _running_reason(config):
        go = _guard(config)
    else:
        try:
            go = input("Apply these changes now? [y/N]: ").strip().lower() in ("y", "yes")
        except EOFError:
            go = False
    if not go:
        print("Aborted - nothing was changed.")
        return
    if on_apply:
        on_apply()
    print()
    _run_upgrade(config, targets)


def delete_file(directory, filename):
    if filename:
        p = Path(directory) / filename
        if p.exists():
            if DRY_RUN:
                PLAN.append(("delete", str(p)))
            else:
                p.unlink()
            return True
    return False


def download_file(url, dest_path):
    if DRY_RUN:
        PLAN.append(("download", str(dest_path)))
        return
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp, open(dest_path, "wb") as f:
        while chunk := resp.read(65536):
            f.write(chunk)


# ---------------------------------------------------------------------------
# Manual entries — filenames with no Modrinth project behind them, so there's
# no version to check. Each one has a "name" (a stable label, independent of
# the actual filename) so 'update-manual' can swap in a newer file — which
# usually has a different name (version bump) — without losing track of the
# entry. Older configs stored these as bare filename strings; migrated to
# {"name", "file"} dicts on load (see _migrate_manual_entries). Mods and
# datapacks share one download folder here, so both just use mods_dir.
# ---------------------------------------------------------------------------

def _migrate_manual_entries(config):
    for key in ("manual_mods", "manual_datapacks"):
        lst = config.get(key)
        if not lst:
            continue
        for i, item in enumerate(lst):
            if isinstance(item, str):
                lst[i] = {"name": item, "file": item}


def _manual_find(config, manual_key, identifier):
    """Match a manual entry by name first, falling back to its current filename
    (convenient right after migration, when name == file for everyone)."""
    lst = config.get(manual_key, [])
    return (next((e for e in lst if e["name"] == identifier), None)
            or next((e for e in lst if e["file"] == identifier), None))


def _manual_label(entry):
    return entry["name"] if entry["name"] == entry["file"] else f"{entry['name']} ({entry['file']})"


def _manual_add(config, manual_key, filename, name, label):
    lst = config.setdefault(manual_key, [])
    name = name or filename
    if any(e["name"] == name for e in lst):
        print(f"'{name}' is already used as a manual {label} entry's name — pick a different one.")
        return
    if any(e["file"] == filename for e in lst):
        print(f"'{filename}' is already registered as a manual {label}.")
        return
    directory = config.get("mods_dir", "")
    if directory and not (Path(directory) / filename).exists():
        print(f"Note: '{filename}' not found in the download directory yet.")
    lst.append({"name": name, "file": filename})
    save_config(config)
    print(f"Registered manual {label}: {_manual_label(lst[-1])}")


def _manual_remove(config, manual_key, identifier, label):
    entry = _manual_find(config, manual_key, identifier)
    if not entry:
        print(f"'{identifier}' is not registered as a manual {label}.")
        return
    config[manual_key].remove(entry)
    save_config(config)
    print(f"Unregistered manual {label}: {_manual_label(entry)} (file not deleted)")


def _manual_update(config, manual_key, identifier, new_filename, label):
    """Swap in a newer file you've already downloaded/copied into the download
    directory by hand — keeps the entry's name, replaces the old file."""
    entry = _manual_find(config, manual_key, identifier)
    if not entry:
        print(f"'{identifier}' is not registered as a manual {label}.")
        return
    directory = config.get("mods_dir", "")
    if not (Path(directory) / new_filename).exists():
        print(f"'{new_filename}' was not found in {directory}.")
        print("Copy the new file there first, then run this command again.")
        return
    old_filename = entry.get("file")
    if old_filename and old_filename != new_filename and (Path(directory) / old_filename).exists():
        delete_file(directory, old_filename)
        print(f"Deleted old file: {old_filename}")
    entry["file"] = new_filename
    save_config(config)
    print(f"Updated manual {label} '{entry['name']}': {old_filename}  →  {new_filename}")


# ---------------------------------------------------------------------------
# Legacy fallback — shared by mods and datapacks (both go through
# _upgrade_entries). An entry can list several fallback MC versions (first =
# highest priority); there's also a profile-wide global_legacy_versions list
# that applies to every entry and takes priority over any entry's own list,
# useful for e.g. probing a new MC version's release-candidate tags (some
# mods publish RC-tagged builds on Modrinth that work fine on day one of the
# real release, before the "real" tagged version shows up) without having to
# configure every entry by hand. Older configs stored a single legacy_version
# string per entry; migrated to a legacy_versions list on load (see
# _migrate_legacy_fields).
# ---------------------------------------------------------------------------

def _migrate_legacy_fields(config):
    for key in ("mods", "datapacks"):
        for entry in config.get(key, []):
            old = entry.pop("legacy_version", None)
            if old:
                if "legacy_versions" not in entry:
                    entry["legacy_versions"] = [old]
                if entry.get("legacy_active") and "legacy_active_version" not in entry:
                    entry["legacy_active_version"] = old


def _legacy_candidates(config, entry):
    """Merged, deduped candidate list for one entry: the global list first
    (it takes priority), then the entry's own list, each in its given order."""
    seen = set()
    out = []
    for v in list(config.get("global_legacy_versions", [])) + list(entry.get("legacy_versions", [])):
        if v not in seen:
            seen.add(v)
            out.append(v)
    return out


def _try_legacy_fallback(entry, entry_path_dir, candidates, loader, name, slug):
    """
    Try each candidate MC version in order until one has a downloadable
    release, downloading and flagging the entry legacy_active on success.
    Mutates `entry` in place; caller saves the config. Returns
    (active: bool, chosen_version_or_None, errors: [(name, msg), ...]).
    If nothing works, any existing file is deleted and the entry is marked
    pending — same fail-safe as before, just generalized across candidates.
    """
    errors = []

    for candidate in candidates:
        _status(f"Checking {name} (legacy {candidate}) on Modrinth...")
        info, error = get_latest_version(slug, candidate, loader)
        if error:
            continue  # not available for this candidate — try the next one

        files   = info.get("files", [])
        primary = next((f for f in files if f.get("primary")), files[0] if files else None)
        if not primary:
            errors.append((name, f"no downloadable file in legacy API response ({candidate})"))
            continue

        new_filename = primary["filename"]

        file_present = entry.get("file") and (Path(entry_path_dir) / entry["file"]).exists()
        if (file_present and entry.get("file") == new_filename and entry.get("legacy_active")
                and entry.get("legacy_active_version") == candidate):
            return True, candidate, errors

        old_filename = entry.get("file")
        if old_filename and old_filename != new_filename:
            delete_file(entry_path_dir, old_filename)

        dest = Path(entry_path_dir) / new_filename
        _progress(f"  {_dl_verb()} {name}  ({new_filename}, legacy {candidate}) ...")
        try:
            download_file(primary["url"], dest)
            print(_dl_ok())
            entry["file"]                  = new_filename
            entry["pending"]               = False
            entry["legacy_active"]         = True
            entry["legacy_active_version"] = candidate
            return True, candidate, errors
        except Exception as e:
            print("  FAILED")
            errors.append((name, str(e)))
            continue

    # Nothing worked — same fail-safe mods/datapacks already had for a single
    # legacy version: don't strand a stale file, delete it and mark pending
    # so the next 'upgrade' retries the current version from scratch.
    if entry.get("file"):
        delete_file(entry_path_dir, entry["file"])
        entry["file"] = None
    entry["pending"]       = True
    entry["legacy_active"] = False
    entry.pop("legacy_active_version", None)
    return False, None, errors


# ---------------------------------------------------------------------------
# Shared upgrade logic for a single entry list (mods or datapacks)
# ---------------------------------------------------------------------------

def _upgrade_entries(config, entries_key, dir_key, loader, mc_version, only_slug=None, condemned=None):
    """
    Upgrade one category (mods or datapacks).
    only_slug: if given, only that single entry is processed.
    Returns (updated, ok, pending, legacy, errors, frozen, choose_details,
    redownloaded, patched) lists.
    choose_details: list of (name, detail_string)
    redownloaded: recorded version still current but its file was gone from
    the download folder, so it was re-fetched — not a new release.
    patched: (name, "kept"|"missing"|"replaced", filename), see cmd_patch_on.
    """
    entries_dir = config.get(dir_key, "")
    dirty       = False

    updated        = []
    ok             = []
    pending        = []
    legacy         = []   # (name, chosen_legacy_version)
    errors         = []
    frozen         = []
    choose_details = []
    redownloaded   = []
    patched        = []   # (name, state, filename)

    entries = config.get(entries_key, [])
    if only_slug is not None:
        entries = [e for e in entries if e["slug"] in only_slug]

    for entry in entries:
        slug       = entry["slug"]
        name       = entry.get("name", slug)
        candidates = _legacy_candidates(config, entry)

        if entry.get("frozen"):
            frozen.append(name)
            continue

        _status(f"Checking {name} on Modrinth...")
        versions, error = get_all_versions(slug, mc_version, loader)
        is_not_available = error == "not_available" or (error and "not_available" in error)

        if entry.get("condemned"):
            state, text = _upgrade_condemned(config, entry, entries_key, versions, error)
            if condemned is not None:
                condemned.append((name, state, text))
            dirty = True
            if state != "lifted":
                if state == "updated":
                    updated.append(name)
                elif state == "redownloaded":
                    redownloaded.append(name)
                elif state == "error":
                    errors.append((name, text))
                continue

        if entry.get("choose") and versions and not is_not_available:
            patched_file = entry.get("file") if entry.get("patched") else None
            result = _upgrade_entry_with_choose(entry, versions, entries_dir, force_prompt=False)
            dirty = True
            if patched_file and not entry.get("patched"):
                patched.append((name, "replaced", patched_file))
            if result == "updated":
                updated.append(name)
                vtype = versions[0].get("version_type", "?")
                vnum  = versions[0].get("version_number", "?")
                choose_details.append((name, green(f"manual selection — updated to {vnum} [{vtype}]")))
            elif result == "redownloaded":
                redownloaded.append(name)
                vtype = versions[0].get("version_type", "?")
                vnum  = versions[0].get("version_number", "?")
                choose_details.append((name, cyan(f"manual selection — redownloaded (file was missing, still {vnum} [{vtype}])")))
            elif result == "ok":
                ok.append(name)
                vtype = versions[0].get("version_type", "?")
                vnum  = versions[0].get("version_number", "?")
                choose_details.append((name, green(f"manual selection — up to date ({vnum} [{vtype}])")))
            elif result == "later":
                choose_details.append((name, yellow("new version - you will be asked to pick one when applying")))
            elif result == "skipped":
                choose_details.append((name, yellow(f"manual selection — skipped")))
            else:
                errors.append((name, result[1]))
                choose_details.append((name, "manual selection — error"))
            save_config(config)
            continue

        version_info = versions[0] if versions else None

        if version_info and not is_not_available and not error:
            files   = version_info.get("files", [])
            primary = next((f for f in files if f.get("primary")), files[0] if files else None)

            if not primary:
                errors.append((name, "no downloadable file in API response"))
                continue

            new_filename = primary["filename"]

            file_present = entry.get("file") and (Path(entries_dir) / entry["file"]).exists()
            was_patched  = bool(entry.get("patched"))
            if (file_present and entry.get("file") == new_filename and not entry.get("pending")
                    and not entry.get("legacy_active") and not was_patched):
                ok.append(name)
                continue

            same_version_missing = (
                entry.get("file") == new_filename and not file_present
                and not entry.get("pending") and not entry.get("legacy_active") and not was_patched
            )

            old_filename = entry.get("file")
            if old_filename and old_filename != new_filename:
                delete_file(entries_dir, old_filename)

            dest = Path(entries_dir) / new_filename
            _progress(f"  {_dl_verb()} {name}  ({new_filename}) ...")
            try:
                download_file(primary["url"], dest)
                print(_dl_ok())
                if entry.get("legacy_active"):
                    print(f"    Legacy mode cleared — now on current version.")
                if was_patched:
                    print(f"    Patch cleared — official release installed.")
                    patched.append((name, "replaced", old_filename))
                entry["file"]          = new_filename
                entry["pending"]       = False
                entry.pop("legacy_active",         None)
                entry.pop("legacy_active_version", None)
                entry.pop("legacy_versions",       None)
                entry.pop("patched",               None)
                dirty = True
                if same_version_missing:
                    redownloaded.append(name)
                else:
                    updated.append(name)
            except Exception as e:
                print("  FAILED")
                errors.append((name, str(e)))

        elif error and not is_not_available:
            errors.append((name, error))

        else:
            # Not available for current version — a patched file wins over legacy
            if entry.get("patched"):
                patched.append((name, _patch_state(entry, entries_dir), entry.get("file")))
            elif candidates:
                active, chosen, legacy_errors = _try_legacy_fallback(
                    entry, entries_dir, candidates, loader, name, slug
                )
                dirty = True
                errors.extend(legacy_errors)
                if active:
                    legacy.append((name, chosen))
                else:
                    pending.append(name)
            else:
                if entry.get("file"):
                    delete_file(entries_dir, entry["file"])
                    entry["file"] = None
                    dirty = True
                entry["pending"] = True
                dirty = True
                pending.append(name)

    if dirty:
        save_config(config)

    return updated, ok, pending, legacy, errors, frozen, choose_details, redownloaded, patched


def _print_category_summary(label, updated, ok, pending, legacy, errors, frozen, mc_version, choose_details, redownloaded=(), patched=(), others=False):
    print(f"\n{label}:")
    if updated:
        auto_updated = [n for n in updated if not any(n == c[0] for c in choose_details)]
        if auto_updated:
            print(f"  Updated ({len(auto_updated)}):     {', '.join(auto_updated)}")
    if redownloaded:
        auto_redownloaded = [n for n in redownloaded if not any(n == c[0] for c in choose_details)]
        if auto_redownloaded:
            print(f"  🔁  Redownloaded ({len(auto_redownloaded)}) — file was missing, same version refetched (not a new release): {', '.join(auto_redownloaded)}")
    if ok:
        auto_ok = [n for n in ok if not any(n == c[0] for c in choose_details)]
        if auto_ok:
            print(f"  Up to date ({len(auto_ok)}):  {', '.join(auto_ok)}")
    for name, detail in choose_details:
        print(f"  ✎  {name}: {detail}")
    for name in frozen:
        print(f"  ❄  {name}: FROZEN — skipped, kept current file (run 'unfreeze' to resume)")
    for name in pending:
        print(f"  ⚠  {name}: PENDING — not available for {mc_version}, will retry")
    for name, lver in legacy:
        print(f"  ⚠  {name}: LEGACY — running on {lver} (not available for {mc_version})")
    for name, msg in errors:
        if not any(name == c[0] and "error" in c[1] for c in choose_details):
            print(f"  ✗  {name}: {msg}")
    if patched:
        print(f"  🩹  Patched ({len(patched)}) — details below: {', '.join(p[0] for p in patched)}")
    if not (updated or redownloaded or ok or choose_details or frozen or pending or legacy or errors or patched or others):
        print("  (none)")


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_init():
    if CONFIG_FILE.exists():
        print(f"Config already exists at {CONFIG_FILE}. Delete it first to re-init.")
        return

    print("=== mcmods server setup ===\n")
    mc_version = input("Minecraft version (e.g. 1.21.4):    ").strip()
    loader     = input("Mod loader (e.g. fabric):            ").strip().lower()
    mods_dir   = input("Download directory (full path):      ").strip().strip('"')

    Path(mods_dir).mkdir(parents=True, exist_ok=True)

    config = {
        "mc_version":       mc_version,
        "loader":           loader,
        "mods_dir":         mods_dir,
        "mods":             [],
        "manual_mods":      [],
        "datapacks":        [],
        "manual_datapacks": [],
        "global_legacy_versions": [],
    }
    save_config(config)
    print(f"\nConfig saved to {CONFIG_FILE}")
    print(f"Mods and datapacks will be downloaded to: {mods_dir}")

    if _prompt_yn("\nScan that folder now and register what's already in it?",
                  default=True, indent=""):
        print()
        cmd_scan(config)

    added, skipped = _prompt_extra_adds(
        config,
        "\nAdd anything else by Modrinth slug? (space-separated, Enter to skip each)"
    )
    if added:
        print()
        _print_add_summary("entrie(s)", added, skipped)
        _maybe_prompt_upgrade(config)


# ---------------------------------------------------------------------------
# Scan: register files that are already sitting in the download folder.
# Runs from 'init' and standalone via the 'scan' command — 'init' refuses to
# run once a config exists, so standalone is the only way to rescan a folder
# you've dropped new files into by hand.
#
# Unlike the client script, mods and datapacks share one folder here, so the
# category can't be derived from the location and has to be asked for. The
# extension is a good enough default: server mods are .jar, datapacks .zip.
# ---------------------------------------------------------------------------

def _prompt_yn(label, default=False, indent="      "):
    resp = input(f"{indent}{label} {'[Y/n]' if default else '[y/N]'}: ").strip().lower()
    if not resp:
        return default
    return resp in ("y", "yes")


def _prompt_category(filename):
    """
    Ask whether a scanned file is a mod or a datapack, defaulting on extension.
    Returns "mods" or "datapacks".
    """
    default = "datapacks" if filename.lower().endswith(".zip") else "mods"
    label   = "datapack" if default == "datapacks" else "mod"
    resp = input(f"      Mod or datapack? [m/d, Enter = {label}]: ").strip().lower()
    if not resp:
        return default
    if resp.startswith("d"):
        return "datapacks"
    if resp.startswith("m"):
        return "mods"
    print(f"      Unrecognised — using {label}.")
    return default


def _prompt_entry_flags():
    """
    Ask the per-entry flags for a freshly scanned managed entry. Everything
    defaults to off, so a run of plain Enters registers a normal auto-updating
    entry. Returns the extra config keys to merge into it.
    """
    extra = {}
    if _prompt_yn("Freeze it (keep this exact file, skip updates)?"):
        extra["frozen"] = True
    # 'choose' and manual-vs-managed can't collide: a manual entry is a bare
    # filename in manual_<category> with no slug to pick versions for, so it
    # never reaches this prompt in the first place.
    if _prompt_yn("Pick versions by hand on upgrade (choose)?"):
        extra["choose"] = True
    legacy = input("      Legacy fallback MC version(s), space-separated, first = highest priority (Enter = none): ").strip()
    if legacy:
        extra["legacy_versions"] = legacy.split()
    return extra


def cmd_scan(config):
    """
    Register what's already in the download folder. Files that are already
    known are left alone, so this is safe to re-run at any time.
    """
    directory = config.get("mods_dir", "")
    if not directory:
        print("No download directory configured.")
        return
    d = Path(directory)
    if not d.is_dir():
        print(f"{d} doesn't exist — nothing to scan.")
        return

    # Files only: an entry's "file" is later deleted with unlink(), so a folder
    # would break that.
    files = sorted(p.name for p in d.iterdir()
                   if p.is_file() and p.suffix.lower() in (".jar", ".zip"))
    if not files:
        print(f"Nothing to scan in {d}.")
        return

    print("=== scan ===")
    print("For each file: type its Modrinth slug to have it managed and auto-updated,")
    print("press Enter to register it as a manual entry (tracked but never touched),")
    print("or type 'skip' to leave it unmanaged entirely.")
    print("Managed entries are then asked whether they're a mod or a datapack, and")
    print("about freeze / choose / legacy — Enter accepts the default for each.\n")
    print(f"{len(files)} file(s) in {d}")

    registered, manual, linked, skipped = [], [], [], []

    for i, filename in enumerate(files, 1):
        already_manual = any(e["file"] == filename
                             for k in ("manual_mods", "manual_datapacks")
                             for e in config.get(k, []))
        already_managed = any(e.get("file") == filename
                              for k, _ in _FREEZE_CATEGORIES
                              for e in config.get(k, []))
        already_own = any(e.get("file") == filename for e in config.get("own_mods", []))
        if already_manual or already_managed or already_own:
            print(f"  [{i}/{len(files)}] {filename}  — already registered.")
            skipped.append(filename)
            continue

        print(f"\n  [{i}/{len(files)}] {bold(filename)}")
        title = None
        while True:
            slug = input("      Modrinth slug (Enter = manual, 'skip' = ignore): ").strip()
            if slug.lower() == "skip":
                slug = None
                break
            if not slug:
                break
            print(f"      Looking up '{slug}' ...", end="", flush=True)
            title, err = lookup_project(slug)
            if err:
                print(f"  {err}")
                print("      Try again, or press Enter for manual / type 'skip'.")
                continue
            print(f"  found: {title}")
            break

        if slug is None:
            print("      Skipped — file left alone and unmanaged.")
            skipped.append(filename)
            continue

        key = _prompt_category(filename)

        if not slug:
            manual_key = "manual_mods" if key == "mods" else "manual_datapacks"
            entry_name = input(f"      Name for this manual entry (Enter = '{filename}'): ").strip() or filename
            config.setdefault(manual_key, []).append({"name": entry_name, "file": filename})
            manual.append(filename)
            save_config(config)
            print("      Registered as a manual entry (never touched by upgrade). "
                  "Use the matching 'update-manual*' command later to swap in a newer file.")
            continue

        entries  = config.setdefault(key, [])
        existing = next((e for e in entries if e["slug"] == slug), None)
        if existing and existing.get("condemned"):
            print(f"      '{slug}' is condemned - left alone ('condemn {slug} <filename>' changes its file).")
            skipped.append(filename)
            continue
        if existing:
            existing["file"]    = filename
            existing["pending"] = False
            linked.append(filename)
            print(f"      '{slug}' was already registered — linked this file to it, "
                  f"flags left as they were.")
        else:
            entry = {"slug": slug, "name": title, "file": filename, "pending": False}
            entry.update(_prompt_entry_flags())
            entries.append(entry)
            registered.append(filename)
        save_config(config)

    print("\n=== scan summary ===")
    print(f"  Registered as managed:   {len(registered)}")
    print(f"  Registered as manual:    {len(manual)}")
    print(f"  Linked to existing slug: {len(linked)}")
    print(f"  Skipped:                 {len(skipped)}")
    if registered or linked:
        print("\nRun 'upgrade' to pull newer versions of everything now managed.")


def _auto_legacy_off(config, errors):
    """After a full upgrade: drop the global legacy list once nothing needs it.
    Packs without any release don't count - they keep their file either way."""
    old = config.get("global_legacy_versions")
    # "waiting": the list was set for a version this profile hasn't switched to yet.
    if not old or errors or config.get("global_legacy_waiting"):
        return
    mods = [m for m in config.get("mods", []) if not m.get("frozen")]
    if not mods or any(m.get("pending") or m.get("legacy_active") or m.get("patched")
                       or m.get("condemned", {}).get("no_release") for m in mods):
        return
    if any(e.get("legacy_active") and not e.get("frozen")
           for key in ("resourcepacks", "shaderpacks", "datapacks") for e in config.get(key, [])):
        return
    config["global_legacy_versions"] = []
    if DRY_RUN:
        PLAN.append(("legacy-off", ""))
    save_config(config)
    verb = "would turn off" if DRY_RUN else "turned off"
    print(f"\n{green('✓')}  Every mod has a {config['mc_version']} release - {verb} the global legacy list "
          f"({', '.join(old)}).")


def _run_upgrade(config, targets=None):
    mc_version = config["mc_version"]
    loader     = config["loader"]

    sel = None   # None = everything, else {category: slugs / own entries}
    if targets:
        sel, unknown, names = {}, [], []
        for t in targets:
            entry, key = _find_entry(config, t)
            if entry:
                sel.setdefault(key, []).append(entry["slug"])
            else:
                entry = _own_find(config, t)
                if entry:
                    sel.setdefault("own", []).append(entry)
                else:
                    unknown.append(t)
                    continue
            names.append(entry.get("name", t))
        if unknown:
            print(f"No managed entry with that slug (and no own mod with that name): {', '.join(unknown)}")
            sys.exit(1)
        print(f"Upgrading only {', '.join(names)} - Minecraft {mc_version} ({loader})\n")
    else:
        print(f"Upgrading for Minecraft {mc_version} ({loader})\n")

    def want(key):
        return sel is None or key in sel

    chosen_slugs = sel or {}
    condemned    = []   # (name, state, text), mods and datapacks

    # Mods
    if want("mods"):
        m_updated, m_ok, m_pending, m_legacy, m_errors, m_frozen, m_choose, m_redl, m_patched = _upgrade_entries(
            config, "mods", "mods_dir", loader, mc_version,
            only_slug=chosen_slugs.get("mods"), condemned=condemned
        )
    else:
        m_updated = m_ok = m_pending = m_legacy = m_errors = m_frozen = m_choose = m_redl = m_patched = []

    # Own mods (copied from your build folders, no Modrinth)
    own_results = []
    if want("own"):
        own_entries = chosen_slugs.get("own") or config.get("own_mods", [])
        if own_entries:
            if sel is None:
                print("\n-- Own mods --")
            _own_use_version(config)
            own_results = _upgrade_own_mods(own_entries, config.get("mods_dir", ""))
            save_config(config)

    # Datapacks
    if want("datapacks"):
        if sel is None and config.get("datapacks"):
            print("\n-- Datapacks --")
        dp_updated, dp_ok, dp_pending, dp_legacy, dp_errors, dp_frozen, dp_choose, dp_redl, dp_patched = _upgrade_entries(
            config, "datapacks", "mods_dir", DP_LOADER, mc_version,
            only_slug=chosen_slugs.get("datapacks"), condemned=condemned
        )
    else:
        dp_updated = dp_ok = dp_pending = dp_legacy = dp_errors = dp_frozen = dp_choose = dp_redl = dp_patched = []

    # Summary
    if want("mods"):
        _print_category_summary("Mods", m_updated, m_ok, m_pending, m_legacy, m_errors, m_frozen, mc_version, m_choose, m_redl, m_patched,
                                others=any(e.get("condemned") for e in config.get("mods", [])))
    _print_own_summary(own_results)
    if want("datapacks"):
        _print_category_summary("Datapacks", dp_updated, dp_ok, dp_pending, dp_legacy, dp_errors, dp_frozen, mc_version, dp_choose, dp_redl, dp_patched,
                                others=any(e.get("condemned") for e in config.get("datapacks", [])))

    all_patched = m_patched + dp_patched
    if all_patched:
        print(f"\n🩹 Patched (self-supplied band-aid files):")
        for name, state, fname in all_patched:
            if state == "kept":
                print(f"  🩹  {name}: no {mc_version} release on Modrinth yet — kept your file {fname}")
            elif state == "missing":
                print(f"  {yellow('⚠')}  {name}: no {mc_version} release on Modrinth yet, and your patched file "
                      f"{fname or '(none)'} is missing — put it back or run 'patch_off' / 'link_patch'")
            else:
                print(f"  {green('✓')}  {name}: official {mc_version} release installed — replaced your patched file "
                      f"{fname}, patch flag cleared")

    _print_condemned(condemned)

    all_frozen = m_frozen + dp_frozen
    if all_frozen:
        print(f"\n❄  Frozen ({len(all_frozen)}): {', '.join(all_frozen)}")

    if sel is None:
        for label, key in [("Manual mods", "manual_mods"), ("Manual datapacks", "manual_datapacks")]:
            manual = config.get(key, [])
            if manual:
                print(f"\n{label} (not managed): {', '.join(_manual_label(e) for e in manual)}")

    if sel is None:
        _auto_legacy_off(config, m_errors + dp_errors)

    print("\nDone.")


def cmd_upgrade_chooseall(config):
    mc_version = config["mc_version"]
    loader     = config["loader"]

    for label, entries_key, dir_key, ld in [
        ("mods",      "mods",      "mods_dir",      loader),
        ("datapacks", "datapacks", "mods_dir",  DP_LOADER),
    ]:
        choose_entries = [e for e in config.get(entries_key, []) if e.get("choose") and not e.get("frozen") and not e.get("condemned")]
        if not choose_entries:
            continue

        print(f"\nManual version selection for {len(choose_entries)} {label} — Minecraft {mc_version}\n")
        dirty = False
        for entry in choose_entries:
            name = entry.get("name", entry["slug"])
            _status(f"Checking {name} on Modrinth...")
            versions, error = get_all_versions(entry["slug"], mc_version, ld)
            if error or not versions:
                print(f"  ✗  {name}: {error or 'no versions found'}")
                continue
            result = _upgrade_entry_with_choose(entry, versions, config.get(dir_key, ""), force_prompt=True)
            dirty = True
            if result == "updated":
                print(f"  ✎  {name}: {green('updated to ' + entry.get('file', '?'))}")
            elif result in ("ok", "skipped"):
                print(f"  ✎  {name}: {yellow('skipped (no change)')}")
            else:
                print(f"  ✗  {name}: {result[1]}")

        if dirty:
            save_config(config)

    print("\nDone.")


def cmd_upgrade_masterchoose(config):
    mc_version = config["mc_version"]
    loader     = config["loader"]

    for label, entries_key, dir_key, ld in [
        ("mods",      "mods",      "mods_dir",      loader),
        ("datapacks", "datapacks", "mods_dir",  DP_LOADER),
    ]:
        entries = [e for e in config.get(entries_key, []) if not e.get("frozen") and not e.get("condemned")]
        if not entries:
            continue

        print(f"\nMaster version selection — {label} — Minecraft {mc_version}")
        print("Pick a version for each entry, or skip to leave it unchanged.\n")

        dirty = False
        for entry in entries:
            name    = entry.get("name", entry["slug"])
            _status(f"Checking {name} on Modrinth...")
            versions, error = get_all_versions(entry["slug"], mc_version, ld)
            if error or not versions:
                print(f"  ✗  {name}: {error or 'no versions found'}")
                continue

            # A patched file is the user's own build, so no Modrinth version counts as installed.
            current_id   = None if entry.get("patched") else entry.get("chosen_version_id")
            current_file = None if entry.get("patched") else entry.get("file")
            chosen = _prompt_version_choice(name, versions, current_version_id=current_id, current_filename=current_file)

            if chosen is None:
                print(f"  {yellow('→ skipped')}")
                continue

            picked_id = chosen["id"]
            if picked_id == current_id:
                print(f"  {green('→ already installed, no change')}")
                continue

            files   = chosen.get("files", [])
            primary = next((f for f in files if f.get("primary")), files[0] if files else None)
            if not primary:
                print(f"  ✗  {name}: no downloadable file in chosen version")
                continue

            new_filename = primary["filename"]
            old_filename = entry.get("file")
            entries_dir  = config.get(dir_key, "")
            if old_filename and old_filename != new_filename:
                delete_file(entries_dir, old_filename)

            dest = Path(entries_dir) / new_filename
            _progress(f"  {_dl_verb()} {name}  ({new_filename}) ...")
            try:
                download_file(primary["url"], dest)
                print(_dl_ok())
                entry["file"]              = new_filename
                entry["pending"]           = False
                entry["chosen_version_id"] = picked_id
                entry.pop("skipped_version_id", None)
                entry.pop("legacy_active",         None)
                entry.pop("legacy_active_version", None)
                entry.pop("legacy_versions",       None)
                if entry.pop("patched", None):
                    print(f"  {cyan('→ patch cleared, official release installed')}")
                if not entry.get("choose"):
                    entry["choose"] = True
                    print(f"  {cyan('→ choose enabled automatically')}")
                dirty = True
            except Exception as e:
                print("  FAILED")
                print(f"  ✗  {name}: {e}")

        if dirty:
            save_config(config)

    print("\nDone.")


def cmd_set_version(config, new_version):
    old = config["mc_version"]
    config["mc_version"] = new_version
    config.pop("global_legacy_waiting", None)
    print(f"Version change: {old}  →  {new_version}\n")
    cmd_upgrade(config, on_apply=lambda: save_config(config))


# ---------------------------------------------------------------------------
# Presets: batch-add every slug listed in a Presets/Servers/<name>.json file.
# Only registers entries — same as running 'add'/'add_dp' once per slug — so
# 'upgrade' still has to be run afterwards to download them.
# ---------------------------------------------------------------------------

def get_presets_dir():
    return SCRIPT_DIR / "Presets" / "Servers"


def _available_presets():
    presets_dir = get_presets_dir()
    if not presets_dir.exists():
        return []
    return sorted(p.stem for p in presets_dir.glob("*.json"))


def _find_preset_file(name):
    presets_dir = get_presets_dir()
    if not presets_dir.exists():
        return None
    target = name.lower()
    for p in presets_dir.glob("*.json"):
        if p.stem.lower() == target:
            return p
    return None


def cmd_config(config, name):
    preset_file = _find_preset_file(name)
    if not preset_file:
        print(f"No preset named '{name}' found in {get_presets_dir()}.")
        available = _available_presets()
        if available:
            print(f"Available presets: {', '.join(available)}")
        else:
            print("No preset files exist there yet.")
        return

    try:
        with open(preset_file, encoding="utf-8") as f:
            preset = json.load(f)
    except Exception as e:
        print(f"Failed to read preset '{preset_file.name}': {e}")
        return

    print(f"Applying preset '{preset_file.stem}' ({preset_file.name})...\n")

    categories = [
        ("Mods",      "mods",      cmd_add),
        ("Datapacks", "datapacks", cmd_add_dp),
    ]

    total_added   = []
    total_skipped = []
    for label, key, add_fn in categories:
        slugs = preset.get(key, [])
        if not slugs:
            continue
        print(f"-- {label} --")
        added, skipped = add_fn(config, slugs, prompt_upgrade=False, announce=False)
        total_added   += added
        total_skipped += skipped
        print()

    extra_added, extra_skipped = _prompt_extra_adds(
        config, "Add anything else by hand before downloading? (space-separated slugs, Enter to skip each)"
    )
    total_added   += extra_added
    total_skipped += extra_skipped
    print()

    print("=== Preset summary ===")
    _print_add_summary("entrie(s)", total_added, total_skipped)

    if total_added:
        _maybe_prompt_upgrade(config)


# ---------------------------------------------------------------------------
# Shared version picker helpers
# ---------------------------------------------------------------------------

def _prompt_version_choice(name, versions, current_version_id=None, current_filename=None):
    print(f"\n  New versions available for {bold(name)}:")
    for i, v in enumerate(versions, 1):
        vtype   = v.get("version_type", "?")
        vnum    = v.get("version_number", "?")
        date    = v.get("date_published", "")[:10]
        line    = f"    {i:2d}.  [{vtype:7s}]  {vnum}  ({date})"
        files   = v.get("files", [])
        primary = next((f for f in files if f.get("primary")), files[0] if files else None)
        v_filename = primary["filename"] if primary else None
        is_installed = (
            (current_version_id and v.get("id") == current_version_id) or
            (current_filename and v_filename == current_filename)
        )
        if is_installed:
            line = green(line + "  ← installed")
        print(line)
    print(f"    {yellow('-1 / Enter = skip for now')}")
    while True:
        raw = input(f"  Pick version for {name} [1-{len(versions)}, Enter=skip]: ").strip()
        if raw in ("", "-1"):
            return None
        try:
            idx = int(raw)
            if 1 <= idx <= len(versions):
                return versions[idx - 1]
        except ValueError:
            pass
        print(f"  Please enter a number between 1 and {len(versions)}, or -1/Enter to skip.")


def _upgrade_entry_with_choose(entry, versions, entries_dir, force_prompt=False):
    """
    Returns one of: "updated", "redownloaded", "ok", "skipped", ("error", msg).
    "redownloaded" means the already-chosen version was still current but its
    file had gone missing, so it was silently re-fetched — not a new choice.
    """
    name      = entry.get("name", entry["slug"])
    newest    = versions[0]
    newest_id = newest["id"]
    is_missing_refetch = False
    patched   = bool(entry.get("patched"))
    cur_id    = None if patched else entry.get("chosen_version_id")
    cur_file  = None if patched else entry.get("file")

    if not force_prompt:
        file_present = entry.get("file") and (Path(entries_dir) / entry["file"]).exists()
        if newest_id == cur_id:
            if file_present:
                return "ok"
            chosen = newest
            is_missing_refetch = True
        elif newest_id == entry.get("skipped_version_id"):
            return "skipped"
        elif DRY_RUN:
            PLAN.append(("choose", name))
            return "later"
        else:
            chosen = _prompt_version_choice(name, versions, current_version_id=cur_id, current_filename=cur_file)
    else:
        chosen = _prompt_version_choice(name, versions, current_version_id=cur_id, current_filename=cur_file)

    if chosen is None:
        entry["skipped_version_id"] = newest_id
        return "skipped"

    files   = chosen.get("files", [])
    primary = next((f for f in files if f.get("primary")), files[0] if files else None)
    if not primary:
        return ("error", "no downloadable file in chosen version")

    new_filename = primary["filename"]
    old_filename = entry.get("file")
    if old_filename and old_filename != new_filename:
        delete_file(entries_dir, old_filename)

    dest = Path(entries_dir) / new_filename
    _progress(f"  {_dl_verb()} {name}  ({new_filename}) ...")
    try:
        download_file(primary["url"], dest)
        print(_dl_ok())
        entry["file"]              = new_filename
        entry["pending"]           = False
        entry["chosen_version_id"] = chosen["id"]
        entry.pop("skipped_version_id", None)
        entry.pop("legacy_active",         None)
        entry.pop("legacy_active_version", None)
        entry.pop("legacy_versions",       None)
        if entry.pop("patched", None):
            print(f"    Patch cleared — official release installed.")
        return "redownloaded" if is_missing_refetch else "updated"
    except Exception as e:
        print("  FAILED")
        return ("error", str(e))


# ---------------------------------------------------------------------------
# Mod commands
# ---------------------------------------------------------------------------

def _add_slugs(config, entries_key, slugs):
    """
    Register each slug in `slugs` under config[entries_key], skipping any
    that are already present (within this call or already in the config).
    Returns (added, skipped): added is a list of (slug, name) tuples,
    skipped is a list of slugs that were already registered.
    """
    existing = {e["slug"] for e in config.get(entries_key, [])}
    added   = []
    skipped = []
    for slug in slugs:
        if slug in existing:
            skipped.append(slug)
            continue
        print(f"Looking up '{slug}' on Modrinth...", end="", flush=True)
        name = get_project_name(slug)
        print(f"  found: {name}")
        config.setdefault(entries_key, []).append({"slug": slug, "name": name, "file": None, "pending": True})
        existing.add(slug)
        added.append((slug, name))
    if added:
        save_config(config)
    return added, skipped


def _print_add_summary(label, added, skipped):
    if added:
        print(f"\nAdded {len(added)} {label}: {', '.join(n for _, n in added)}.")
        print("Run 'upgrade' to download them.")
    if skipped:
        print(f"Already registered, skipped {len(skipped)}: {', '.join(skipped)}.")
    if not added and not skipped:
        print("Nothing to add.")


def _maybe_prompt_upgrade(config):
    resp = input("Upgrade now? [Y/n]: ").strip().lower()
    if resp in ("", "y", "yes"):
        cmd_upgrade(config)


def _prompt_extra_adds(config, prompt_line):
    """
    Ask once per category for extra slugs to register by hand. Shared by
    'config <preset>' and 'init'. Returns (added, skipped) in the same shape
    as _add_slugs, so callers can fold it into their own summary.
    """
    categories = [
        ("Mods",      cmd_add),
        ("Datapacks", cmd_add_dp),
    ]
    total_added, total_skipped = [], []
    print(prompt_line)
    for label, add_fn in categories:
        extra = input(f"  Extra {label.lower()}: ").strip()
        if not extra:
            continue
        added, skipped = add_fn(config, extra.split(), prompt_upgrade=False, announce=False)
        total_added   += added
        total_skipped += skipped
    return total_added, total_skipped


def cmd_add(config, slugs, prompt_upgrade=True, announce=True):
    added, skipped = _add_slugs(config, "mods", slugs)
    if announce:
        _print_add_summary("mod(s)", added, skipped)
    if added and prompt_upgrade:
        _maybe_prompt_upgrade(config)
    return added, skipped


def cmd_remove(config, slug):
    mod = next((m for m in config.get("mods", []) if m["slug"] == slug), None)
    if not mod:
        print(f"No managed mod with slug '{slug}' found.")
        return
    name = mod.get("name", slug)
    _condemn_before_remove(config, mod, "mods")
    if mod.get("file"):
        if delete_file(config["mods_dir"], mod["file"]):
            print(f"Deleted file: {mod['file']}")
    config["mods"] = [m for m in config["mods"] if m["slug"] != slug]
    save_config(config)
    print(f"Removed '{name}' from the list.")


def cmd_add_manual(config, filename, name=None):
    _manual_add(config, "manual_mods", filename, name, "mod")


def cmd_remove_manual(config, identifier):
    _manual_remove(config, "manual_mods", identifier, "mod")


def cmd_update_manual(config, identifier, new_filename):
    _manual_update(config, "manual_mods", identifier, new_filename, "mod")


# ---------------------------------------------------------------------------
# Legacy fallback commands — shared by mods and datapacks.
# ---------------------------------------------------------------------------

def _legacy_on(config, entries_key, slug, legacy_versions, label, add_cmd):
    entry = next((e for e in config.get(entries_key, []) if e["slug"] == slug), None)
    if not entry:
        print(f"No managed {label} with slug '{slug}' found. Add it first with '{add_cmd}'.")
        return
    name = entry.get("name", slug)
    entry["legacy_versions"] = legacy_versions
    save_config(config)
    print(f"Legacy fallback set for '{name}': will try {', '.join(legacy_versions)} (in that order) "
          f"if {config['mc_version']} is unavailable.")
    if config.get("global_legacy_versions"):
        print(f"Note: the global legacy list ({', '.join(config['global_legacy_versions'])}) is tried first — "
              f"it takes priority over this per-entry list.")
    print("Running upgrade to apply...")
    cmd_upgrade(config)


def _legacy_off(config, entries_key, slug, label):
    entry = next((e for e in config.get(entries_key, []) if e["slug"] == slug), None)
    if not entry:
        print(f"No managed {label} with slug '{slug}' found.")
        return
    name = entry.get("name", slug)
    had_legacy_file = bool(entry.get("file") and entry.get("legacy_active"))
    if had_legacy_file:
        if delete_file(config["mods_dir"], entry["file"]):
            print(f"Deleted legacy file: {entry['file']}")
        entry["file"]    = None
        entry["pending"] = True
    entry["legacy_active"] = False
    entry.pop("legacy_active_version", None)
    entry.pop("legacy_versions", None)
    save_config(config)
    if had_legacy_file:
        print(f"Legacy mode cleared for '{name}'. Running upgrade to retry current version...")
        cmd_upgrade(config)
    else:
        print(f"Legacy mode cleared for '{name}'. Already on a current release — nothing to re-download.")


def cmd_legacy_on(config, slug, legacy_versions):
    _legacy_on(config, "mods", slug, legacy_versions, "mod", "add")


def cmd_legacy_off(config, slug):
    _legacy_off(config, "mods", slug, "mod")


def cmd_legacy_on_global(config, legacy_versions):
    config["global_legacy_versions"] = legacy_versions
    config.pop("global_legacy_waiting", None)
    save_config(config)
    print(f"Global legacy fallback set: {', '.join(legacy_versions)} (in that order) — "
          f"tried before any per-entry legacy list, for every mod/datapack that's unavailable "
          f"for {config['mc_version']}.")
    print("Running upgrade to apply...")
    cmd_upgrade(config)


def cmd_legacy_off_global(config):
    if not config.get("global_legacy_versions"):
        print("No global legacy fallback is set.")
        return
    config["global_legacy_versions"] = []
    config.pop("global_legacy_waiting", None)
    save_config(config)
    print("Global legacy fallback cleared.")
    print("Running upgrade to apply...")
    cmd_upgrade(config)


def _known_rc_versions(mc_version, include_pre=False):
    """Modrinth's game-version tags for mc_version's release candidates (and
    optionally pre-releases after them), highest number first. Handles both
    naming styles Modrinth uses: '26.4-rc-2' and the older '1.21.4-rc2'.
    Sorted by the parsed number — the API's own order isn't reliable."""
    tags = modrinth_get("/tag/game_version")
    pat  = re.compile(rf"^{re.escape(mc_version)}-(rc|pre)-?(\d+)$", re.IGNORECASE)
    rcs, pres = [], []
    for t in tags:
        m = pat.match(t.get("version", ""))
        if m:
            (rcs if m.group(1).lower() == "rc" else pres).append((int(m.group(2)), t["version"]))
    found = [v for _, v in sorted(rcs, reverse=True)]
    if include_pre:
        found += [v for _, v in sorted(pres, reverse=True)]
    return found


def cmd_legacy_on_global_rc(config, args):
    include_pre = "--pre" in args
    rest        = [a for a in args if a != "--pre"]
    target      = rest[0] if rest else config["mc_version"]
    kinds       = "release candidates and pre-releases" if include_pre else "release candidates"
    print(f"Asking Modrinth for known {kinds} of {target}...")
    try:
        found = _known_rc_versions(target, include_pre)
    except Exception as e:
        print(f"✗  Couldn't fetch the version list from Modrinth: {e}")
        return
    if not found:
        print(f"Modrinth knows no {kinds} for {target} — global legacy list left unchanged.")
        return
    if target != config["mc_version"]:
        # Don't upgrade yet: on the current version these candidates would be
        # tried for every mod/datapack that lacks a current release, pulling in
        # builds for a Minecraft version you aren't on.
        config["global_legacy_versions"] = found
        config["global_legacy_waiting"] = True
        save_config(config)
        print(f"Global legacy fallback set: {', '.join(found)} (in that order).")
        print(f"This profile is still on {config['mc_version']}, so no upgrade was run. "
              f"Next: 'set-version {target}'.")
        return
    cmd_legacy_on_global(config, found)


def _cmd_link(config, entries_key, label, slug, filename, patch=False):
    entry = next((e for e in config.get(entries_key, []) if e["slug"] == slug), None)
    if not entry:
        print(f"No managed {label} with slug '{slug}' found. Add it first.")
        return
    if entry.get("condemned"):
        print(f"'{entry.get('name', slug)}' is condemned - use 'condemn {slug} <filename>' "
              f"or 'uncondemn {slug}' first.")
        return
    d = config.get("mods_dir", "")
    if d and not (Path(d) / filename).exists():
        print(f"Note: '{filename}' not found in the download directory yet — linking anyway.")
    entry["file"]    = filename
    entry["pending"] = False
    if patch:
        _mark_patched(entry)
    save_config(config)
    print(f"Linked '{filename}' to {label} '{entry.get('name', slug)}'.")
    if patch:
        _print_patch_explainer(config)
    else:
        print("You can now 'freeze' it to keep this file across upgrades, or 'patch_on' it to keep it")
        print("only until an official release for this Minecraft version shows up.")


def cmd_link(config, slug, filename, patch=False):
    _cmd_link(config, "mods", "mod", slug, filename, patch)


# ---------------------------------------------------------------------------
# Patch mode: a self-supplied band-aid file (e.g. a jar you rebuilt for the
# new MC version) that upgrade keeps instead of deleting while Modrinth has
# nothing for the configured version. The first official release replaces it
# and clears the flag. Takes precedence over legacy fallback.
# ---------------------------------------------------------------------------

def _mark_patched(entry):
    entry["patched"] = True
    entry.pop("legacy_active",         None)
    entry.pop("legacy_active_version", None)


def _patch_state(entry, d):
    return "kept" if entry.get("file") and (Path(d) / entry["file"]).exists() else "missing"


def _print_patch_explainer(config):
    print(f"Marked as PATCHED: upgrade keeps this file while Modrinth has nothing for "
          f"{config['mc_version']}, and replaces it (clearing the flag) once an official release appears.")


def cmd_patch_on(config, slug):
    entry, _ = _find_entry(config, slug)
    if not entry:
        print(f"No managed mod/datapack with slug '{slug}' found.")
        return
    name = entry.get("name", slug)
    if entry.get("condemned"):
        print(f"'{name}' is condemned, which already keeps your file - 'uncondemn' it first.")
        return
    if not entry.get("file"):
        print(f"'{name}' has no file linked — use 'link_patch' (or link_patch_dp) to attach one.")
        return
    _mark_patched(entry)
    entry["pending"] = False
    save_config(config)
    print(f"'{name}' ({entry['file']}):")
    _print_patch_explainer(config)


def cmd_patch_off(config, slug):
    entry, _ = _find_entry(config, slug)
    if not entry:
        print(f"No managed mod/datapack with slug '{slug}' found.")
        return
    name = entry.get("name", slug)
    if not entry.pop("patched", None):
        print(f"'{name}' was not patched.")
        return
    save_config(config)
    print(f"Patch flag cleared for '{name}'. The file stays for now; the next 'upgrade' treats it normally")
    print("(if nothing is available for the current version, that means pending/legacy as usual).")


def cmd_choose(config, slug):
    mod = next((m for m in config.get("mods", []) if m["slug"] == slug), None)
    if not mod:
        print(f"No managed mod with slug '{slug}' found.")
        return
    mod["choose"] = True
    save_config(config)
    print(f"Manual version selection enabled for '{mod.get('name', slug)}'.")


def cmd_unchoose(config, slug):
    mod = next((m for m in config.get("mods", []) if m["slug"] == slug), None)
    if not mod:
        print(f"No managed mod with slug '{slug}' found.")
        return
    mod.pop("choose", None)
    mod.pop("chosen_version_id", None)
    mod.pop("skipped_version_id", None)
    save_config(config)
    print(f"Manual version selection disabled for '{mod.get('name', slug)}'. It will auto-update normally from now on.")


def cmd_unchoose_all(config):
    count = 0
    for mod in config.get("mods", []):
        if mod.get("choose"):
            mod.pop("choose", None)
            mod.pop("chosen_version_id", None)
            mod.pop("skipped_version_id", None)
            count += 1
    save_config(config)
    print(f"Cleared manual version selection from {count} mod{'s' if count != 1 else ''}.")


# ---------------------------------------------------------------------------
# Datapack commands
# ---------------------------------------------------------------------------

def cmd_add_dp(config, slugs, prompt_upgrade=True, announce=True):
    added, skipped = _add_slugs(config, "datapacks", slugs)
    if announce:
        _print_add_summary("datapack(s)", added, skipped)
    if added and prompt_upgrade:
        _maybe_prompt_upgrade(config)
    return added, skipped


def cmd_remove_dp(config, slug):
    dp = next((d for d in config.get("datapacks", []) if d["slug"] == slug), None)
    if not dp:
        print(f"No managed datapack with slug '{slug}' found.")
        return
    name = dp.get("name", slug)
    _condemn_before_remove(config, dp, "datapacks")
    if dp.get("file"):
        if delete_file(config.get("mods_dir", ""), dp["file"]):
            print(f"Deleted file: {dp['file']}")
    config["datapacks"] = [d for d in config["datapacks"] if d["slug"] != slug]
    save_config(config)
    print(f"Removed datapack '{name}' from the list.")


def cmd_add_manual_dp(config, filename, name=None):
    _manual_add(config, "manual_datapacks", filename, name, "datapack")


def cmd_remove_manual_dp(config, identifier):
    _manual_remove(config, "manual_datapacks", identifier, "datapack")


def cmd_update_manual_dp(config, identifier, new_filename):
    _manual_update(config, "manual_datapacks", identifier, new_filename, "datapack")


def cmd_legacy_on_dp(config, slug, legacy_versions):
    _legacy_on(config, "datapacks", slug, legacy_versions, "datapack", "add_dp")


def cmd_legacy_off_dp(config, slug):
    _legacy_off(config, "datapacks", slug, "datapack")


def cmd_link_dp(config, slug, filename, patch=False):
    _cmd_link(config, "datapacks", "datapack", slug, filename, patch)


def cmd_choose_dp(config, slug):
    dp = next((d for d in config.get("datapacks", []) if d["slug"] == slug), None)
    if not dp:
        print(f"No managed datapack with slug '{slug}' found.")
        return
    dp["choose"] = True
    save_config(config)
    print(f"Manual version selection enabled for '{dp.get('name', slug)}'.")


def cmd_unchoose_dp(config, slug):
    dp = next((d for d in config.get("datapacks", []) if d["slug"] == slug), None)
    if not dp:
        print(f"No managed datapack with slug '{slug}' found.")
        return
    dp.pop("choose", None)
    dp.pop("chosen_version_id", None)
    dp.pop("skipped_version_id", None)
    save_config(config)
    print(f"Manual version selection disabled for '{dp.get('name', slug)}'. It will auto-update normally from now on.")


def cmd_unchoose_all_dp(config):
    count = 0
    for dp in config.get("datapacks", []):
        if dp.get("choose"):
            dp.pop("choose", None)
            dp.pop("chosen_version_id", None)
            dp.pop("skipped_version_id", None)
            count += 1
    save_config(config)
    print(f"Cleared manual version selection from {count} datapack{'s' if count != 1 else ''}.")


# ---------------------------------------------------------------------------
# Condemn: your own fixed file stands in for a Modrinth version with a bug.
# Stored on the entry as
#   "condemned": {"file": your file, "versions": [condemned Modrinth ids],
#                 "quarantined": its path while a newer version is on trial,
#                 "trial": that version's id, "parked": True after 'clear'}
# Takes precedence over choose, patch and legacy; 'freeze' still wins.
# ---------------------------------------------------------------------------

def _condemn_dir(config, entry, key):
    return config.get("mods_dir", "")


def _condemn_loader(config, key):
    return DP_LOADER if key == "datapacks" else config["loader"]


def _condemn_quarantine(config):
    """"quarantine_dir" from the config, else a folder next to the download folder."""
    d = Path(config["mods_dir"])
    return config.get("quarantine_dir") or str(d.with_name(d.name + "_Quarantine"))


def quarantine_file(quarantine_dir, src_path):
    """Move src_path into the quarantine folder without overwriting anything there."""
    src = Path(src_path)
    if not src.exists():
        return None
    qdir = Path(quarantine_dir)
    qdir.mkdir(parents=True, exist_ok=True)
    dest, n = qdir / src.name, 2
    while dest.exists():
        dest = qdir / f"{src.stem}_{n}{src.suffix}"
        n += 1
    shutil.move(str(src), str(dest))
    return dest


def _follow_config(directory, old, new):
    pass   # no shader packs on a server


def _version_label(v):
    return f"{v.get('version_number', '?')} [{v.get('version_type', '?')}]"


def _primary_file(version):
    files = version.get("files", [])
    return next((f for f in files if f.get("primary")), files[0] if files else None)


def _ask(prompt):
    try:
        return input(prompt).strip().lower()
    except EOFError:
        print()
        return ""


def _download_to(url, directory, filename):
    """Download through a .part file, so a failed download leaves nothing behind."""
    dest = Path(directory) / filename
    if DRY_RUN:
        download_file(url, dest)
        return
    part = Path(directory) / (filename + ".part")
    try:
        download_file(url, part)
        os.replace(part, dest)
    finally:
        if part.exists():
            part.unlink()


def _quarantine_patch(config, entry, directory):
    """Move your condemned file into quarantine and remember where it went."""
    c = entry["condemned"]
    dest = quarantine_file(_condemn_quarantine(config), Path(directory) / c["file"])
    if dest:
        c["quarantined"] = str(Path(dest).resolve())
        print(f"    Quarantined your file: {c['file']}  →  {dest}")
    return dest


def _restore_patch(entry, directory):
    """Put the quarantined file back and remove the version that was on trial.
    False (and nothing changed) if the quarantined file is gone."""
    c = entry["condemned"]
    if not c.get("quarantined") or not Path(c["quarantined"]).is_file():
        return False
    current = entry.get("file")
    if current:
        _follow_config(directory, current, c["file"])
        delete_file(directory, current)
    Path(directory).mkdir(parents=True, exist_ok=True)
    dest = Path(directory) / c["file"]
    if dest.exists():
        print(f"    '{c['file']}' is already there again; the quarantined copy stays in quarantine.")
    else:
        shutil.move(c["quarantined"], str(dest))
    entry["file"]    = c["file"]
    entry["pending"] = False
    if "outdated" in entry:
        entry["outdated"] = False
    for k in ("quarantined", "trial", "parked"):
        c.pop(k, None)
    return True


def _upgrade_condemned(config, entry, key, versions, error):
    """The upgrade step for a condemned entry. Returns (state, text).
    "lifted": the condemn is gone, the entry goes on to upgrade normally.
    "updated" / "redownloaded" / "error" also show up in the usual summary lines."""
    c         = entry["condemned"]
    name      = entry.get("name", entry["slug"])
    directory = _condemn_dir(config, entry, key)
    mc        = config["mc_version"]

    def present():
        return bool(entry.get("file")) and (Path(directory) / entry["file"]).is_file()

    def lift(text):
        del entry["condemned"]
        save_config(config)
        return "lifted", text

    if c.get("parked"):   # 'clear' moved your file to quarantine
        if DRY_RUN:
            PLAN.append(("condemn", name))
            return "ok", f"would bring your file {c['file']} back from quarantine"
        if not _restore_patch(entry, directory):
            return lift(f"your file {c['file']} is gone from quarantine - condemn lifted")
        save_config(config)
        print(f"    {name}: brought your file back from quarantine ({c['file']})")

    if c.get("quarantined"):   # a newer version is on trial
        if not Path(c["quarantined"]).is_file():
            return lift("your quarantined file no longer exists - condemn lifted")
        if DRY_RUN:
            PLAN.append(("condemn", name))
        else:
            _status_clear()
            if _ask(f"\n  {name}: delete your quarantined file {c['file']}? "
                    f"That lifts the condemn. [y/N]: ") in ("y", "yes"):
                Path(c["quarantined"]).unlink()
                return lift(f"deleted the quarantined {c['file']} - condemn lifted")
    on_trial = bool(c.get("quarantined"))

    if not versions:
        if error and "not_available" not in error:
            return "error", error
        c["no_release"] = True
        if present():
            return "ok", f"no {mc} release on Modrinth - kept {entry['file']}"
        return "missing", (f"no {mc} release on Modrinth, and {entry.get('file') or c['file']} is missing - "
                           f"put it back or run 'uncondemn'")
    c.pop("no_release", None)
    latest  = versions[0]
    label   = _version_label(latest)
    primary = _primary_file(latest)

    if on_trial and latest["id"] == c.get("trial"):
        if present():
            return "ok", f"{label} on trial - your file is in quarantine"
        if not primary:
            return "error", "no downloadable file in API response"
        _progress(f"  {_dl_verb()} {name}  ({primary['filename']}) ...")
        try:
            _download_to(primary["url"], directory, primary["filename"])
        except Exception as e:
            print("  FAILED")
            return "error", str(e)
        print(_dl_ok())
        entry["file"], entry["pending"] = primary["filename"], False
        return "redownloaded", f"{label} on trial - file was missing, downloaded again"

    if latest["id"] in c["versions"]:
        if not present():
            return "missing", (f"{label} is condemned, but {entry.get('file') or c['file']} is missing - "
                               f"put it back or run 'uncondemn'")
        if on_trial:
            return "ok", f"newest is the condemned {label} - kept the installed {entry['file']}"
        return "ok", f"{label} ignored - using your file {entry['file']}"

    # Something you haven't condemned yet.
    if DRY_RUN:
        PLAN.append(("condemn", name))
        return "ok", f"new version {label} - you will be asked about it when applying"
    _status_clear()
    date = latest.get("date_published", "")[:10]
    print(f"\n  {bold(name)} is condemned, and Modrinth has a new version: {label}  {date}")
    choice = _ask("  [I]nstall it   [C]ondemn it too   [S]kip for now (default): ")
    if choice in ("c", "condemn"):
        c["versions"].append(latest["id"])
        if on_trial and _restore_patch(entry, directory):
            return "ok", f"{label} condemned - removed the version on trial, your file is back"
        return "ok", f"{label} condemned too - still using your file"
    if choice not in ("i", "install"):
        return "ok", f"{label} skipped for now - you will be asked again next upgrade"
    if not primary:
        return "error", "no downloadable file in API response"

    new, old = primary["filename"], entry.get("file")
    moved = False
    if not on_trial and present():
        moved = bool(_quarantine_patch(config, entry, directory))
    _progress(f"  Downloading {name}  ({new}) ...")
    try:
        _download_to(primary["url"], directory, new)
    except Exception as e:
        print("  FAILED")
        if moved:
            shutil.move(c.pop("quarantined"), str(Path(directory) / c["file"]))
            print("    Your file was put back.")
        return "error", str(e)
    print(_dl_ok())
    if old and old != new:
        _follow_config(directory, old, new)
        delete_file(directory, old)
    entry["file"], entry["pending"] = new, False
    if "outdated" in entry:
        entry["outdated"] = False
    for k in ("legacy_active", "legacy_active_version", "legacy_versions", "patched", "skipped_version_id"):
        entry.pop(k, None)
    if entry.get("choose"):
        entry["chosen_version_id"] = latest["id"]
    if not (on_trial or moved):
        del entry["condemned"]
        save_config(config)
        return "updated", f"installed {label} - your file was already missing, so the condemn is lifted"
    c["trial"] = latest["id"]
    save_config(config)
    return "updated", (f"installed {label} - your file is quarantined; the next upgrade asks whether to "
                       f"delete it ('condemn {entry['slug']}' goes back to it)")


def cmd_condemn(config, slug, filename=None):
    """condemn <slug> <file>: use your fixed file instead of the installed version.
    condemn <slug>: the version on trial is bad too - back to your file."""
    entry, key = _find_entry(config, slug)
    if not entry:
        print(f"No managed mod/datapack with slug '{slug}' found.")
        return
    name      = entry.get("name", slug)
    directory = _condemn_dir(config, entry, key)
    c         = entry.get("condemned")

    if filename is None:
        if not c:
            print(f"'{name}' isn't condemned yet, so it needs your fixed file: condemn {slug} <filename>")
            print(f"(put the file into {directory} first)")
        elif c.get("parked"):
            print(f"'{name}' is condemned; its file was cleared and comes back with the next 'upgrade'.")
        elif not c.get("quarantined"):
            print(f"'{name}' is already condemned and using your file {c['file']}.")
        else:
            trial = c.get("trial")
            if not _restore_patch(entry, directory):
                print(f"The quarantined file for '{name}' is gone - run 'condemn {slug} <filename>' with a new one.")
                return
            if trial and trial not in c["versions"]:
                c["versions"].append(trial)
            save_config(config)
            print(f"Condemned the version on trial for '{name}' and restored your file {c['file']}.")
        return

    if Path(filename).name != filename:
        print(f"Give just the file name; the file has to be in {directory}.")
        return
    if not (Path(directory) / filename).is_file():
        print(f"'{filename}' not found in {directory}.")
        print("Copy your fixed file there first, then run this command again.")
        return
    _condemn_quarantine(config)   # fails early if there is nowhere to quarantine to
    mc = config["mc_version"]
    versions, error = get_all_versions(slug, mc, _condemn_loader(config, key))
    if error and "not_available" not in error:
        print(f"Couldn't ask Modrinth ({error}) - nothing was changed.")
        return
    versions = versions or []

    known = {}
    for v in versions:
        primary = _primary_file(v)
        if primary:
            known.setdefault(primary["filename"], v["id"])
    old = entry.get("file")
    bad = c.get("trial") if c and c.get("quarantined") and not c.get("parked") else None
    if not bad and old != filename:
        bad = known.get(old)           # the version that is installed
    if not bad and versions:
        bad = versions[0]["id"]

    if old and old != filename and (Path(directory) / old).is_file():
        _follow_config(directory, old, filename)
        if old in known:
            delete_file(directory, old)
            print(f"Deleted the downloaded file: {old}")
        else:
            # Not something Modrinth can give back for this version - keep it.
            dest = quarantine_file(_condemn_quarantine(config), Path(directory) / old)
            print(f"Quarantined the previous file: {old}  →  {dest}")

    versions_out = list(c["versions"]) if c else []
    if bad and bad not in versions_out:
        versions_out.append(bad)
    entry["file"], entry["pending"] = filename, False
    if "outdated" in entry:
        entry["outdated"] = False
    for k in ("legacy_active", "legacy_active_version", "patched", "skipped_version_id", "chosen_version_id"):
        entry.pop(k, None)
    entry["condemned"] = {"file": filename, "versions": versions_out}
    save_config(config)

    condemned = next((v for v in versions if v["id"] == bad), None)
    what = f"version {_version_label(condemned)}" if condemned else "nothing yet (no release on Modrinth)"
    print(f"Condemned '{name}': using your file {filename}, ignoring {what}.")
    print("'upgrade' will ask before installing any other version.")
    if versions and versions[0]["id"] not in versions_out:
        print(f"Modrinth already has {_version_label(versions[0])}; the next 'upgrade' asks about it.")
    if entry.get("frozen"):
        print("Note: this entry is frozen, so 'upgrade' skips it until you unfreeze it.")


def cmd_uncondemn(config, slug):
    entry, key = _find_entry(config, slug)
    if not entry:
        print(f"No managed mod/datapack with slug '{slug}' found.")
        return
    name = entry.get("name", slug)
    c    = entry.get("condemned")
    if not c:
        print(f"'{name}' is not condemned.")
        return
    directory = _condemn_dir(config, entry, key)
    if c.get("quarantined"):
        del entry["condemned"]
        save_config(config)
        print(f"Condemn lifted for '{name}'. Your file stays in quarantine: {c['quarantined']}")
        return
    if (Path(directory) / c["file"]).is_file():
        _quarantine_patch(config, entry, directory)
    del entry["condemned"]
    entry["pending"] = True
    save_config(config)
    print(f"Condemn lifted for '{name}'.")
    if entry.get("frozen"):
        print("The entry is frozen, so nothing is downloaded until you unfreeze it and upgrade.")
    else:
        print("Running upgrade for it...")
        cmd_upgrade(config, [slug])
        entry = _find_entry(config, slug)[0]
    if entry.get("file") == c["file"] and not (Path(directory) / c["file"]).is_file():
        entry["file"], entry["pending"] = None, True
        save_config(config)


def _condemn_before_remove(config, entry, key):
    """'remove' must not delete your own file."""
    c = entry.get("condemned")
    if not c:
        return
    if c.get("quarantined"):
        print(f"Your condemned file stays in quarantine: {c['quarantined']}")
    else:
        _quarantine_patch(config, entry, _condemn_dir(config, entry, key))


def _condemn_before_clear(config, entry, key):
    """'clear' parks your own file in quarantine; the next upgrade brings it back."""
    c = entry.get("condemned")
    if c and not c.get("quarantined") and _quarantine_patch(config, entry, _condemn_dir(config, entry, key)):
        c["parked"] = True


def _print_condemned(notes):
    if not notes:
        return
    print("\n⛔ Condemned (your own file instead of a buggy version):")
    for name, state, text in notes:
        mark = yellow("⚠") if state in ("missing", "error") else "⛔"
        print(f"  {mark}  {name}: {text}")


# ---------------------------------------------------------------------------
# Own mods — JARs you build yourself (e.g. a Gradle project's build/libs
# folder). No Modrinth involved: on every 'upgrade' the most recently built
# matching JAR in that folder is copied into the download folder if it isn't
# there yet, or if it's a newer build than the copy that is. Filename
# patterns pick the right JARs when the folder holds more than one mod or
# variant; Gradle's -sources/-javadoc/-dev side artifacts are always ignored.
# ---------------------------------------------------------------------------

_OWN_DEST_LABEL    = "download folder"
_OWN_SKIP_SUFFIXES = ("-sources.jar", "-javadoc.jar", "-dev.jar", "-dev-shadow.jar")


def _own_find(config, name):
    name_l = name.lower()
    return next((e for e in config.get("own_mods", []) if e["name"].lower() == name_l), None)


def _own_patterns_label(entry):
    pats = entry.get("patterns") or []
    return f"  [patterns: {' '.join(pats)}]" if pats else ""


# "{mc}" in a build folder or pattern stands for the profile's Minecraft version.
OWN_MC = ""


def _own_use_version(config):
    global OWN_MC
    OWN_MC = config.get("mc_version", "")


def _own_fill(text):
    return text.replace("{mc}", OWN_MC)


def _own_candidates(entry):
    """(folder, version) pairs for an own mod's build folder, best first.
    "{mc}" is the profile's version, but a folder named 26.4.1 (26.4.2 ...)
    also counts for a 26.4 profile; the highest one comes first."""
    raw   = entry["dir"]
    exact = (Path(raw.replace("{mc}", OWN_MC)), OWN_MC)
    parts = list(Path(raw).parts)
    idx   = next((i for i, p in enumerate(parts) if p == "{mc}"), None)
    if idx is None or not OWN_MC:
        return [exact]
    before = [p.replace("{mc}", OWN_MC) for p in parts[:idx]]
    key    = lambda n: [int(x) for x in re.findall(r"\d+", n)]
    # a profile on 26.4.1 also takes 26.4 (not higher ones); one on 26.4 takes 26.4.x
    patch  = OWN_MC.count(".") >= 2
    base   = OWN_MC.rsplit(".", 1)[0] if patch else OWN_MC
    rx     = re.compile(rf"^{re.escape(base)}(\.\d+)*$")
    names  = {OWN_MC}
    try:
        parent = Path(*before) if before else Path(".")
        names.update(p.name for p in parent.iterdir() if p.is_dir() and rx.match(p.name)
                     and (not patch or key(p.name) <= key(OWN_MC)))
    except OSError:
        pass
    return [(Path(*before, v, *[p.replace("{mc}", v) for p in parts[idx + 1:]]), v)
            for v in sorted(names, key=key, reverse=True)]


def _own_dir(entry):
    """The build folder in use: the best existing candidate, else the plain one."""
    cands = _own_candidates(entry)
    return next((d for d, _ in cands if d.is_dir()), cands[0][0])


def _own_template(path, mc_version):
    """Turn folder names that equal the Minecraft version into {mc}."""
    if not mc_version:
        return str(path)
    return str(Path(*["{mc}" if part == mc_version else part for part in Path(path).parts]))


def _migrate_own_dirs(config):
    """Existing own mods: let a folder named after the current version follow it."""
    changed = False
    for e in config.get("own_mods", []):
        new = _own_template(e["dir"], config.get("mc_version", ""))
        if new != e["dir"]:
            e["dir"] = new
            changed = True
            print(f"Own mod '{e['name']}': its build folder now follows the Minecraft version ({new})")
    if changed:
        save_config(config)


def _own_newest(entry):
    """Most recently built matching JAR in the entry's build folder.
    Returns (Path, None), or (None, reason) if there's nothing to take."""
    d = _own_dir(entry)
    if not d.is_dir():
        return None, f"build folder not found: {d}"
    for d, ver in _own_candidates(entry):
        if not d.is_dir():
            continue
        pats    = list(dict.fromkeys(p.replace("{mc}", v) for p in entry.get("patterns") or [] for v in (ver, OWN_MC)))
        include = [p.lower() for p in pats if not p.startswith("!")] or ["*.jar"]
        exclude = [p[1:].lower() for p in pats if p.startswith("!")]
        found = []
        for p in d.iterdir():
            n = p.name.lower()
            if not p.is_file() or not n.endswith(".jar") or n.endswith(_OWN_SKIP_SUFFIXES):
                continue
            if not any(fnmatch.fnmatchcase(n, x) for x in include):
                continue
            if any(fnmatch.fnmatchcase(n, x) for x in exclude):
                continue
            found.append(p)
        if found:
            return max(found, key=lambda p: (p.stat().st_mtime, p.name)), None
    return None, f"no matching .jar in {_own_dir(entry)}"


def _own_check(entry, dest_dir):
    """Compare the newest build with the installed copy, without copying.
    Returns (newest, state, error) — state is 'ok', 'updated' (different
    file), 'rebuilt' (same filename, newer build), 'recopied' (same build,
    but the copy is missing) or 'error'."""
    newest, err = _own_newest(entry)
    if err:
        return None, "error", err
    mtime      = newest.stat().st_mtime
    cur        = entry.get("file")
    present    = bool(cur) and (Path(dest_dir) / cur).exists()
    same_build = (cur == newest.name and entry.get("source_mtime") is not None
                  and abs(mtime - entry["source_mtime"]) < 1)
    if same_build:
        return newest, ("ok" if present else "recopied"), None
    return newest, ("rebuilt" if cur == newest.name else "updated"), None


def _own_sync(entry, dest_dir):
    """Copy the newest build into dest_dir if needed. Returns (state, detail):
    detail is (old_file, new_file) for a copy, the filename for 'ok', or the
    error message."""
    newest, state, err = _own_check(entry, dest_dir)
    if state == "error":
        return state, err
    if state == "ok":
        return state, entry["file"]
    old = entry.get("file")
    if DRY_RUN:
        PLAN.append(("copy", newest.name))
        return state, (old, newest.name)
    try:
        Path(dest_dir).mkdir(parents=True, exist_ok=True)
        shutil.copy2(newest, Path(dest_dir) / newest.name)
    except OSError as e:
        return "error", f"copy failed: {e}"
    if old and old != newest.name:
        delete_file(dest_dir, old)
    entry["file"]         = newest.name
    entry["source_mtime"] = newest.stat().st_mtime
    return state, (old, newest.name)


def _upgrade_own_mods(entries, dest_dir):
    results = []
    for e in entries:
        _status(f"Checking build folder of {e['name']}...")
        state, detail = _own_sync(e, dest_dir)
        if state in ("updated", "rebuilt", "recopied"):
            _progress(f"  {'Would copy' if DRY_RUN else 'Copied'} {e['name']}  ({detail[1]})\n")
        results.append((e, state, detail))
    _status_clear()
    return results


def _print_own_summary(results):
    if not results:
        return
    print("\nOwn mods (copied from your build folders):")
    for e, state, detail in results:
        name = e["name"]
        if state == "updated":
            print(f"  {green('⬆')}  {name}: {detail[0] or '(nothing yet)'}  →  {detail[1]}")
        elif state == "rebuilt":
            print(f"  {green('⬆')}  {name}: {detail[1]} — rebuilt under the same filename, newer build copied")
        elif state == "recopied":
            print(f"  🔁  {name}: {detail[1]} was missing from the {_OWN_DEST_LABEL} — copied again (same build)")
        elif state == "error":
            kept = f" — kept the installed copy {e['file']}" if e.get("file") else ""
            print(f"  ✗  {name}: {detail}{kept}")
    ok = [e["name"] for e, state, _ in results if state == "ok"]
    if ok:
        print(f"  Up to date ({len(ok)}):  {', '.join(ok)}")


def _print_own_list(config, dest_dir):
    _own_use_version(config)
    own = config.get("own_mods", [])
    if not own:
        return
    print("=== Own mods (copied from your build folders on upgrade) ===")
    for e in own:
        newest, state, err = _own_check(e, dest_dir)
        if state == "error":
            # The folder itself is printed on the "from" line below — keep this short.
            short = "build folder not found" if not _own_dir(e).is_dir() else "no matching .jar in the build folder"
            note = "  " + yellow(f"⚠ {short}")
        elif state in ("updated", "rebuilt"):
            note = "  " + cyan(f"(newer build waiting: {newest.name} — run 'upgrade')")
        elif state == "recopied":
            note = "  " + yellow(f"(copy missing from the {_OWN_DEST_LABEL} — 'upgrade' copies it again)")
        else:
            note = ""
        print(f"  {e['name']}  —  {e.get('file') or '(not copied yet)'}{note}")
        print(f"      from {_own_dir(e)}{_own_patterns_label(e)}")
    print()


def _clear_own(config, entry):
    if entry.get("file") and delete_file(config.get("mods_dir", ""), entry["file"]):
        print(f"  Deleted own-mod copy: {entry['file']}")
    entry["file"] = None


def cmd_add_own(config, name, folder, patterns):
    _own_use_version(config)
    d = Path(folder).expanduser()
    try:
        d = d.resolve()
    except OSError:
        pass
    d = _own_template(d, OWN_MC)
    entry = _own_find(config, name)
    if entry:
        entry["dir"]      = str(d)
        entry["patterns"] = list(patterns)
        print(f"Updated own mod '{entry['name']}' — build folder: {d}{_own_patterns_label(entry)}")
    else:
        entry = {"name": name, "dir": str(d), "patterns": list(patterns), "file": None}
        config.setdefault("own_mods", []).append(entry)
        print(f"Registered own mod '{name}' — build folder: {d}{_own_patterns_label(entry)}")
    save_config(config)

    newest, err = _own_newest(entry)
    if err:
        print(f"Note: {err}. 'upgrade' reports this until the folder has a matching build.")
        return
    built = time.strftime("%Y-%m-%d %H:%M", time.localtime(newest.stat().st_mtime))
    print(f"Newest matching build right now: {newest.name} (built {built})")
    if _prompt_yn(f"Copy it into the {_OWN_DEST_LABEL} now?", default=True, indent=""):
        print()
        cmd_upgrade(config, entry["name"])


def cmd_remove_own(config, name):
    entry = _own_find(config, name)
    if not entry:
        print(f"No own mod named '{name}' found.")
        return
    if entry.get("file") and delete_file(config.get("mods_dir", ""), entry["file"]):
        print(f"Deleted the copy in the {_OWN_DEST_LABEL}: {entry['file']} (your build folder is untouched)")
    config["own_mods"].remove(entry)
    save_config(config)
    print(f"Removed own mod '{entry['name']}'.")


# ---------------------------------------------------------------------------
# Freeze / unfreeze (mods + datapacks)
# ---------------------------------------------------------------------------

_FREEZE_CATEGORIES = [("mods", "mods"), ("datapacks", "datapacks")]


def _find_entry(config, slug):
    for key, _ in _FREEZE_CATEGORIES:
        for e in config.get(key, []):
            if e["slug"] == slug:
                return e, key
    return None, None


def cmd_freeze(config, target):
    if target == "all":
        names = []
        for key, _ in _FREEZE_CATEGORIES:
            for e in config.get(key, []):
                e["frozen"] = True
                names.append(e.get("name", e["slug"]))
        save_config(config)
        print(f"Froze {len(names)} entr{'y' if len(names) == 1 else 'ies'}. They will be skipped during upgrade until unfrozen.")
        return

    entry, _ = _find_entry(config, target)
    if not entry:
        print(f"No managed mod/datapack with slug '{target}' found.")
        return
    entry["frozen"] = True
    save_config(config)
    print(f"Froze '{entry.get('name', target)}'. It will be skipped during upgrade until unfrozen.")


def cmd_unfreeze(config, target):
    if target == "all":
        count = 0
        for key, _ in _FREEZE_CATEGORIES:
            for e in config.get(key, []):
                if e.pop("frozen", None):
                    count += 1
        save_config(config)
        print(f"Unfroze {count} entr{'y' if count == 1 else 'ies'}. They will update on the next upgrade.")
        return

    entry, _ = _find_entry(config, target)
    if not entry:
        print(f"No managed mod/datapack with slug '{target}' found.")
        return
    if not entry.pop("frozen", None):
        print(f"'{entry.get('name', target)}' was not frozen.")
        return
    save_config(config)
    print(f"Unfroze '{entry.get('name', target)}'. It will update on the next upgrade.")


# ---------------------------------------------------------------------------
# Clear
# ---------------------------------------------------------------------------

def _clear_entry(entry, entries_dir):
    if entry.get("file"):
        if delete_file(entries_dir, entry["file"]):
            print(f"  Deleted: {entry['file']}")
    entry["file"]    = None
    entry["pending"] = True
    entry.pop("patched", None)


def cmd_clear(config, target):
    do_mods = target in ("all", "mods")
    do_dp   = target in ("all", "dp", "datapacks")

    if do_mods or do_dp:
        if do_mods:
            print("Mods (deleting files):")
            if not config.get("mods"):
                print("  (none)")
            for mod in config.get("mods", []):
                _condemn_before_clear(config, mod, "mods")
                _clear_entry(mod, config.get("mods_dir", ""))
            for own in config.get("own_mods", []):
                _clear_own(config, own)
        if do_dp:
            print("Datapacks (deleting files):")
            if not config.get("datapacks"):
                print("  (none)")
            for dp in config.get("datapacks", []):
                _condemn_before_clear(config, dp, "datapacks")
                _clear_entry(dp, config.get("mods_dir", ""))
        save_config(config)
        print("\nCleared. Run 'upgrade' to re-download non-frozen entries (own mods are copied again from their build folders).")
        return

    entry, key = _find_entry(config, target)
    if not entry:
        own = _own_find(config, target)
        if own:
            print(f"Clearing own mod '{own['name']}':")
            _clear_own(config, own)
            save_config(config)
            print("Done. 'upgrade' copies it again from its build folder.")
            return
        print(f"No managed mod/datapack with slug '{target}' found.")
        return
    dir_key = "mods_dir" if key == "mods" else "mods_dir"
    print(f"Clearing '{entry.get('name', target)}':")
    _condemn_before_clear(config, entry, key)
    _clear_entry(entry, config.get(dir_key, ""))
    save_config(config)
    if entry.get("frozen"):
        print("Note: this entry is frozen, so 'upgrade' will NOT re-download it. Unfreeze first.")
    print("Done.")


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

def _entry_status(entry):
    if entry.get("frozen"):     return "FROZEN"
    if entry.get("condemned"):
        return "CONDEMNED-TRIAL" if entry["condemned"].get("trial") else "CONDEMNED"
    if entry.get("patched"):    return "PATCHED"
    if entry.get("choose"):     return "CHOOSE"
    if entry.get("legacy_active"):
        ver = entry.get("legacy_active_version")
        return f"LEGACY:{ver}" if ver else "LEGACY"
    if entry.get("pending"):    return "PENDING"
    return "OK"


def _legacy_label(entry):
    if not entry.get("legacy_versions"):
        return ""
    return f"  [legacy fallback: {', '.join(entry['legacy_versions'])}]"


def cmd_list(config):
    print(f"Minecraft {config['mc_version']}  |  loader: {config['loader']}")
    print(f"Download dir:  {config.get('mods_dir', '(not set)')}")
    if config.get("global_legacy_versions"):
        print(f"Global legacy fallback (tried first, for everything): {', '.join(config['global_legacy_versions'])}")
    print()

    for label, entries_key, manual_key in [
        ("Mods",      "mods",      "manual_mods"),
        ("Datapacks", "datapacks", "manual_datapacks"),
    ]:
        entries = config.get(entries_key, [])
        print(f"=== {label} ===")
        if entries:
            for e in entries:
                status   = _entry_status(e)
                fileinfo = e.get("file") or "(no file)"
                name     = e.get("name", e["slug"])
                legacy   = _legacy_label(e)
                print(f"  [{status:8s}]  {name} ({e['slug']})  —  {fileinfo}{legacy}")
        else:
            print("  (none)")

        manual = config.get(manual_key, [])
        if manual:
            print(f"\n  Manual {label.lower()}:")
            for e in manual:
                print(f"    {_manual_label(e)}")
        print()

    _print_own_list(config, config.get("mods_dir", ""))

    frozen = []
    for key, _ in _FREEZE_CATEGORIES:
        frozen += [e.get("name", e["slug"]) for e in config.get(key, []) if e.get("frozen")]
    if frozen:
        print(f"❄  Frozen ({len(frozen)}): {', '.join(frozen)}")


def print_help():
    print(f"""
Mcmods_server.py — Minecraft server mod/datapack manager  (version {SCRIPT_VERSION}, {SCRIPT_VERSION_DATE})

Every command below is run as:  python Mcmods_server.py <profile> <command> [args...]
<profile> selects Mcmods_server_<profile>.json next to this script. The download
directory is a full path you type in at 'init' (not auto-derived from where this
script lives), so give each profile its own folder to keep servers isolated.
A profile is created the first time you run its 'init', and deleted simply by
deleting its Mcmods_server_<profile>.json file — there's no dedicated delete command.

Options (put them anywhere on the line):
  -p <name,name>                  Run the command on each of these profiles, in turn.
                                  Replaces the profile name: Mcmods_server.py -p survival,creative upgrade
  -pm                             The same for every profile.
  -wait                           For commands that upgrade: look everything up and
                                  show what would change, then ask before doing it.

Several names can be given at once to upgrade, remove*, freeze, unfreeze,
clear, choose, unchoose, legacy_off*, patch_on, patch_off
and uncondemn.

Commands that move or delete files check whether a server
is using the profile's folders, and then ask: [R] check again, [A] abort,
[I] ignore. An upgrade shows a preview first in that case.

Commands:
  init                            Interactive setup — creates the config file, then
                                  offers to 'scan' the folder and to add extra slugs
  scan                            Walk the download folder and register the files already
                                  in it, one prompt per file: a Modrinth slug makes it
                                  managed, Enter makes it a manual entry, 'skip' leaves it
                                  unmanaged. Managed entries are then asked mod-or-datapack
                                  (defaulting on .jar/.zip) and about freeze / choose /
                                  legacy. Already-registered files are left alone, so it's
                                  safe to re-run whenever you drop new files in by hand.
  upgrade [slug ...]              Download/update all mods and datapacks. With a slug,
                                  only that one mod/datapack is checked/upgraded (still
                                  respects its FROZEN/CHOOSE flags).
  set-version <version>           Change MC version and immediately run upgrade
  config <preset>                 Batch-add every slug from Presets/Servers/<preset>.json
                                  (matched case-insensitively). Then asks for any extra
                                  mods/datapacks to add by hand, and offers "Upgrade now?
                                  [Y/n]" (Enter = yes) once everything's been registered.
  list                            Show all entries (incl. FROZEN status)

  --- Mods ---
  add <slug> [slug2 ...]          Add one or more mods by Modrinth slug. After adding,
                                  you're asked "Upgrade now? [Y/n]" (Enter = yes).
  remove <slug>                   Remove a mod (also deletes the JAR)
  add-manual <filename> [name]    Register a manual JAR (never touched by upgrade). Name
                                  defaults to the filename; give it one to keep a stable
                                  handle across 'update-manual' file swaps.
  remove-manual <name|filename>   Unregister a manual mod (file is NOT deleted)
  update-manual <name|filename> <new_filename>
                                  Swap in a newer file you've already placed in the
                                  download folder by hand — deletes the old file, keeps
                                  the name.
  legacy_on <slug> <v1> [v2 ...]  Set legacy fallback version(s) for a mod, first = highest
                                  priority. Overridden by the global list if one is set.
  legacy_off <slug>               Clear legacy mode, delete legacy file, re-upgrade to current
  link <slug> <filename>          Attach a manually downloaded file to a managed mod
  choose <slug>                   Flag a mod for manual version selection on upgrade
  unchoose <slug>                 Remove the flag, resume auto-updating
  unchoose_all                    Remove the choose flag from every mod

  --- Own mods (JARs you build yourself) ---
  add_own <name> <build-folder> [pattern ...]
                                  {{mc}} in the folder or a pattern means the profile's
                                  Minecraft version (see README_OwnMods.md)
                                  Register a mod you build yourself. <build-folder> is where
                                  the finished JARs land (Gradle: <project>/build/libs).
                                  Every 'upgrade' copies the most recently built matching JAR
                                  into the download folder if it's new, and deletes the old
                                  copy. -sources/-javadoc/-dev JARs are always ignored.
                                  Patterns (quote them) narrow the choice: 'mymod-*.jar'
                                  includes, '!*_test*' excludes. Run it again with the same
                                  name to change the folder or patterns (e.g. after a MC
                                  version switch moved your build to another folder).
  remove_own <name>               Unregister it and delete its copy in the download folder
                                  (the build folder is never touched)
  upgrade <name>                  Copy just that own mod's newest build

  --- Datapacks ---
  add_dp <slug> [slug2 ...]       Add one or more datapacks by Modrinth slug
  remove_dp <slug>                Remove a datapack (also deletes the file)
  add_manual_dp <filename> [name] Register a manual datapack (never touched by upgrade)
  remove_manual_dp <name|filename>  Unregister a manual datapack (file is NOT deleted)
  update_manual_dp <name|filename> <new_filename>
                                  Swap in a newer file placed in the download folder
  legacy_on_dp <slug> <v1> [v2 ...]  Set legacy fallback version(s) for a datapack
  legacy_off_dp <slug>            Clear legacy mode, delete legacy file, re-upgrade to current
  link_dp <slug> <filename>       Attach a manually downloaded file to a managed datapack
  choose_dp <slug>                Flag a datapack for manual version selection on upgrade
  unchoose_dp <slug>              Remove the flag, resume auto-updating
  unchoose_all_dp                 Remove the choose flag from every datapack

  --- Global legacy fallback (mods + datapacks) ---
  legacy_on_global <v1> [v2 ...]  Set the profile-wide fallback list — tried before any
                                  per-entry legacy list, for every mod/datapack that's
                                  unavailable for the current MC version. Handy for e.g.
                                  probing known release-candidate tags right after a new
                                  MC version drops, without touching every entry by hand.
  legacy_off_global               Clear the global fallback list
  legacy_on_global_rc [version] [--pre]
                                  Ask Modrinth which release candidates of <version> (default:
                                  the profile's current one) exist and set them as the global
                                  list, highest RC first. --pre appends the pre-releases after
                                  them. If <version> isn't the profile's current version, only
                                  the list is set (no upgrade) — run 'set-version' next.

  --- Patch mode (your own band-aid file, mods + datapacks) ---
  link_patch <slug> <filename>    Like 'link', but also marks it PATCHED: while Modrinth has
                                  nothing for the current MC version, upgrade keeps this file
                                  (instead of deleting it / trying legacy). The first official
                                  release replaces it and clears the flag. Reported in the
                                  upgrade summary under 🩹.
  link_patch_dp <slug> <filename> Same for datapacks
  patch_on <slug>                 Mark the already-linked file as PATCHED (if you used plain
                                  'link' and forgot the patch variant)
  patch_off <slug>                Clear the PATCHED flag; file stays, next upgrade handles it
                                  normally

  --- Condemn (your own fix for a version with a bug, mods + datapacks) ---
  condemn <slug> <filename>       Use your fixed file instead of the installed version.
                                  The file must already be in the download folder. When a
                                  new version appears, upgrade asks: [I]nstall it,
                                  [C]ondemn it too, or [S]kip for now. Installing moves
                                  your file to quarantine (<download folder>_Quarantine);
                                  the next upgrade asks whether to delete it, which lifts
                                  the condemn.
  condemn <slug>                  The installed new version is bad too: delete it, bring
                                  your file back from quarantine and condemn that version
  uncondemn <slug>                Lift the condemn now (your file goes to quarantine)
                                  and download the current version

  --- Freeze / clear ---
  freeze <slug|all>               Pin: keep the current file, skip updating it
  unfreeze <slug|all>             Resume normal updating
  clear <slug|all|mods|dp>        Delete files (re-downloaded on next upgrade unless frozen)

  --- Manual version selection ---
  upgrade_chooseall               Re-show the version picker for all choose-flagged entries
  upgrade_masterchoose            Show the version picker for every entry

  help                            Show this help text

Notes:
  - 'upgrade' checks that each entry's file is actually in the download folder. If the
    recorded version is still current but the file is gone (deleted/moved by hand), it's
    re-fetched and listed as 🔁 Redownloaded — same version, not a new release.
  - 'scan' is how you adopt a folder that already had mods/datapacks in it before this
    script was involved. It never moves, renames or deletes anything — it only writes
    config entries pointing at the files that are already there, with 'file' set and
    'pending' cleared, so the next 'upgrade' replaces one only if Modrinth has a newer
    version. Slugs are validated against Modrinth as you type them (a typo re-prompts
    instead of being written to the config). Entering a slug that's already registered
    links the file to that entry instead of creating a duplicate. Since mods and
    datapacks share one folder here, each managed file is also asked mod-or-datapack;
    .jar defaults to mod, .zip to datapack.
  - 'config <preset>' reads Presets/Servers/<preset>.json (next to this script) and
    registers every slug listed under its "mods" / "datapacks" keys — same as running
    'add'/'add_dp' once per slug. The preset name is matched case-insensitively
    against filenames in that folder. It never re-registers an already-added slug.
    Afterwards it asks, once per category, for any extra mods/datapacks to add by
    hand (space-separated slugs, Enter to skip each), prints a summary of everything
    added/skipped, and offers "Upgrade now? [Y/n]" (Enter = yes) to download it all
    immediately. See Presets/Servers/README.md for the file format.
  - 'add'/'add_dp' both accept multiple slugs in one call (e.g. 'add lithium
    ferrite-core') — just separate them with spaces, the same way you'd pass any
    other multiple command-line arguments. Each command prints a summary of what
    was added/already-registered, then asks "Upgrade now? [Y/n]" (Enter = yes) if
    anything new was added.
  - 'upgrade <slug>' upgrades just that one mod/datapack — everything else in the
    profile is left untouched. Plain 'upgrade' (no slug) still does all of them.
  - Datapacks use the 'datapack' loader on Modrinth (independent of the mod loader).
  - Slugs are the last part of the Modrinth URL, e.g. 'terralith' or 'tectonic'.
  - Config file is Mcmods_server_<profile>.json next to this script, e.g.
    'survival' → Mcmods_server_survival.json.
""")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _available_profiles():
    names = []
    for p in SCRIPT_DIR.glob("Mcmods_server_*.json"):
        names.append(p.stem[len("Mcmods_server_"):])
    return sorted(names)


# Every recognized command — used to spot the common mistake of typing a
# command as the first argument and forgetting the profile in front of it.
_ALL_COMMANDS = {
    "init", "scan", "upgrade", "upgrade_chooseall", "upgrade_masterchoose", "set-version", "config", "list",
    "add", "remove", "add-manual", "remove-manual", "update-manual", "legacy_on", "legacy_off", "link",
    "choose", "unchoose", "unchoose_all", "add_own", "remove_own",
    "add_dp", "remove_dp", "add_manual_dp", "remove_manual_dp", "update_manual_dp", "legacy_on_dp", "legacy_off_dp", "link_dp",
    "choose_dp", "unchoose_dp", "unchoose_all_dp",
    "legacy_on_global", "legacy_off_global", "legacy_on_global_rc",
    "link_patch", "link_patch_dp", "patch_on", "patch_off", "condemn", "uncondemn",
    "freeze", "unfreeze", "clear",
    "help",
}


def _parse_flags(args):
    """Pull -wait, -p/--profiles and -pm out of the arguments.
    Returns (profiles or None, remaining arguments)."""
    global WAIT
    profiles, rest, i = None, [], 0
    while i < len(args):
        a = args[i].lower()
        if a in ("-wait", "--wait"):
            WAIT = True
        elif a in ("-pm", "--all-profiles"):
            profiles = _available_profiles()
        elif a in ("-p", "--profiles"):
            profiles = profiles or []
            while i + 1 < len(args) and args[i + 1] not in _ALL_COMMANDS and not args[i + 1].startswith("-"):
                i += 1
                profiles += [n for n in args[i].split(",") if n and n not in profiles]
        else:
            rest.append(args[i])
        i += 1
    return profiles, rest


# Commands that can end in an upgrade, so -wait means something for them.
_WAIT_CMDS = {"upgrade", "set-version", "legacy_on_global", "legacy_on_global_rc",
              "add", "add_rp", "add_sp", "add_dp", "config", "add_own"}


def main():
    global IGNORE_RUNNING

    profiles, args = _parse_flags(sys.argv[1:])

    if not args or args[0] in ("help", "--help", "-h"):
        print_help()
        return

    if profiles is None:
        if len(args) < 2:
            profile = args[0]
            if profile in _ALL_COMMANDS:
                print(f"'{profile}' looks like a command, but the profile name has to come first.")
                print(f"Usage: python Mcmods_server.py <profile> {profile} [args...]")
                print(f"Example: python Mcmods_server.py survival {profile}")
            else:
                print(f"Usage: python Mcmods_server.py {profile} <command> [args...]")
            print("Run 'python Mcmods_server.py help' for the full command list.")
            sys.exit(1)
        profiles, args = [args[0]], args[1:]
        named = True
    else:
        named = False

    cmd, rest = args[0], args[1:]
    if cmd in ("help", "--help", "-h"):
        print_help()
        return

    if WAIT and cmd not in _WAIT_CMDS:
        print(f"-wait only works with commands that upgrade, not with '{cmd}'.")
        sys.exit(1)
    if not named:
        available = _available_profiles()
        unknown = [p for p in profiles if p not in available]
        if unknown or not profiles:
            print(f"Unknown profile(s): {', '.join(unknown) or '(none given)'}")
            print(f"Available profiles: {', '.join(available) or '(none)'}")
            sys.exit(1)
        if cmd == "init":
            print("'init' creates one profile at a time: python Mcmods_server.py <profile> init")
            sys.exit(1)

    failed = False
    for profile in profiles:
        if len(profiles) > 1:
            print(bold(f"\n===== Profile: {profile} ====="))
        IGNORE_RUNNING = False
        try:
            _run_profile(profile, cmd, rest)
        except SystemExit as e:
            failed = failed or bool(e.code)
    if failed:
        sys.exit(1)


def _run_profile(profile, cmd, rest):
    global CONFIG_FILE

    CONFIG_FILE = SCRIPT_DIR / f"Mcmods_server_{profile}.json"

    if cmd == "init":
        cmd_init()
        return

    if not CONFIG_FILE.exists():
        print(f"No config found for profile '{profile}' (expected {CONFIG_FILE.name}).")
        available = _available_profiles()
        if available:
            print(f"Available profiles: {', '.join(available)}")
        print(f"Run 'python Mcmods_server.py {profile} init' to create it, or check for typos.")
        sys.exit(1)

    config = load_config()
    _migrate_manual_entries(config)
    _migrate_legacy_fields(config)
    _migrate_own_dirs(config)

    # These move or delete files straight away, so ask first if the game is running.
    if cmd in {"upgrade_chooseall", "upgrade_masterchoose", "remove", "remove_own", "update-manual", "legacy_off", "link", "link_patch", "clear", "condemn", "uncondemn", "remove_dp", "update_manual_dp", "legacy_off_dp", "link_dp", "link_patch_dp"} and not _guard(config):
        print("Aborted - nothing was changed.")
        return

    # These take several names at once; each one is handled in turn.
    multi = {
        "remove": cmd_remove,
        "remove-manual": cmd_remove_manual,
        "remove_own": cmd_remove_own,
        "legacy_off": cmd_legacy_off,
        "choose": cmd_choose,
        "unchoose": cmd_unchoose,
        "patch_on": cmd_patch_on,
        "patch_off": cmd_patch_off,
        "uncondemn": cmd_uncondemn,
        "freeze": cmd_freeze,
        "unfreeze": cmd_unfreeze,
        "clear": cmd_clear,
        "remove_dp": cmd_remove_dp,
        "remove_manual_dp": cmd_remove_manual_dp,
        "legacy_off_dp": cmd_legacy_off_dp,
        "choose_dp": cmd_choose_dp,
        "unchoose_dp": cmd_unchoose_dp,
    }
    if cmd in multi:
        if not rest:
            print(f"Usage: python Mcmods_server.py {profile} {cmd} <name> [name2 ...]")
            sys.exit(1)
        failed = False
        for item in rest:
            try:
                multi[cmd](config, item)
            except SystemExit as e:
                failed = failed or bool(e.code)
        if failed:
            sys.exit(1)

    elif cmd == "upgrade":
        cmd_upgrade(config, rest or None)
    elif cmd == "upgrade_chooseall":
        cmd_upgrade_chooseall(config)
    elif cmd == "upgrade_masterchoose":
        cmd_upgrade_masterchoose(config)
    elif cmd == "set-version":
        if len(rest) < 1: print(f"Usage: python Mcmods_server.py {profile} set-version <version>"); sys.exit(1)
        cmd_set_version(config, rest[0])
    elif cmd == "config":
        if len(rest) < 1: print(f"Usage: python Mcmods_server.py {profile} config <preset>"); sys.exit(1)
        cmd_config(config, rest[0])
    elif cmd == "list":
        cmd_list(config)
    elif cmd == "scan":
        cmd_scan(config)

    # Mods
    elif cmd == "add":
        if len(rest) < 1: print(f"Usage: python Mcmods_server.py {profile} add <slug> [slug2 ...]"); sys.exit(1)
        cmd_add(config, rest)
    elif cmd == "add-manual":
        if len(rest) < 1: print(f"Usage: python Mcmods_server.py {profile} add-manual <filename> [name]"); sys.exit(1)
        cmd_add_manual(config, rest[0], rest[1] if len(rest) > 1 else None)
    elif cmd == "update-manual":
        if len(rest) < 2: print(f"Usage: python Mcmods_server.py {profile} update-manual <name|filename> <new_filename>"); sys.exit(1)
        cmd_update_manual(config, rest[0], rest[1])
    elif cmd == "legacy_on":
        if len(rest) < 2: print(f"Usage: python Mcmods_server.py {profile} legacy_on <slug> <version1> [version2 ...]"); sys.exit(1)
        cmd_legacy_on(config, rest[0], rest[1:])
    elif cmd == "legacy_on_global":
        if len(rest) < 1: print(f"Usage: python Mcmods_server.py {profile} legacy_on_global <version1> [version2 ...]"); sys.exit(1)
        cmd_legacy_on_global(config, rest)
    elif cmd == "legacy_off_global":
        cmd_legacy_off_global(config)
    elif cmd == "legacy_on_global_rc":
        cmd_legacy_on_global_rc(config, rest)
    elif cmd == "link":
        if len(rest) < 2: print(f"Usage: python Mcmods_server.py {profile} link <slug> <filename>"); sys.exit(1)
        cmd_link(config, rest[0], rest[1])
    elif cmd in ("link_patch", "link_patch_dp"):
        if len(rest) < 2: print(f"Usage: python Mcmods_server.py {profile} {cmd} <slug> <filename>"); sys.exit(1)
        (cmd_link if cmd == "link_patch" else cmd_link_dp)(config, rest[0], rest[1], patch=True)
    elif cmd == "condemn":
        if not rest or len(rest) > 2:
            print(f"Usage: python Mcmods_server.py {profile} condemn <slug> [filename]")
            sys.exit(1)
        cmd_condemn(config, rest[0], rest[1] if len(rest) > 1 else None)
    elif cmd == "unchoose_all":
        cmd_unchoose_all(config)
    elif cmd == "add_own":
        if len(rest) < 2: print(f"Usage: python Mcmods_server.py {profile} add_own <name> <build-folder> [pattern ...]"); sys.exit(1)
        cmd_add_own(config, rest[0], rest[1], rest[2:])

    # Datapacks
    elif cmd == "add_dp":
        if len(rest) < 1: print(f"Usage: python Mcmods_server.py {profile} add_dp <slug> [slug2 ...]"); sys.exit(1)
        cmd_add_dp(config, rest)
    elif cmd == "add_manual_dp":
        if len(rest) < 1: print(f"Usage: python Mcmods_server.py {profile} add_manual_dp <filename> [name]"); sys.exit(1)
        cmd_add_manual_dp(config, rest[0], rest[1] if len(rest) > 1 else None)
    elif cmd == "update_manual_dp":
        if len(rest) < 2: print(f"Usage: python Mcmods_server.py {profile} update_manual_dp <name|filename> <new_filename>"); sys.exit(1)
        cmd_update_manual_dp(config, rest[0], rest[1])
    elif cmd == "legacy_on_dp":
        if len(rest) < 2: print(f"Usage: python Mcmods_server.py {profile} legacy_on_dp <slug> <version1> [version2 ...]"); sys.exit(1)
        cmd_legacy_on_dp(config, rest[0], rest[1:])
    elif cmd == "link_dp":
        if len(rest) < 2: print(f"Usage: python Mcmods_server.py {profile} link_dp <slug> <filename>"); sys.exit(1)
        cmd_link_dp(config, rest[0], rest[1])
    elif cmd == "unchoose_all_dp":
        cmd_unchoose_all_dp(config)

    # Freeze / clear

    else:
        print(f"Unknown command: '{cmd}'")
        print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
