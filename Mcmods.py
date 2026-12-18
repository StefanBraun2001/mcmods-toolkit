# Written by Claude Opus 4.8 / Claude Sonnet 5
#!/usr/bin/env python3
"""
Mcmods.py - Minecraft mod/resourcepack/shaderpack manager (Modrinth + manual)

Version: 1.13.1 (2026-12-18)

Single script for every game profile (Main, Side, a test install, ...). The
profile is now the first CLI argument instead of being baked into the
filename — this replaced what used to be separate Mcmods_<profile>.py copies
(Mcmods_templatev2.py, Mcmods_main.py, Mcmods_side.py, Mcmods_meiktest.py).
Each profile's config is still just Mcmods_<profile>.json next to this
script, so existing config files keep working unchanged.

Features:
  - scan: adopt an install that already had mods/packs in it. Walks the managed
    folders and asks, per file, for a Modrinth slug (managed + auto-updated),
    Enter (manual entry, tracked but never touched) or 'skip'. Managed entries
    are then asked about freeze / choose / legacy, all defaulting to no. Slugs
    are validated against Modrinth as you type. Nothing on disk is moved,
    renamed or deleted — scan only writes config entries. Offered during 'init'
    and available standalone afterwards.
  - freeze / unfreeze: keep a mod/pack at its current file and skip updating it.
    Frozen entries are listed (with a warning) in the upgrade summary.
  - clear: delete mod files and quarantine resource/shader packs (incl. the shader
    .txt config) into a dedicated quarantine folder. Works on one entry or on all.
  - quarantine folder location is asked during init. If a file of the same name
    already exists there, the incoming dupe is moved into a Dupes_HH_mm_ss subfolder.
  - link / link_rp / link_sp: attach a manually downloaded file to a managed entry
    (e.g. so you can freeze it) without registering a separate "manual" item.
  - update-manual / update_manual_rp / update_manual_sp / update_manual_dp: swap a
    newer file (already placed in the managed folder by hand) into an existing
    manual entry — deletes the old file, keeps the entry's name. Manual entries
    now carry a "name" independent of the filename (older bare-filename configs
    are migrated automatically) so the entry survives the file being renamed by
    a version bump. add-manual and friends take an optional [name] argument.
  - unload / load: temporarily move a mod/pack's file into the depot folder
    without losing it from the config. Unloaded entries are still
    upgraded/frozen/chosen normally (the file just lives in the depot instead of
    the active folder) and are flagged with a warning in the upgrade summary.
    'load' moves the file back but does NOT check for updates.
  - shelf / unshelf: park a whole install you won't use for a while but whose
    config you want to keep (typically to bring it back on a newer Minecraft
    version). 'shelf' loads every unloaded entry back out of the depot, then
    offers to run 'clear all' so the install's folders are left empty, then
    sets the flag. The config itself is kept in full. While shelved, 'upgrade'
    is blocked outright with an error; every other command warns and requires
    explicit confirmation before it runs.
  - add_dp / remove_dp / etc.: datapacks, tracked and auto-updated from
    Modrinth like everything else, but since a datapack belongs to a world
    (not an install), its file is kept in the depot's "Datapacks" subfolder
    instead of any live game folder — you copy it into a world yourself.
    Updated datapacks get a loud 🔔 callout in the upgrade summary so you
    notice there's something new to copy over.
  - The depot folder is now split into a "Shelf" subfolder (unloaded mod/pack
    files) and a "Datapacks" subfolder (datapack depot copies). Older loose
    files sitting directly in the depot root are swept into Shelf
    automatically the next time the script runs.
  - config: batch-add every mod/resourcepack/shaderpack/datapack slug listed
    in a preset file (Presets/Clients/<preset>.json next to this script,
    matched case-insensitively), then offers to add extra mods by hand and
    to run 'upgrade' immediately. add/add_rp/add_sp/add_dp all accept
    multiple space-separated slugs in one call, too.
  - legacy_on and friends now take one or more MC versions (space-separated),
    tried in order until one has a release — first entry = highest priority.
    There's also a profile-wide legacy_on_global/legacy_off_global list that
    applies to every mod/pack and takes priority over any per-entry list —
    handy for e.g. probing known release-candidate tags right when a new MC
    version drops, before the "real" tagged release shows up on Modrinth,
    without configuring every entry by hand. Older single-version configs are
    migrated automatically. Modrinth API calls are now throttled (a flat
    minimum delay plus a rolling per-minute cap) since legacy fallback can
    mean several extra lookups per entry.
  - add_own / remove_own: mods you build yourself. Register a name plus the
    project's build folder (e.g. build/libs); every 'upgrade' copies the most
    recently built matching JAR from there into the mods folder if it's new.
  - condemn / uncondemn: your own fix for a version with a bug. The file is
    used instead of that version; upgrade asks before installing anything
    newer (install / condemn too / skip), quarantines your file on install
    and asks the next time whether to delete it.

Usage:
  python Mcmods.py <profile> init
  python Mcmods.py <profile> scan                  # adopt files already in the folders
  python Mcmods.py <profile> upgrade [slug ...]    # omit slugs to upgrade everything
  python Mcmods.py -p main,side upgrade -wait   # several profiles; preview, then ask
  python Mcmods.py <profile> set-version <version>
  python Mcmods.py <profile> config <preset>        # batch-add every slug from a preset file

  python Mcmods.py <profile> add <slug> [slug2 ...]  # mods
  python Mcmods.py <profile> remove <slug>
  python Mcmods.py <profile> add-manual <filename> [name]
  python Mcmods.py <profile> remove-manual <name|filename>
  python Mcmods.py <profile> update-manual <name|filename> <new_filename>
  python Mcmods.py <profile> legacy_on <slug> <version1> [version2 ...]
  python Mcmods.py <profile> legacy_off <slug>
  python Mcmods.py <profile> link <slug> <filename>

  python Mcmods.py <profile> condemn <slug> <filename>  # your fixed file instead of a buggy version
  python Mcmods.py <profile> condemn <slug>             # the version on trial is bad too: back to your file
  python Mcmods.py <profile> uncondemn <slug>

  python Mcmods.py <profile> add_own <name> <build-folder> [pattern ...]  # your own builds
  python Mcmods.py <profile> remove_own <name>

  python Mcmods.py <profile> add_rp <slug> [slug2 ...]  # resource packs
  python Mcmods.py <profile> remove_rp <slug>
  python Mcmods.py <profile> add_manual_rp <filename> [name]
  python Mcmods.py <profile> remove_manual_rp <name|filename>
  python Mcmods.py <profile> update_manual_rp <name|filename> <new_filename>
  python Mcmods.py <profile> legacy_on_rp <slug> <version1> [version2 ...]
  python Mcmods.py <profile> legacy_off_rp <slug>
  python Mcmods.py <profile> link_rp <slug> <filename>

  python Mcmods.py <profile> add_sp <slug> [slug2 ...]  # shader packs
  python Mcmods.py <profile> remove_sp <slug>
  python Mcmods.py <profile> add_manual_sp <filename> [name]
  python Mcmods.py <profile> remove_manual_sp <name|filename>
  python Mcmods.py <profile> update_manual_sp <name|filename> <new_filename>
  python Mcmods.py <profile> legacy_on_sp <slug> <version1> [version2 ...]
  python Mcmods.py <profile> legacy_off_sp <slug>
  python Mcmods.py <profile> link_sp <slug> <filename>

  python Mcmods.py <profile> add_dp <slug> [slug2 ...]  # datapacks (kept in depot/Datapacks)
  python Mcmods.py <profile> remove_dp <slug>
  python Mcmods.py <profile> add_manual_dp <filename> [name]
  python Mcmods.py <profile> remove_manual_dp <name|filename>
  python Mcmods.py <profile> update_manual_dp <name|filename> <new_filename>
  python Mcmods.py <profile> legacy_on_dp <slug> <version1> [version2 ...]
  python Mcmods.py <profile> legacy_off_dp <slug>
  python Mcmods.py <profile> link_dp <slug> <filename>

  python Mcmods.py <profile> legacy_on_global <version1> [version2 ...]  # applies to everything, priority over per-entry lists
  python Mcmods.py <profile> legacy_off_global
  python Mcmods.py <profile> legacy_on_global_rc [version] [--pre]  # fill the global list with Modrinth's known RCs

  python Mcmods.py <profile> freeze <slug|all>      # pin (keep file, skip updates)
  python Mcmods.py <profile> unfreeze <slug|all>
  python Mcmods.py <profile> unload <slug|all>      # move file to depot
  python Mcmods.py <profile> load <slug|all>        # move file back, no update check
  python Mcmods.py <profile> clear <slug|all|mods|rp|sp|dp>  # delete mods / quarantine packs

  python Mcmods.py <profile> shelf                  # block upgrades, warn on everything else
  python Mcmods.py <profile> unshelf

  python Mcmods.py <profile> choose <slug>          # manual version selection on upgrade
  python Mcmods.py <profile> unchoose <slug>
  python Mcmods.py <profile> upgrade_chooseall      # re-prompt all choose-flagged mods

  python Mcmods.py <profile> list

  python Mcmods.py help                             # this text (no profile needed)

A profile is deleted simply by deleting its Mcmods_<profile>.json file — there
is no dedicated 'delete profile' command.
"""

import json
import os
import subprocess
import sys
import shutil
import fnmatch
import re
import time
import collections
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime
from pathlib import Path

# Windows consoles often default to a legacy codepage (e.g. cp1252) that can't
# encode the icons used below (📦 ❄ ✎ etc.) — reconfigure to UTF-8 so printing
# them degrades gracefully instead of crashing with UnicodeEncodeError.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_VERSION      = "1.13.1"
SCRIPT_VERSION_DATE = "2026-12-18"
SCRIPT_DIR          = Path(__file__).parent

CONFIG_FILE = None  # set in main() once the profile is known
MODRINTH_API = "https://api.modrinth.com/v2"
USER_AGENT = "mcmods-script/2.0"

# ANSI color helpers — gracefully disabled if the terminal doesn't support them.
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
            # Enable VIRTUAL_TERMINAL_PROCESSING (0x0004)
            kernel.SetConsoleMode(kernel.GetStdHandle(-11), 7)
            return True
        except Exception:
            return False
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()

_COLOR = _supports_color()

def green(s):   return f"{_GREEN}{s}{_RESET}"  if _COLOR else s
def yellow(s):  return f"{_YELLOW}{s}{_RESET}" if _COLOR else s
def cyan(s):    return f"{_CYAN}{s}{_RESET}"   if _COLOR else s
def bold(s):    return f"{_BOLD}{s}{_RESET}"   if _COLOR else s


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
# Modrinth API (stdlib only — no requests dependency)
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
    """
    Returns (list of version dicts newest-first, None) on success,
            (None, "not_available") if nothing found,
            (None, "error: ...") on failure.
    """
    try:
        params = {
            "game_versions": json.dumps([mc_version]),
            "loaders": json.dumps([loader]),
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
    """
    Returns (version_info dict, None) on success,
            (None, "not_available") if no release exists for this version,
            (None, "error: ...") on network/API failure.
    """
    versions, error = get_all_versions(slug, mc_version, loader)
    if error:
        return None, error
    return versions[0], None


def get_project_name(slug):
    try:
        data = modrinth_get(f"/project/{slug}")
        return data.get("title", slug)
    except Exception:
        return slug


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

def _java_processes():
    """(name, command line) of running Java processes, or None if unreadable."""
    try:
        if sys.platform == "win32":
            ps = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
                  "Get-CimInstance Win32_Process -Filter \"Name='java.exe' or Name='javaw.exe'\" | "
                  "ForEach-Object { $_.Name + '|' + $_.CommandLine }")
            out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                                 capture_output=True, timeout=30, check=True).stdout
            return [tuple(l.split("|", 1)) for l in out.decode("utf-8", "replace").splitlines() if "|" in l]
        out = subprocess.run(["ps", "-axww", "-o", "command="],
                             capture_output=True, timeout=30, check=True).stdout
        return [("java", l) for l in out.decode("utf-8", "replace").splitlines() if "java" in l]
    except (OSError, subprocess.SubprocessError):
        return None


def _norm(path):
    return os.path.normcase(os.path.realpath(path)).rstrip(os.sep)


def _running_reason(config):
    """Why files shouldn't be touched right now (a message), or None."""
    if IGNORE_RUNNING:
        return None
    procs = _java_processes()
    if procs is None:
        print("(Couldn't check whether Minecraft is running.)")
        return None
    dirs = [_norm(config[k]) for k in ("mods_dir", "resourcepacks_dir", "shaderpacks_dir") if config.get(k)]
    for name, cmdline in procs:
        if not cmdline.strip():
            # javaw is the windowed Java that games use; its command line is hidden.
            if name.lower() == "javaw.exe":
                return "A Java program is running and its details can't be read - it may be Minecraft."
            continue
        if not re.search(r"net\.minecraft\.client\.main\.Main|KnotClient|--gameDir|--accessToken|prismlauncher|multimc",
                         cmdline, re.IGNORECASE):
            continue
        if re.search(r"fabric\.development=true|devlaunchinjector", cmdline):
            continue  # a mod development instance with its own run folder
        m = re.search(r'--gameDir\s+(?:"([^"]+)"|(.*?)(?=\s+--|\s*$))', cmdline)
        if not m:
            return "Minecraft is running and its game folder can't be determined."
        game = _norm(m.group(1) or m.group(2))
        if any(d == game or d.startswith(game + os.sep) for d in dirs):
            return f"Minecraft is running with this profile's folder: {m.group(1) or m.group(2)}"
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


def rename_shader_config(shaders_dir, old_filename, new_filename):
    """Rename the .txt config sidecar when a shaderpack file is replaced."""
    if DRY_RUN or not old_filename or old_filename == new_filename:
        return
    old_cfg = Path(shaders_dir) / (old_filename + ".txt")
    new_cfg = Path(shaders_dir) / (new_filename + ".txt")
    if old_cfg.exists():
        old_cfg.rename(new_cfg)
        print(f"    Config renamed: {old_cfg.name}  →  {new_cfg.name}")


def get_quarantine_dir(config):
    qdir = config.get("quarantine_dir", "")
    if not qdir:
        print("No quarantine directory configured.")
        print("Re-run 'init' or add a \"quarantine_dir\" path to the config file.")
        sys.exit(1)
    return qdir


def get_depot_dir(config):
    ddir = config.get("depot_dir", "")
    if not ddir:
        print("No depot directory configured.")
        print("Re-run 'init' or add a \"depot_dir\" path to the config file.")
        sys.exit(1)
    return ddir


def get_shelf_dir(config):
    """Where unloaded mod/pack files actually live: depot_dir/Shelf."""
    return str(Path(get_depot_dir(config)) / "Shelf")


def get_datapack_depot_dir(config):
    """Where datapack files live: depot_dir/Datapacks. Datapacks are per-world,
    so unlike mods/rp/sp there is no live game folder to keep them in — the
    depot copy IS the managed copy; you copy it into a world by hand."""
    return str(Path(get_depot_dir(config)) / "Datapacks")


def migrate_depot_layout(config):
    """
    Older configs kept unloaded files directly in depot_dir. Make sure the
    Shelf/Datapacks subfolders exist and sweep any loose files left over
    from that flat layout into Shelf, so upgrading this script doesn't
    strand anything.
    """
    ddir = config.get("depot_dir", "")
    if not ddir:
        return
    depot = Path(ddir)
    shelf = depot / "Shelf"
    datapacks = depot / "Datapacks"
    shelf.mkdir(parents=True, exist_ok=True)
    datapacks.mkdir(parents=True, exist_ok=True)
    if not depot.exists():
        return
    for item in depot.iterdir():
        if item.is_file():
            dest = shelf / item.name
            if not dest.exists():
                shutil.move(str(item), str(dest))


def quarantine_file(quarantine_dir, src_path):
    """
    Move src_path into the quarantine folder. If a file of the same name already
    exists there, the incoming dupe is moved into a Dupes_HH_mm_ss subfolder so the
    existing file is left untouched. Returns the destination Path, or None.
    """
    src = Path(src_path)
    if not src.exists():
        return None
    qdir = Path(quarantine_dir)
    qdir.mkdir(parents=True, exist_ok=True)

    dest = qdir / src.name
    if dest.exists():
        sub = qdir / datetime.now().strftime("Dupes_%H_%M_%S")
        sub.mkdir(parents=True, exist_ok=True)
        dest = sub / src.name
        # Guard against a clash inside the subfolder too (very unlikely).
        if dest.exists():
            dest = sub / f"{src.stem}_{datetime.now().strftime('%f')}{src.suffix}"

    shutil.move(str(src), str(dest))
    return dest


def move_managed_file(filename, src_dir, dest_dir):
    """
    Move filename from src_dir to dest_dir, keeping the same name.
    Returns (dest_path, None) on success, (None, "missing") if the source
    file doesn't exist, or (None, "conflict") if dest_dir already has a
    file of that name (never silently overwritten).
    """
    src = Path(src_dir) / filename
    if not src.exists():
        return None, "missing"
    dest_path = Path(dest_dir)
    dest_path.mkdir(parents=True, exist_ok=True)
    dest = dest_path / filename
    if dest.exists():
        return None, "conflict"
    shutil.move(str(src), str(dest))
    return dest, None


def entry_dir(config, entry, dir_key):
    """
    Where an entry's file actually lives right now. Datapacks always live in
    the depot's Datapacks subfolder (there's no live game folder for them —
    they're per-world). Everything else lives in the depot's Shelf subfolder
    if unloaded, otherwise in its normal category directory.
    """
    if dir_key == "datapacks_dir":
        return get_datapack_depot_dir(config)
    if entry.get("unloaded"):
        return get_shelf_dir(config)
    return config.get(dir_key, "")


# ---------------------------------------------------------------------------
# Manual entries — filenames with no Modrinth project behind them, so there's
# no version to check. Each one has a "name" (a stable label, independent of
# the actual filename) so 'update-manual' can swap in a newer file — which
# usually has a different name (version number bump) — without losing track
# of the entry. Older configs stored these as bare filename strings; migrated
# to {"name", "file"} dicts on load (see _migrate_manual_entries).
# ---------------------------------------------------------------------------

def _manual_dir(config, dir_key):
    """Datapacks have no live game folder — their manual copies live in the
    depot's Datapacks subfolder, like managed ones."""
    return get_datapack_depot_dir(config) if dir_key is None else config.get(dir_key, "")


def _migrate_manual_entries(config):
    for key in ("manual_mods", "manual_resourcepacks", "manual_shaderpacks", "manual_datapacks"):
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


def _manual_add(config, manual_key, dir_key, filename, name, label):
    lst = config.setdefault(manual_key, [])
    name = name or filename
    if any(e["name"] == name for e in lst):
        print(f"'{name}' is already used as a manual {label} entry's name — pick a different one.")
        return
    if any(e["file"] == filename for e in lst):
        print(f"'{filename}' is already registered as a manual {label}.")
        return
    directory = _manual_dir(config, dir_key)
    if directory and not (Path(directory) / filename).exists():
        print(f"Note: '{filename}' not found in the {label} directory yet.")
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


def _manual_update(config, manual_key, dir_key, identifier, new_filename, label, is_shader=False):
    """Swap in a newer file you've already downloaded/copied into the managed
    directory by hand — keeps the entry's name, replaces the old file."""
    entry = _manual_find(config, manual_key, identifier)
    if not entry:
        print(f"'{identifier}' is not registered as a manual {label}.")
        return
    directory = _manual_dir(config, dir_key)
    if not (Path(directory) / new_filename).exists():
        print(f"'{new_filename}' was not found in {directory}.")
        print("Copy the new file there first, then run this command again.")
        return
    old_filename = entry.get("file")
    if old_filename and old_filename != new_filename:
        if is_shader:
            rename_shader_config(directory, old_filename, new_filename)
        if (Path(directory) / old_filename).exists():
            delete_file(directory, old_filename)
            print(f"Deleted old file: {old_filename}")
    entry["file"] = new_filename
    save_config(config)
    print(f"Updated manual {label} '{entry['name']}': {old_filename}  →  {new_filename}")


# ---------------------------------------------------------------------------
# Legacy fallback — shared by mods and all three pack categories. An entry can
# list several fallback MC versions (first = highest priority); there's also
# a profile-wide global_legacy_versions list that applies to every entry and
# takes priority over any entry's own list, useful for e.g. probing a new MC
# version's release-candidate tags (some mods publish RC-tagged builds on
# Modrinth that work fine on day one of the real release, before the "real"
# tagged version shows up) without having to configure every entry by hand.
# Older configs stored a single legacy_version string per entry; migrated to
# a legacy_versions list on load (see _migrate_legacy_fields).
# ---------------------------------------------------------------------------

def _migrate_legacy_fields(config):
    for key in ("mods", "resourcepacks", "shaderpacks", "datapacks"):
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


def _try_legacy_fallback(entry, entry_path_dir, candidates, loader, name, slug, is_shader=False,
                         keep_file=False):
    """
    Try each candidate MC version in order until one has a downloadable
    release, downloading and flagging the entry legacy_active on success.
    Mutates `entry` in place; caller saves the config. Returns
    (active: bool, chosen_version_or_None, errors: [(name, msg), ...]).
    If nothing works, any existing file is deleted and the entry is marked
    pending — same fail-safe as before, just generalized across candidates.
    keep_file=True (resource/shader/datapacks): an existing file is kept and
    the entry marked outdated instead, as without any legacy list.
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

            if is_shader and old_filename and old_filename != new_filename:
                rename_shader_config(entry_path_dir, old_filename, new_filename)

            entry["file"]                  = new_filename
            entry["pending"]               = False
            entry["legacy_active"]         = True
            entry["legacy_active_version"] = candidate
            return True, candidate, errors
        except Exception as e:
            print("  FAILED")
            errors.append((name, str(e)))
            continue

    # Nothing worked — same fail-safe mods/packs already had for a single
    # legacy version: don't strand a stale file, delete it and mark pending
    # so the next 'upgrade' retries the current version from scratch.
    # Packs usually still work on newer versions, so they keep their file.
    if keep_file and entry.get("file") and (Path(entry_path_dir) / entry["file"]).exists():
        entry["outdated"]      = True
        entry["legacy_active"] = False
        entry.pop("legacy_active_version", None)
        return False, None, errors
    if entry.get("file"):
        delete_file(entry_path_dir, entry["file"])
        entry["file"] = None
    entry["pending"]       = True
    entry["legacy_active"] = False
    entry.pop("legacy_active_version", None)
    return False, None, errors


# ---------------------------------------------------------------------------
# Generic upgrade logic for resource packs and shader packs
# ---------------------------------------------------------------------------

def upgrade_pack_category(config, category_key, dir_key, loader, keep_outdated=True, only_slug=None,
                          condemned=None):
    """
    Upgrade one category of packs (resourcepacks, shaderpacks, or datapacks).
    keep_outdated=True: if no new version found and no legacy fallback is set,
    keep file and mark OUTDATED.
    only_slug: if given, only that single pack is processed.
    Returns (updated, ok, outdated, errors, frozen, unloaded, redownloaded, legacy)
    name lists. 'redownloaded' entries are NOT a new version — the recorded
    version was still current, but its file had gone missing (moved/deleted by
    hand), so it was silently re-fetched. Kept separate from 'updated' so
    callers don't mistake a fail-safe re-fetch for an actual new release.
    'legacy' is a list of (name, chosen_legacy_version) tuples: if the pack
    isn't available for the current MC version but has legacy candidates
    configured (per-entry and/or the profile-wide global list — see
    _legacy_candidates), the first one that has a release is fetched instead
    and the entry is flagged legacy_active until a current release reappears.
    'patched' is a list of (name, "kept"|"missing"|"replaced", filename) for
    entries carrying a self-supplied band-aid file (see cmd_patch_on).
    """
    mc_version = config["mc_version"]
    dirty      = False

    updated      = []
    ok           = []
    outdated     = []
    errors       = []
    frozen       = []
    unloaded     = []
    redownloaded = []
    legacy       = []   # (name, chosen_legacy_version)
    patched      = []   # (name, state, filename)

    packs = config.get(category_key, [])
    if only_slug is not None:
        packs = [p for p in packs if p["slug"] in only_slug]

    for pack in packs:
        slug       = pack["slug"]
        name       = pack.get("name", slug)
        candidates = _legacy_candidates(config, pack)
        is_shader  = (category_key == "shaderpacks")
        packs_dir  = entry_dir(config, pack, dir_key)

        if pack.get("unloaded"):
            unloaded.append(name)

        if pack.get("frozen"):
            frozen.append(name)
            continue

        _status(f"Checking {name} on Modrinth...")
        if pack.get("condemned"):
            versions, error = get_all_versions(slug, mc_version, loader)
            state, text = _upgrade_condemned(config, pack, category_key, versions, error)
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
        version_info, error = get_latest_version(slug, mc_version, loader)

        if error == "not_available" or (error and "not_available" in error):
            if pack.get("patched"):
                patched.append((name, _patch_state(pack, packs_dir), pack.get("file")))
            elif candidates:
                active, chosen, legacy_errors = _try_legacy_fallback(
                    pack, packs_dir, candidates, loader, name, slug, is_shader=is_shader,
                    keep_file=keep_outdated
                )
                dirty = True
                errors.extend(legacy_errors)
                if active:
                    legacy.append((name, chosen))
                else:
                    outdated.append(name)
            elif keep_outdated:
                pack["outdated"] = True
                dirty = True
                outdated.append(name)
            else:
                if pack.get("file"):
                    delete_file(packs_dir, pack["file"])
                    pack["file"] = None
                    dirty = True
                pack["pending"] = True
                dirty = True
                outdated.append(name)

        elif error:
            errors.append((name, error))

        else:
            files   = version_info.get("files", [])
            primary = next((f for f in files if f.get("primary")), files[0] if files else None)

            if not primary:
                errors.append((name, "no downloadable file in API response"))
                continue

            new_filename = primary["filename"]

            file_present = pack.get("file") and (Path(packs_dir) / pack["file"]).exists()
            was_patched  = bool(pack.get("patched"))
            if (file_present and pack.get("file") == new_filename and not pack.get("pending")
                    and not pack.get("outdated") and not pack.get("legacy_active") and not was_patched):
                ok.append(name)
                continue

            same_version_missing = (
                pack.get("file") == new_filename and not file_present
                and not pack.get("pending") and not pack.get("outdated")
                and not pack.get("legacy_active") and not was_patched
            )

            old_filename = pack.get("file")

            if old_filename and old_filename != new_filename:
                delete_file(packs_dir, old_filename)

            dest = Path(packs_dir) / new_filename
            _progress(f"  {_dl_verb()} {name}  ({new_filename}) ...")
            try:
                download_file(primary["url"], dest)
                print(_dl_ok())

                if is_shader and old_filename and old_filename != new_filename:
                    rename_shader_config(packs_dir, old_filename, new_filename)
                if pack.get("legacy_active"):
                    print(f"    Legacy mode cleared — now on current version.")
                if was_patched:
                    print(f"    Patch cleared — official release installed.")
                    patched.append((name, "replaced", old_filename))

                pack["file"]     = new_filename
                pack["pending"]  = False
                pack["outdated"] = False
                pack.pop("legacy_active",         None)
                pack.pop("legacy_active_version", None)
                pack.pop("legacy_versions",       None)
                pack.pop("patched",               None)
                dirty = True
                if same_version_missing:
                    redownloaded.append(name)
                else:
                    updated.append(name)
            except Exception as e:
                print("  FAILED")
                errors.append((name, str(e)))

    if dirty:
        save_config(config)

    return updated, ok, outdated, errors, frozen, unloaded, redownloaded, legacy, patched


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_init():
    if CONFIG_FILE.exists():
        print(f"Config already exists at {CONFIG_FILE}. Delete it first to re-init.")
        return

    print("=== mcmods setup ===\n")
    mc_version    = input("Minecraft version (e.g. 1.21.4):          ").strip()
    loader        = input("Mod loader (e.g. fabric):                  ").strip().lower()
    mods_dir      = input("Mods directory (full path):                ").strip().strip('"')
    rp_dir        = input("Resourcepacks directory (full path):       ").strip().strip('"')
    sp_dir        = input("Shaderpacks directory (full path):         ").strip().strip('"')
    quarantine    = input("Quarantine directory (full path):          ").strip().strip('"')
    depot         = input("Depot directory (full path, for unload):   ").strip().strip('"')
    shader_loader = input("Shader loader (iris / optifine) [iris]:    ").strip().lower() or "iris"

    config = {
        "mc_version":           mc_version,
        "loader":               loader,
        "shader_loader":        shader_loader,
        "mods_dir":             mods_dir,
        "resourcepacks_dir":    rp_dir,
        "shaderpacks_dir":      sp_dir,
        "quarantine_dir":       quarantine,
        "depot_dir":            depot,
        "mods":                 [],
        "manual_mods":          [],
        "resourcepacks":        [],
        "manual_resourcepacks": [],
        "shaderpacks":          [],
        "manual_shaderpacks":   [],
        "datapacks":            [],
        "manual_datapacks":     [],
        "global_legacy_versions": [],
    }
    save_config(config)
    migrate_depot_layout(config)
    print(f"\nConfig saved to {CONFIG_FILE}")
    print(f"Datapacks (once added) are kept in: {get_datapack_depot_dir(config)}")

    if _prompt_yn("\nScan those folders now and register what's already in them?",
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
# Scan: register files that are already sitting in the managed folders.
# Runs from 'init' and standalone via the 'scan' command — 'init' refuses to
# run once a config exists, so standalone is the only way to rescan a folder
# you've dropped new files into by hand.
# ---------------------------------------------------------------------------

# (label, managed key, manual key, directory config key, accepted extensions)
# A None directory key means the category has no live game folder — datapacks
# live in the depot, see get_datapack_depot_dir().
_SCAN_CATEGORIES = [
    ("Mods",           "mods",          "manual_mods",          "mods_dir",          (".jar",)),
    ("Resource packs", "resourcepacks", "manual_resourcepacks", "resourcepacks_dir", (".zip",)),
    ("Shader packs",   "shaderpacks",   "manual_shaderpacks",   "shaderpacks_dir",   (".zip",)),
    ("Datapacks",      "datapacks",     "manual_datapacks",     None,                (".zip",)),
]


def _prompt_yn(label, default=False, indent="      "):
    resp = input(f"{indent}{label} {'[Y/n]' if default else '[y/N]'}: ").strip().lower()
    if not resp:
        return default
    return resp in ("y", "yes")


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


def _scan_directory(config, label, key, manual_key, directory, extensions):
    """
    Walk `directory` and offer every file in it for registration. Returns
    (registered, manual, linked, skipped) filename lists.
    """
    registered, manual, linked, skipped = [], [], [], []

    if not directory:
        print(f"-- {label} --  no directory configured, skipped.\n")
        return registered, manual, linked, skipped

    d = Path(directory)
    if not d.is_dir():
        print(f"-- {label} --  {d} doesn't exist, skipped.\n")
        return registered, manual, linked, skipped

    # Files only: an entry's "file" is later deleted with unlink() and moved
    # with shutil.move(), so a folder-style shaderpack would break both.
    files = sorted(p.name for p in d.iterdir()
                   if p.is_file() and p.suffix.lower() in extensions)
    if not files:
        print(f"-- {label} --  nothing to scan in {d}.\n")
        return registered, manual, linked, skipped

    print(f"-- {label} --  {len(files)} file(s) in {d}")

    entries     = config.setdefault(key, [])
    manual_list = config.setdefault(manual_key, [])

    for i, filename in enumerate(files, 1):
        if (any(e["file"] == filename for e in manual_list) or any(e.get("file") == filename for e in entries)
                or any(e.get("file") == filename for e in config.get("own_mods", []))):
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

        if not slug:
            name = input(f"      Name for this manual entry (Enter = '{filename}'): ").strip() or filename
            manual_list.append({"name": name, "file": filename})
            manual.append(filename)
            save_config(config)
            print("      Registered as a manual entry (never touched by upgrade). "
                  "Use the matching 'update-manual*' command later to swap in a newer file.")
            continue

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

    print()
    return registered, manual, linked, skipped


def cmd_scan(config):
    """
    Register what's already in the managed folders. Files that are already
    known are left alone, so this is safe to re-run at any time.
    """
    print("=== scan ===")
    print("For each file: type its Modrinth slug to have it managed and auto-updated,")
    print("press Enter to register it as a manual entry (tracked but never touched),")
    print("or type 'skip' to leave it unmanaged entirely.")
    print("Managed entries then ask for freeze / choose / legacy — Enter accepts the")
    print("default (no) for each.\n")

    totals = [0, 0, 0, 0]
    for label, key, manual_key, dir_key, exts in _SCAN_CATEGORIES:
        directory = get_datapack_depot_dir(config) if dir_key is None else config.get(dir_key, "")
        for n, found in enumerate(_scan_directory(config, label, key, manual_key, directory, exts)):
            totals[n] += len(found)

    print("=== scan summary ===")
    print(f"  Registered as managed:   {totals[0]}")
    print(f"  Registered as manual:    {totals[1]}")
    print(f"  Linked to existing slug: {totals[2]}")
    print(f"  Skipped:                 {totals[3]}")
    if totals[0] or totals[2]:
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
    mc_version    = config["mc_version"]
    loader        = config["loader"]
    shader_loader = config.get("shader_loader", "iris")
    mods_dir      = config["mods_dir"]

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

    mods_updated  = []
    mods_ok       = []
    mods_pending  = []
    mods_legacy   = []   # (name, chosen_legacy_version)
    mods_errors   = []
    mods_frozen   = []
    mods_unloaded = []
    mods_choose   = []   # (name, detail_string)
    mods_skipped  = []   # name — choose-flagged but no new version to prompt
    mods_redownloaded = []   # name — same version, file was missing, silently refetched
    mods_patched  = []   # (name, "kept"|"missing"|"replaced", filename)
    condemned     = []   # (name, state, text), all categories
    dirty         = False

    mods_to_process = config.get("mods", [])
    if sel is not None:
        mods_to_process = [m for m in mods_to_process if m["slug"] in sel.get("mods", [])]

    for mod in mods_to_process:
        slug          = mod["slug"]
        name          = mod.get("name", slug)
        candidates    = _legacy_candidates(config, mod)
        mod_dir       = entry_dir(config, mod, "mods_dir")

        if mod.get("unloaded"):
            mods_unloaded.append(name)

        if mod.get("frozen"):
            mods_frozen.append(name)
            continue

        _status(f"Checking {name} on Modrinth...")
        versions, error = get_all_versions(slug, mc_version, loader)
        is_not_available = error == "not_available" or (error and "not_available" in error)

        if mod.get("condemned"):
            state, text = _upgrade_condemned(config, mod, "mods", versions, error)
            condemned.append((name, state, text))
            dirty = True
            if state != "lifted":
                if state == "updated":
                    mods_updated.append(name)
                elif state == "redownloaded":
                    mods_redownloaded.append(name)
                elif state == "error":
                    mods_errors.append((name, text))
                continue

        if mod.get("choose") and versions and not is_not_available:
            patched_file = mod.get("file") if mod.get("patched") else None
            result = _upgrade_mod_with_choose(config, mod, versions, mods_dir, force_prompt=False)
            dirty = True
            if patched_file and not mod.get("patched"):
                mods_patched.append((name, "replaced", patched_file))
            if result == "updated":
                mods_updated.append(name)
                vtype = versions[0].get("version_type", "?")
                vnum  = versions[0].get("version_number", "?")
                mods_choose.append((name, green(f"manual selection — updated to {vnum} [{vtype}]")))
            elif result == "redownloaded":
                mods_redownloaded.append(name)
                vtype = versions[0].get("version_type", "?")
                vnum  = versions[0].get("version_number", "?")
                mods_choose.append((name, cyan(f"manual selection — redownloaded (file was missing, still {vnum} [{vtype}])")))
            elif result == "ok":
                mods_ok.append(name)
                vtype = versions[0].get("version_type", "?")
                vnum  = versions[0].get("version_number", "?")
                mods_choose.append((name, green(f"manual selection — up to date ({vnum} [{vtype}])")))
            elif result == "later":
                mods_choose.append((name, yellow("new version - you will be asked to pick one when applying")))
            elif result == "skipped":
                mods_skipped.append(name)
                vtype = versions[0].get("version_type", "?")
                vnum  = versions[0].get("version_number", "?")
                mods_choose.append((name, yellow(f"manual selection — skipped {vnum} [{vtype}]")))
            else:
                mods_errors.append((name, result[1]))
                mods_choose.append((name, "manual selection — error"))
            save_config(config)
            continue

        version_info = versions[0] if versions else None

        if version_info and not is_not_available and not error:
            # Current version available
            files   = version_info.get("files", [])
            primary = next((f for f in files if f.get("primary")), files[0] if files else None)

            if not primary:
                mods_errors.append((name, "no downloadable file in API response"))
                continue

            new_filename = primary["filename"]

            file_present = mod.get("file") and (Path(mod_dir) / mod["file"]).exists()
            was_patched  = bool(mod.get("patched"))
            if (file_present and mod.get("file") == new_filename and not mod.get("pending")
                    and not mod.get("legacy_active") and not was_patched):
                mods_ok.append(name)
                continue

            same_version_missing = (
                mod.get("file") == new_filename and not file_present
                and not mod.get("pending") and not mod.get("legacy_active") and not was_patched
            )

            old_filename = mod.get("file")
            if old_filename and old_filename != new_filename:
                delete_file(mod_dir, old_filename)

            dest = Path(mod_dir) / new_filename
            _progress(f"  {_dl_verb()} {name}  ({new_filename}) ...")
            try:
                download_file(primary["url"], dest)
                print(_dl_ok())
                if mod.get("legacy_active"):
                    print(f"    Legacy mode cleared — now on current version.")
                if was_patched:
                    print(f"    Patch cleared — official release installed.")
                    mods_patched.append((name, "replaced", old_filename))
                mod["file"]          = new_filename
                mod["pending"]       = False
                mod.pop("legacy_active",         None)
                mod.pop("legacy_active_version", None)
                mod.pop("legacy_versions",       None)
                mod.pop("patched",               None)
                dirty = True
                if same_version_missing:
                    mods_redownloaded.append(name)
                else:
                    mods_updated.append(name)
            except Exception as e:
                print("  FAILED")
                mods_errors.append((name, str(e)))

        elif error and not is_not_available:
            mods_errors.append((name, error))

        else:
            # Not available for current version — a patched file wins over legacy
            if mod.get("patched"):
                mods_patched.append((name, _patch_state(mod, mod_dir), mod.get("file")))
            elif candidates:
                active, chosen, legacy_errors = _try_legacy_fallback(
                    mod, mod_dir, candidates, loader, name, slug
                )
                dirty = True
                mods_errors.extend(legacy_errors)
                if active:
                    mods_legacy.append((name, chosen))
                else:
                    mods_pending.append(name)
            else:
                # No legacy fallback configured
                if mod.get("file"):
                    delete_file(mod_dir, mod["file"])
                    mod["file"] = None
                    dirty = True
                mod["pending"] = True
                dirty = True
                mods_pending.append(name)

    if dirty:
        save_config(config)

    # ---- Own mods (copied from your build folders, no Modrinth) ----
    own_results = []
    if want("own"):
        own_entries = chosen_slugs.get("own") or config.get("own_mods", [])
        if own_entries:
            if sel is None:
                print("\n-- Own mods --")
            _own_use_version(config)
            own_results = _upgrade_own_mods(own_entries, mods_dir)
            save_config(config)

    # ---- Resource packs ----
    if want("resourcepacks"):
        if sel is None and config.get("resourcepacks"):
            print("\n-- Resource packs --")
        rp_updated, rp_ok, rp_outdated, rp_errors, rp_frozen, rp_unloaded, rp_redownloaded, rp_legacy, rp_patched = upgrade_pack_category(
            config, "resourcepacks", "resourcepacks_dir", "minecraft", keep_outdated=True,
            only_slug=chosen_slugs.get("resourcepacks"), condemned=condemned
        )
    else:
        rp_updated = rp_ok = rp_outdated = rp_errors = rp_frozen = rp_unloaded = rp_redownloaded = rp_legacy = rp_patched = []

    # ---- Shader packs ----
    if want("shaderpacks"):
        if sel is None and config.get("shaderpacks"):
            print("\n-- Shader packs --")
        sp_updated, sp_ok, sp_outdated, sp_errors, sp_frozen, sp_unloaded, sp_redownloaded, sp_legacy, sp_patched = upgrade_pack_category(
            config, "shaderpacks", "shaderpacks_dir", shader_loader, keep_outdated=True,
            only_slug=chosen_slugs.get("shaderpacks"), condemned=condemned
        )
    else:
        sp_updated = sp_ok = sp_outdated = sp_errors = sp_frozen = sp_unloaded = sp_redownloaded = sp_legacy = sp_patched = []

    # ---- Datapacks (always kept in depot/Datapacks — no live game folder) ----
    if want("datapacks"):
        if sel is None and config.get("datapacks"):
            print("\n-- Datapacks --")
        dp_updated, dp_ok, dp_outdated, dp_errors, dp_frozen, dp_unloaded, dp_redownloaded, dp_legacy, dp_patched = upgrade_pack_category(
            config, "datapacks", "datapacks_dir", "datapack", keep_outdated=True,
            only_slug=chosen_slugs.get("datapacks"), condemned=condemned
        )
    else:
        dp_updated = dp_ok = dp_outdated = dp_errors = dp_frozen = dp_unloaded = dp_redownloaded = dp_legacy = dp_patched = []

    # ---- Summary ----
    print()
    if want("mods"):
        print("Mods:")
        if mods_updated:
            auto_updated = [n for n in mods_updated if not any(n == c[0] for c in mods_choose)]
            if auto_updated:
                print(f"  Updated ({len(auto_updated)}):     {', '.join(auto_updated)}")
        if mods_redownloaded:
            auto_redownloaded = [n for n in mods_redownloaded if not any(n == c[0] for c in mods_choose)]
            if auto_redownloaded:
                print(f"  🔁  Redownloaded ({len(auto_redownloaded)}) — file was missing, same version refetched (not a new release): {', '.join(auto_redownloaded)}")
        if mods_ok:
            auto_ok = [n for n in mods_ok if not any(n == c[0] for c in mods_choose)]
            if auto_ok:
                print(f"  Up to date ({len(auto_ok)}):  {', '.join(auto_ok)}")
        for name, detail in mods_choose:
            print(f"  ✎  {name}: {detail}")
        for name in mods_frozen:
            print(f"  ❄  {name}: FROZEN — skipped, kept current file (run 'unfreeze' to resume)")
        for name in mods_unloaded:
            print(f"  📦  {name}: UNLOADED — file kept in depot, not active (run 'load' to restore)")
        for name in mods_pending:
            print(f"  ⚠  {name}: PENDING — not available for {mc_version}, will retry")
        for name, lver in mods_legacy:
            print(f"  ⚠  {name}: LEGACY — running on {lver} (not available for {mc_version})")
        for name, msg in mods_errors:
            if not any(name == c[0] and "error" in c[1] for c in mods_choose):
                print(f"  ✗  {name}: {msg}")
        if not (mods_updated or mods_redownloaded or mods_ok or mods_choose or mods_frozen or mods_unloaded or mods_pending or mods_legacy or mods_patched or mods_errors or condemned):
            print("  (none)")

    _print_own_summary(own_results)

    _print_summary("Resource packs", rp_updated, rp_ok, rp_outdated, rp_errors, rp_frozen, rp_unloaded, mc_version, pending_label="OUTDATED — kept as-is", redownloaded=rp_redownloaded, legacy=rp_legacy)
    _print_summary("Shader packs",   sp_updated, sp_ok, sp_outdated, sp_errors, sp_frozen, sp_unloaded, mc_version, pending_label="OUTDATED — kept as-is", redownloaded=sp_redownloaded, legacy=sp_legacy)

    # Datapacks get their own summary block — file changes here don't affect
    # a running world until you manually copy the depot file over, so updates
    # are called out with 🔔 instead of blending into a quiet "Updated" line.
    # A missing depot file (e.g. moved into a world instead of copied) that
    # gets silently re-fetched is called out separately as 🔁 REDOWNLOADED —
    # it's the same version as before, not a new release, so it's kept out of
    # the 🔔 UPDATED bucket and out of the "go copy this into your world"
    # reminder below (you may well have already moved it there on purpose).
    if want("datapacks"):
        if dp_updated or dp_ok or dp_outdated or dp_errors or dp_frozen or dp_redownloaded or dp_legacy:
            print(f"\nDatapacks (depot copy — copy into your world's datapacks folder manually):")
            if dp_updated:
                print(f"  {bold(yellow(f'🔔 UPDATED ({len(dp_updated)}) — copy these into your world(s):'))}")
                for name in dp_updated:
                    print(f"      🔔  {bold(name)}")
            if dp_redownloaded:
                print(f"  {cyan(f'🔁 REDOWNLOADED ({len(dp_redownloaded)}) — file was missing, same version refetched (not a new release):')}")
                for name in dp_redownloaded:
                    print(f"      🔁  {name}")
            if dp_ok:
                print(f"  Up to date ({len(dp_ok)}):  {', '.join(dp_ok)}")
            for name in dp_frozen:
                print(f"  ❄  {name}: FROZEN — skipped, kept current file (run 'unfreeze' to resume)")
            for name in dp_outdated:
                print(f"  ⚠  {name}: OUTDATED — not available for {mc_version}, kept as-is")
            for name, lver in dp_legacy:
                print(f"  ⚠  {name}: LEGACY — running on {lver} (not available for {mc_version})")
            for name, msg in dp_errors:
                print(f"  ✗  {name}: {msg}")

    all_patched = mods_patched + rp_patched + sp_patched + dp_patched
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

    # Overall frozen / unloaded reminders
    all_frozen = mods_frozen + rp_frozen + sp_frozen + dp_frozen
    if all_frozen:
        print(f"\n❄  Frozen ({len(all_frozen)}): {', '.join(all_frozen)}")

    all_unloaded = mods_unloaded + rp_unloaded + sp_unloaded
    if all_unloaded:
        print(f"\n📦  Unloaded ({len(all_unloaded)}): {', '.join(all_unloaded)} — kept in depot, run 'load <slug>' to restore")

    for category, manual_key in [
        ("Manual mods", "manual_mods"),
        ("Manual resource packs", "manual_resourcepacks"),
        ("Manual shader packs", "manual_shaderpacks"),
        ("Manual datapacks", "manual_datapacks"),
    ] if sel is None else []:
        manual = config.get(manual_key, [])
        if manual:
            print(f"\n{category} (not managed): {', '.join(_manual_label(e) for e in manual)}")

    if dp_updated:
        print(f"\n{bold(yellow('🔔 DATAPACK UPDATE REMINDER'))}: {len(dp_updated)} datapack(s) changed in the depot — "
              f"copy into your world's datapacks folder to actually use them: {', '.join(dp_updated)}")

    if dp_redownloaded:
        print(f"\n{cyan('🔁 Note')}: {len(dp_redownloaded)} datapack(s) had their depot file re-fetched because it went "
              f"missing — same version as before, not a new release, so no action needed unless you didn't move it "
              f"yourself: {', '.join(dp_redownloaded)}")

    if sel is None:
        _auto_legacy_off(config, mods_errors + rp_errors + sp_errors + dp_errors)

    print("\nDone.")


def cmd_upgrade_chooseall(config):
    """
    Like upgrade, but for every choose-flagged mod the version picker is always
    shown regardless of whether a new version has appeared — lets you switch to
    any available version (e.g. an alpha that now works) at will.
    """
    mc_version = config["mc_version"]
    loader     = config["loader"]
    mods_dir   = config["mods_dir"]

    choose_mods = [m for m in config.get("mods", []) if m.get("choose") and not m.get("frozen") and not m.get("condemned")]
    if not choose_mods:
        print("No choose-flagged (and unfrozen) mods found. Use 'choose <slug>' to flag a mod.")
        return

    print(f"Manual version selection for {len(choose_mods)} mod(s) — Minecraft {mc_version} ({loader})\n")
    dirty = False
    for mod in choose_mods:
        name = mod.get("name", mod["slug"])
        _status(f"Checking {name} on Modrinth...")
        versions, error = get_all_versions(mod["slug"], mc_version, loader)
        if error or not versions:
            print(f"  ✗  {name}: {error or 'no versions found'}")
            continue
        result = _upgrade_mod_with_choose(config, mod, versions, mods_dir, force_prompt=True)
        dirty = True
        if result == "updated":
            installed = mod.get("file", "?")
            print(f"  ✎  {name}: {green('updated to ' + installed)}")
        elif result in ("ok", "skipped"):
            print(f"  ✎  {name}: {yellow('skipped (no change)')}")
        else:
            print(f"  ✗  {name}: {result[1]}")

    if dirty:
        save_config(config)
    print("\nDone.")


def _print_summary(label, updated, ok, pending_or_outdated, errors, frozen, unloaded, mc_version, pending_label, redownloaded=None, legacy=None):
    redownloaded = redownloaded or []
    legacy       = legacy or []
    if not (updated or ok or pending_or_outdated or errors or frozen or unloaded or redownloaded or legacy):
        return
    print(f"\n{label}:")
    if updated:
        print(f"  Updated ({len(updated)}):     {', '.join(updated)}")
    if redownloaded:
        print(f"  🔁  Redownloaded ({len(redownloaded)}) — file was missing, same version refetched (not a new release): {', '.join(redownloaded)}")
    if ok:
        print(f"  Up to date ({len(ok)}):  {', '.join(ok)}")
    for name in frozen:
        print(f"  ❄  {name}: FROZEN — skipped, kept current file (run 'unfreeze' to resume)")
    for name in unloaded:
        print(f"  📦  {name}: UNLOADED — file kept in depot, not active (run 'load' to restore)")
    for name in pending_or_outdated:
        print(f"  ⚠  {name}: {pending_label} for {mc_version}")
    for name, lver in legacy:
        print(f"  ⚠  {name}: LEGACY — running on {lver} (not available for {mc_version})")
    for name, msg in errors:
        print(f"  ✗  {name}: {msg}")


def cmd_set_version(config, new_version):
    old = config["mc_version"]
    config["mc_version"] = new_version
    config.pop("global_legacy_waiting", None)
    print(f"Version change: {old}  →  {new_version}\n")
    cmd_upgrade(config, on_apply=lambda: save_config(config))


# ---------------------------------------------------------------------------
# Presets (point 5): batch-add every slug listed in a Presets/Clients/<name>.json
# file. Only registers entries — same as running 'add'/'add_rp'/'add_sp'/'add_dp'
# once per slug — so 'upgrade' still has to be run afterwards to download them.
# ---------------------------------------------------------------------------

def get_presets_dir():
    return SCRIPT_DIR / "Presets" / "Clients"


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
        ("Mods",           "mods",          cmd_add),
        ("Resource packs", "resourcepacks", cmd_add_rp),
        ("Shader packs",   "shaderpacks",   cmd_add_sp),
        ("Datapacks",      "datapacks",     cmd_add_dp),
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
# Mod commands
# ---------------------------------------------------------------------------

def _add_slugs(config, category_key, slugs, extra_fields=None):
    """
    Register each slug in `slugs` under config[category_key], skipping any
    that are already present (within this call or already in the config).
    Returns (added, skipped): added is a list of (slug, name) tuples,
    skipped is a list of slugs that were already registered.
    """
    extra_fields = extra_fields or {}
    existing = {e["slug"] for e in config.get(category_key, [])}
    added   = []
    skipped = []
    for slug in slugs:
        if slug in existing:
            skipped.append(slug)
            continue
        print(f"Looking up '{slug}' on Modrinth...", end="", flush=True)
        name = get_project_name(slug)
        print(f"  found: {name}")
        entry = {"slug": slug, "name": name, "file": None, "pending": True}
        entry.update(extra_fields)
        config.setdefault(category_key, []).append(entry)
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
        ("Mods",           cmd_add),
        ("Resource packs", cmd_add_rp),
        ("Shader packs",   cmd_add_sp),
        ("Datapacks",      cmd_add_dp),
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
        if delete_file(entry_dir(config, mod, "mods_dir"), mod["file"]):
            print(f"Deleted file: {mod['file']}")
    config["mods"] = [m for m in config["mods"] if m["slug"] != slug]
    save_config(config)
    print(f"Removed '{name}' from the list.")


def cmd_add_manual(config, filename, name=None):
    _manual_add(config, "manual_mods", "mods_dir", filename, name, "mod")


def cmd_remove_manual(config, identifier):
    _manual_remove(config, "manual_mods", identifier, "mod")


def cmd_update_manual(config, identifier, new_filename):
    _manual_update(config, "manual_mods", "mods_dir", identifier, new_filename, "mod")


# ---------------------------------------------------------------------------
# Legacy fallback commands — shared by mods and all three pack categories.
# ---------------------------------------------------------------------------

def _legacy_on(config, category_key, dir_key, slug, legacy_versions, label, add_cmd):
    entry = next((e for e in config.get(category_key, []) if e["slug"] == slug), None)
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


def _legacy_off(config, category_key, dir_key, slug, label):
    entry = next((e for e in config.get(category_key, []) if e["slug"] == slug), None)
    if not entry:
        print(f"No managed {label} with slug '{slug}' found.")
        return
    name = entry.get("name", slug)
    had_legacy_file = bool(entry.get("file") and entry.get("legacy_active"))
    if had_legacy_file:
        if delete_file(entry_dir(config, entry, dir_key), entry["file"]):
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
    _legacy_on(config, "mods", "mods_dir", slug, legacy_versions, "mod", "add")


def cmd_legacy_off(config, slug):
    _legacy_off(config, "mods", "mods_dir", slug, "mod")


def cmd_legacy_on_rp(config, slug, legacy_versions):
    _legacy_on(config, "resourcepacks", "resourcepacks_dir", slug, legacy_versions, "resource pack", "add_rp")


def cmd_legacy_off_rp(config, slug):
    _legacy_off(config, "resourcepacks", "resourcepacks_dir", slug, "resource pack")


def cmd_legacy_on_sp(config, slug, legacy_versions):
    _legacy_on(config, "shaderpacks", "shaderpacks_dir", slug, legacy_versions, "shader pack", "add_sp")


def cmd_legacy_off_sp(config, slug):
    _legacy_off(config, "shaderpacks", "shaderpacks_dir", slug, "shader pack")


def cmd_legacy_on_dp(config, slug, legacy_versions):
    _legacy_on(config, "datapacks", "datapacks_dir", slug, legacy_versions, "datapack", "add_dp")


def cmd_legacy_off_dp(config, slug):
    _legacy_off(config, "datapacks", "datapacks_dir", slug, "datapack")


def cmd_legacy_on_global(config, legacy_versions):
    config["global_legacy_versions"] = legacy_versions
    config.pop("global_legacy_waiting", None)
    save_config(config)
    print(f"Global legacy fallback set: {', '.join(legacy_versions)} (in that order) — "
          f"tried before any per-entry legacy list, for every mod/pack that's unavailable "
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
        # tried for every mod/pack that lacks a current release, pulling in
        # builds for a Minecraft version you aren't on.
        config["global_legacy_versions"] = found
        config["global_legacy_waiting"] = True
        save_config(config)
        print(f"Global legacy fallback set: {', '.join(found)} (in that order).")
        print(f"This profile is still on {config['mc_version']}, so no upgrade was run. "
              f"Next: 'set-version {target}'.")
        return
    cmd_legacy_on_global(config, found)


# ---------------------------------------------------------------------------
# Choose / unchoose — manual version selection on upgrade
# ---------------------------------------------------------------------------

def cmd_choose(config, slug):
    mod = next((m for m in config.get("mods", []) if m["slug"] == slug), None)
    if not mod:
        print(f"No managed mod with slug '{slug}' found.")
        return
    mod["choose"] = True
    save_config(config)
    print(f"Manual version selection enabled for '{mod.get('name', slug)}'.")
    print("On the next 'upgrade', you will be prompted whenever a new version is available.")


def cmd_unchoose(config, slug):
    mod = next((m for m in config.get("mods", []) if m["slug"] == slug), None)
    if not mod:
        print(f"No managed mod with slug '{slug}' found.")
        return
    mod.pop("choose", None)
    mod.pop("chosen_version_id", None)
    mod.pop("skipped_version_id", None)
    save_config(config)
    print(f"Manual version selection disabled for '{mod.get('name', slug)}'. "
          f"It will auto-update normally from now on.")


def cmd_unchoose_all(config):
    count = 0
    for mod in config.get("mods", []):
        if mod.get("choose"):
            mod.pop("choose", None)
            mod.pop("chosen_version_id", None)
            mod.pop("skipped_version_id", None)
            count += 1
    save_config(config)
    print(f"Cleared manual version selection from {count} mod{'s' if count != 1 else ''}. "
          f"All mods will auto-update normally from now on.")


def cmd_upgrade_masterchoose(config):
    """
    Shows the version picker for every mod (not just choose-flagged ones).
    If the user picks a version that isn't already installed, 'choose' is
    automatically enabled on that mod. Skipping or picking the green
    (already installed) version leaves the choose flag untouched.
    """
    mc_version = config["mc_version"]
    loader     = config["loader"]
    mods       = [m for m in config.get("mods", []) if not m.get("frozen") and not m.get("condemned")]

    if not mods:
        print("No (unfrozen) mods found.")
        return

    print(f"Master version selection — Minecraft {mc_version} ({loader})")
    print("Pick a version for each mod, or skip to leave it unchanged.\n")

    dirty = False
    for mod in mods:
        name     = mod.get("name", mod["slug"])
        mods_dir = entry_dir(config, mod, "mods_dir")
        _status(f"Checking {name} on Modrinth...")
        versions, error = get_all_versions(mod["slug"], mc_version, loader)
        if error or not versions:
            print(f"  ✗  {name}: {error or 'no versions found'}")
            continue

        # A patched file is the user's own build, so no Modrinth version counts as installed.
        current_id   = None if mod.get("patched") else mod.get("chosen_version_id")
        current_file = None if mod.get("patched") else mod.get("file")
        chosen = _prompt_version_choice(name, versions, current_version_id=current_id, current_filename=current_file)

        if chosen is None:
            print(f"  {yellow('→ skipped')}")
            continue

        picked_id = chosen["id"]
        if picked_id == current_id:
            print(f"  {green('→ already installed, no change')}")
            continue

        # User picked a different version — download it and auto-enable choose.
        files   = chosen.get("files", [])
        primary = next((f for f in files if f.get("primary")), files[0] if files else None)
        if not primary:
            print(f"  ✗  {name}: no downloadable file in chosen version")
            continue

        new_filename = primary["filename"]
        old_filename = mod.get("file")
        if old_filename and old_filename != new_filename:
            delete_file(mods_dir, old_filename)

        dest = Path(mods_dir) / new_filename
        _progress(f"  {_dl_verb()} {name}  ({new_filename}) ...")
        try:
            download_file(primary["url"], dest)
            print(_dl_ok())
            mod["file"]              = new_filename
            mod["pending"]           = False
            mod["chosen_version_id"] = picked_id
            mod.pop("skipped_version_id", None)
            mod.pop("legacy_active",         None)
            mod.pop("legacy_active_version", None)
            mod.pop("legacy_versions",       None)
            if mod.pop("patched", None):
                print(f"  {cyan('→ patch cleared, official release installed')}")
            if not mod.get("choose"):
                mod["choose"] = True
                print(f"  {cyan('→ choose enabled automatically')}")
            dirty = True
        except Exception as e:
            print("  FAILED")
            print(f"  ✗  {name}: {e}")

    if dirty:
        save_config(config)
    print("\nDone.")


def _prompt_version_choice(name, versions, current_version_id=None, current_filename=None):
    """
    Print a numbered menu of versions and return the chosen version dict,
    or None if the user skips (-1 or empty input).
    The currently installed version is highlighted in green, matched by
    version ID (for choose-flagged mods) or by filename (for all others).
    """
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


def _upgrade_mod_with_choose(config, mod, versions, mods_dir, force_prompt=False):
    """
    Handle upgrade for a single choose-flagged mod.
    versions: full list from get_all_versions (newest first).
    force_prompt: if True (upgrade_chooseall), always show the menu.
    Returns one of: "updated", "redownloaded", "ok", "skipped", ("error", msg).
    "redownloaded" means the already-chosen version was still current but its
    file had gone missing, so it was silently re-fetched — not a new choice.
    """
    name     = mod.get("name", mod["slug"])
    mods_dir = entry_dir(config, mod, "mods_dir")
    newest    = versions[0]
    newest_id = newest["id"]
    is_missing_refetch = False
    patched   = bool(mod.get("patched"))
    cur_id    = None if patched else mod.get("chosen_version_id")
    cur_file  = None if patched else mod.get("file")

    if not force_prompt:
        file_present = mod.get("file") and (Path(mods_dir) / mod["file"]).exists()
        if newest_id == cur_id:
            if file_present:
                return "ok"
            # The chosen version is still current, but the file itself is gone
            # (e.g. moved out by hand) — silently re-fetch it instead of
            # re-prompting for a choice that's already been made.
            chosen = newest
            is_missing_refetch = True
        elif newest_id == mod.get("skipped_version_id"):
            return "skipped"
        elif DRY_RUN:
            PLAN.append(("choose", name))
            return "later"
        else:
            chosen = _prompt_version_choice(name, versions, current_version_id=cur_id, current_filename=cur_file)
    else:
        chosen = _prompt_version_choice(name, versions, current_version_id=cur_id, current_filename=cur_file)

    if chosen is None:
        mod["skipped_version_id"] = newest_id
        return "skipped"

    files   = chosen.get("files", [])
    primary = next((f for f in files if f.get("primary")), files[0] if files else None)
    if not primary:
        return ("error", "no downloadable file in chosen version")

    new_filename = primary["filename"]
    old_filename = mod.get("file")
    if old_filename and old_filename != new_filename:
        delete_file(mods_dir, old_filename)

    dest = Path(mods_dir) / new_filename
    _progress(f"  {_dl_verb()} {name}  ({new_filename}) ...")
    try:
        download_file(primary["url"], dest)
        print(_dl_ok())
        mod["file"]              = new_filename
        mod["pending"]           = False
        mod["chosen_version_id"] = chosen["id"]
        mod.pop("skipped_version_id", None)
        mod.pop("legacy_active",         None)
        mod.pop("legacy_active_version", None)
        mod.pop("legacy_versions",       None)
        if mod.pop("patched", None):
            print(f"    Patch cleared — official release installed.")
        return "redownloaded" if is_missing_refetch else "updated"
    except Exception as e:
        print("  FAILED")
        return ("error", str(e))


# ---------------------------------------------------------------------------
# Resource pack commands
# ---------------------------------------------------------------------------

def cmd_add_rp(config, slugs, prompt_upgrade=True, announce=True):
    added, skipped = _add_slugs(config, "resourcepacks", slugs, extra_fields={"outdated": False})
    if announce:
        _print_add_summary("resource pack(s)", added, skipped)
    if added and prompt_upgrade:
        _maybe_prompt_upgrade(config)
    return added, skipped


def cmd_remove_rp(config, slug):
    pack = next((p for p in config.get("resourcepacks", []) if p["slug"] == slug), None)
    if not pack:
        print(f"No managed resource pack with slug '{slug}' found.")
        return
    name = pack.get("name", slug)
    _condemn_before_remove(config, pack, "resourcepacks")
    if pack.get("file"):
        if delete_file(entry_dir(config, pack, "resourcepacks_dir"), pack["file"]):
            print(f"Deleted file: {pack['file']}")
    config["resourcepacks"] = [p for p in config["resourcepacks"] if p["slug"] != slug]
    save_config(config)
    print(f"Removed resource pack '{name}' from the list.")


def cmd_add_manual_rp(config, filename, name=None):
    _manual_add(config, "manual_resourcepacks", "resourcepacks_dir", filename, name, "resource pack")


def cmd_remove_manual_rp(config, identifier):
    _manual_remove(config, "manual_resourcepacks", identifier, "resource pack")


def cmd_update_manual_rp(config, identifier, new_filename):
    _manual_update(config, "manual_resourcepacks", "resourcepacks_dir", identifier, new_filename, "resource pack")


# ---------------------------------------------------------------------------
# Shader pack commands
# ---------------------------------------------------------------------------

def cmd_add_sp(config, slugs, prompt_upgrade=True, announce=True):
    added, skipped = _add_slugs(config, "shaderpacks", slugs, extra_fields={"outdated": False})
    if announce:
        _print_add_summary("shader pack(s)", added, skipped)
    if added and prompt_upgrade:
        _maybe_prompt_upgrade(config)
    return added, skipped


def cmd_remove_sp(config, slug):
    pack = next((p for p in config.get("shaderpacks", []) if p["slug"] == slug), None)
    if not pack:
        print(f"No managed shader pack with slug '{slug}' found.")
        return
    name   = pack.get("name", slug)
    sp_dir = entry_dir(config, pack, "shaderpacks_dir")
    _condemn_before_remove(config, pack, "shaderpacks")
    if pack.get("file"):
        if delete_file(sp_dir, pack["file"]):
            print(f"Deleted file: {pack['file']}")
        # Shader .txt config goes to quarantine, never deleted (see point 3).
        cfg = Path(sp_dir) / (pack["file"] + ".txt")
        if cfg.exists():
            dest = quarantine_file(get_quarantine_dir(config), cfg)
            if dest:
                print(f"Shader config quarantined: {cfg.name}  →  {dest}")
    config["shaderpacks"] = [p for p in config["shaderpacks"] if p["slug"] != slug]
    save_config(config)
    print(f"Removed shader pack '{name}' from the list.")


def cmd_add_manual_sp(config, filename, name=None):
    _manual_add(config, "manual_shaderpacks", "shaderpacks_dir", filename, name, "shader pack")


def cmd_remove_manual_sp(config, identifier):
    _manual_remove(config, "manual_shaderpacks", identifier, "shader pack")


def cmd_update_manual_sp(config, identifier, new_filename):
    _manual_update(config, "manual_shaderpacks", "shaderpacks_dir", identifier, new_filename, "shader pack", is_shader=True)


# ---------------------------------------------------------------------------
# Datapack commands — Modrinth-managed like everything else, but a datapack
# belongs to a world, not an install, so its file is kept in the depot's
# Datapacks subfolder instead of any live game folder. You copy it into a
# world yourself; the upgrade summary calls out changes loudly (🔔) so that's
# easy to notice.
# ---------------------------------------------------------------------------

def cmd_add_dp(config, slugs, prompt_upgrade=True, announce=True):
    added, skipped = _add_slugs(config, "datapacks", slugs, extra_fields={"outdated": False})
    if announce:
        _print_add_summary("datapack(s)", added, skipped)
        if added:
            print("Datapacks are per-world — 'upgrade' only stages the file in the depot; copy")
            print("it into your world's datapacks folder yourself.")
    if added and prompt_upgrade:
        _maybe_prompt_upgrade(config)
    return added, skipped


def cmd_remove_dp(config, slug):
    pack = next((p for p in config.get("datapacks", []) if p["slug"] == slug), None)
    if not pack:
        print(f"No managed datapack with slug '{slug}' found.")
        return
    name = pack.get("name", slug)
    _condemn_before_remove(config, pack, "datapacks")
    if pack.get("file"):
        if delete_file(entry_dir(config, pack, "datapacks_dir"), pack["file"]):
            print(f"Deleted depot file: {pack['file']}")
    config["datapacks"] = [p for p in config["datapacks"] if p["slug"] != slug]
    save_config(config)
    print(f"Removed datapack '{name}' from the list.")


def cmd_add_manual_dp(config, filename, name=None):
    _manual_add(config, "manual_datapacks", None, filename, name, "datapack")


def cmd_remove_manual_dp(config, identifier):
    _manual_remove(config, "manual_datapacks", identifier, "datapack")


def cmd_update_manual_dp(config, identifier, new_filename):
    _manual_update(config, "manual_datapacks", None, identifier, new_filename, "datapack")


# ---------------------------------------------------------------------------
# Link commands (point 4): attach a manually downloaded file to a managed entry
# ---------------------------------------------------------------------------

def _cmd_link(config, category_key, dir_key, label, slug, filename, patch=False):
    entry = next((e for e in config.get(category_key, []) if e["slug"] == slug), None)
    if not entry:
        print(f"No managed {label} with slug '{slug}' found. Add it first.")
        return
    if entry.get("condemned"):
        print(f"'{entry.get('name', slug)}' is condemned - use 'condemn {slug} <filename>' "
              f"or 'uncondemn {slug}' first.")
        return
    d = get_datapack_depot_dir(config) if dir_key == "datapacks_dir" else config.get(dir_key, "")
    if d and not (Path(d) / filename).exists():
        print(f"Note: '{filename}' not found in the {label} directory yet — linking anyway.")
    entry["file"]     = filename
    entry["pending"]  = False
    entry.pop("unloaded", None)
    if "outdated" in entry:
        entry["outdated"] = False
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
    _cmd_link(config, "mods", "mods_dir", "mod", slug, filename, patch)


def cmd_link_rp(config, slug, filename, patch=False):
    _cmd_link(config, "resourcepacks", "resourcepacks_dir", "resource pack", slug, filename, patch)


def cmd_link_sp(config, slug, filename, patch=False):
    _cmd_link(config, "shaderpacks", "shaderpacks_dir", "shader pack", slug, filename, patch)


def cmd_link_dp(config, slug, filename, patch=False):
    _cmd_link(config, "datapacks", "datapacks_dir", "datapack", slug, filename, patch)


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
        print(f"No managed mod/pack with slug '{slug}' found.")
        return
    name = entry.get("name", slug)
    if entry.get("condemned"):
        print(f"'{name}' is condemned, which already keeps your file - 'uncondemn' it first.")
        return
    if not entry.get("file"):
        print(f"'{name}' has no file linked — use 'link_patch' (or link_patch_rp/_sp/_dp) to attach one.")
        return
    _mark_patched(entry)
    entry["pending"] = False
    if "outdated" in entry:
        entry["outdated"] = False
    save_config(config)
    print(f"'{name}' ({entry['file']}):")
    _print_patch_explainer(config)


def cmd_patch_off(config, slug):
    entry, _ = _find_entry(config, slug)
    if not entry:
        print(f"No managed mod/pack with slug '{slug}' found.")
        return
    name = entry.get("name", slug)
    if not entry.pop("patched", None):
        print(f"'{name}' was not patched.")
        return
    save_config(config)
    print(f"Patch flag cleared for '{name}'. The file stays for now; the next 'upgrade' treats it normally")
    print("(if nothing is available for the current version, that means pending/legacy/outdated as usual).")


# ---------------------------------------------------------------------------
# Condemn: your own fixed file stands in for a Modrinth version with a bug.
# Stored on the entry as
#   "condemned": {"file": your file, "versions": [condemned Modrinth ids],
#                 "quarantined": its path while a newer version is on trial,
#                 "trial": that version's id, "parked": True after 'clear'}
# Takes precedence over choose, patch and legacy; 'freeze' still wins.
# ---------------------------------------------------------------------------

def _condemn_dir(config, entry, key):
    return entry_dir(config, entry, f"{key}_dir")


def _condemn_loader(config, key):
    return {"mods": config["loader"], "resourcepacks": "minecraft",
            "shaderpacks": config.get("shader_loader", "iris"), "datapacks": "datapack"}[key]


def _condemn_quarantine(config):
    return get_quarantine_dir(config)


def _follow_config(directory, old, new):
    """A shader pack's .txt settings follow the file that replaces it."""
    if old != new and not (Path(directory) / (new + ".txt")).exists():
        rename_shader_config(directory, old, new)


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
        print(f"No managed mod/pack with slug '{slug}' found.")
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
        print(f"No managed mod/pack with slug '{slug}' found.")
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
# matching JAR in that folder is copied into the mods folder if it isn't
# there yet, or if it's a newer build than the copy that is. Filename
# patterns pick the right JARs when the folder holds more than one mod or
# variant; Gradle's -sources/-javadoc/-dev side artifacts are always ignored.
# ---------------------------------------------------------------------------

_OWN_DEST_LABEL    = "mods folder"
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
    print("\n  Own mods (copied from your build folders on upgrade):")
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
        print(f"    {e['name']}  —  {e.get('file') or '(not copied yet)'}{note}")
        print(f"        from {_own_dir(e)}{_own_patterns_label(e)}")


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
    if config.get("shelved"):
        return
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
# Freeze / unfreeze (point 1): keep current file, skip updating
# ---------------------------------------------------------------------------

_FREEZE_CATEGORIES = ("mods", "resourcepacks", "shaderpacks", "datapacks")


def _find_entry(config, slug):
    for key in _FREEZE_CATEGORIES:
        for e in config.get(key, []):
            if e["slug"] == slug:
                return e, key
    return None, None


def cmd_freeze(config, target):
    if target == "all":
        names = []
        for key in _FREEZE_CATEGORIES:
            for e in config.get(key, []):
                e["frozen"] = True
                names.append(e.get("name", e["slug"]))
        save_config(config)
        print(f"Froze {len(names)} entr{'y' if len(names) == 1 else 'ies'}. "
              f"They will be skipped during upgrade until unfrozen.")
        return

    entry, _ = _find_entry(config, target)
    if not entry:
        print(f"No managed mod/pack with slug '{target}' found.")
        return
    entry["frozen"] = True
    save_config(config)
    print(f"Froze '{entry.get('name', target)}'. It will be skipped during upgrade until unfrozen.")


def cmd_unfreeze(config, target):
    if target == "all":
        count = 0
        for key in _FREEZE_CATEGORIES:
            for e in config.get(key, []):
                if e.pop("frozen", None):
                    count += 1
        save_config(config)
        print(f"Unfroze {count} entr{'y' if count == 1 else 'ies'}. They will update on the next upgrade.")
        return

    entry, _ = _find_entry(config, target)
    if not entry:
        print(f"No managed mod/pack with slug '{target}' found.")
        return
    if not entry.pop("frozen", None):
        print(f"'{entry.get('name', target)}' was not frozen.")
        return
    save_config(config)
    print(f"Unfroze '{entry.get('name', target)}'. It will update on the next upgrade.")


# ---------------------------------------------------------------------------
# Unload / load: move a managed file into/out of the depot, without dropping
# it from the config. Unloaded entries are still frozen/upgraded/chosen
# normally — 'upgrade' just operates on the depot copy instead of the active
# folder. 'load' only moves the file back; it never checks for updates.
# ---------------------------------------------------------------------------

def _unload_one(config, entry, key):
    dir_key    = f"{key}_dir"
    name       = entry.get("name", entry.get("slug"))
    is_shader  = (key == "shaderpacks")
    active_dir = config.get(dir_key, "")
    depot_dir  = get_shelf_dir(config)

    if entry.get("file"):
        dest, err = move_managed_file(entry["file"], active_dir, depot_dir)
        if err == "conflict":
            print(f"  ✗  {name}: a file named '{entry['file']}' already exists in the depot — not unloaded.")
            return False
        elif err == "missing":
            print(f"  ⚠  {name}: file '{entry['file']}' not found in {active_dir}; flagging unloaded anyway.")
        else:
            print(f"  📦  {name}: moved to depot ({entry['file']})")

        if is_shader:
            cfg_name = entry["file"] + ".txt"
            cdest, cerr = move_managed_file(cfg_name, active_dir, depot_dir)
            if not cerr:
                print(f"      shader config moved too ({cfg_name})")

    entry["unloaded"] = True
    return True


def _load_one(config, entry, key):
    dir_key    = f"{key}_dir"
    name       = entry.get("name", entry.get("slug"))
    is_shader  = (key == "shaderpacks")
    active_dir = config.get(dir_key, "")
    depot_dir  = get_shelf_dir(config)

    if entry.get("file"):
        dest, err = move_managed_file(entry["file"], depot_dir, active_dir)
        if err == "conflict":
            print(f"  ✗  {name}: a file named '{entry['file']}' already exists in {active_dir} — not loaded.")
            return False
        elif err == "missing":
            print(f"  ⚠  {name}: file '{entry['file']}' not found in the depot; clearing unloaded flag anyway.")
        else:
            print(f"  ✔  {name}: moved back from depot ({entry['file']})")

        if is_shader:
            cfg_name = entry["file"] + ".txt"
            cdest, cerr = move_managed_file(cfg_name, depot_dir, active_dir)
            if not cerr:
                print(f"      shader config moved back too ({cfg_name})")

    entry.pop("unloaded", None)
    return True


def cmd_unload(config, target):
    if target == "all":
        count = 0
        for key in _FREEZE_CATEGORIES:
            if key == "datapacks":
                continue  # already live in the depot — unload doesn't apply
            for e in config.get(key, []):
                if e.get("unloaded"):
                    continue
                if _unload_one(config, e, key):
                    count += 1
        save_config(config)
        print(f"\nUnloaded {count} entr{'y' if count == 1 else 'ies'} into the depot.")
        return

    entry, key = _find_entry(config, target)
    if not entry:
        print(f"No managed mod/pack with slug '{target}' found.")
        return
    if key == "datapacks":
        print(f"'{entry.get('name', target)}' is a datapack — it already lives in the depot, "
              f"so 'unload' doesn't apply. Use 'freeze' or 'clear' instead.")
        return
    if entry.get("unloaded"):
        print(f"'{entry.get('name', target)}' is already unloaded.")
        return
    if _unload_one(config, entry, key):
        save_config(config)
        print(f"Unloaded '{entry.get('name', target)}'. It stays frozen/upgraded/chosen normally; "
              f"run 'load' to bring it back.")


def cmd_load(config, target):
    if target == "all":
        count = 0
        for key in _FREEZE_CATEGORIES:
            if key == "datapacks":
                continue  # already live in the depot — load doesn't apply
            for e in config.get(key, []):
                if not e.get("unloaded"):
                    continue
                if _load_one(config, e, key):
                    count += 1
        save_config(config)
        print(f"\nLoaded {count} entr{'y' if count == 1 else 'ies'} back from the depot. No update check performed.")
        return

    entry, key = _find_entry(config, target)
    if not entry:
        print(f"No managed mod/pack with slug '{target}' found.")
        return
    if key == "datapacks":
        print(f"'{entry.get('name', target)}' is a datapack — it already lives in the depot, "
              f"so 'load' doesn't apply.")
        return
    if not entry.get("unloaded"):
        print(f"'{entry.get('name', target)}' is not unloaded.")
        return
    if _load_one(config, entry, key):
        save_config(config)
        print(f"Loaded '{entry.get('name', target)}' back from the depot. No update check performed.")


# ---------------------------------------------------------------------------
# Shelf / unshelf: whole-profile flag for a temporarily unused install.
# 'upgrade' (and set-version/upgrade_chooseall/upgrade_masterchoose) refuse
# outright while shelved. Every other command warns and requires explicit
# confirmation before proceeding (see the gate in main()).
# ---------------------------------------------------------------------------

def cmd_shelf(config):
    if config.get("shelved"):
        print("This profile is already shelved.")
        return

    # Shelving parks an install you don't want around for a while but whose
    # config you want to keep (usually to bring it back on a newer MC version).
    # So: pull everything back out of the depot first, leaving the profile in
    # one consistent place, then offer to empty it out. Whatever you keep stays
    # in its normal game folder rather than being split across the depot.
    unloaded = [(e, key) for key in _FREEZE_CATEGORIES
                for e in config.get(key, []) if e.get("unloaded")]
    if unloaded:
        print(f"Loading {len(unloaded)} unloaded entr{'y' if len(unloaded) == 1 else 'ies'} "
              f"back out of the depot first:")
        for entry, key in unloaded:
            _load_one(config, entry, key)
        save_config(config)
        print()

    still_present = [e.get("name", e["slug"]) for key in _FREEZE_CATEGORIES
                     for e in config.get(key, []) if e.get("file")]
    still_present += [e["name"] for e in config.get("own_mods", []) if e.get("file")]
    if still_present:
        n = len(still_present)
        print(f"{n} entr{'y' if n == 1 else 'ies'} still ha{'s' if n == 1 else 've'} a file on disk:")
        print(f"  {', '.join(still_present)}")
        print("Shelving keeps the config — the files don't have to stay. 'clear all' deletes")
        print("mod JARs (re-downloaded on the next upgrade after unshelving) and moves")
        print("resource/shader/data packs into the quarantine folder.")
        if _prompt_yn("Clear them out now?", default=True, indent=""):
            print()
            cmd_clear(config, "all")
            print()
        else:
            print("Leaving the files where they are.\n")

    config["shelved"] = True
    save_config(config)
    print("Profile SHELVED. The config is kept in full — every mod/pack, its flags and its"
          "\nversion history stay registered, ready to be brought back (on a newer Minecraft"
          "\nversion if you like) with 'unshelf' + 'set-version' + 'upgrade'.")
    print("  - 'upgrade' (and set-version / upgrade_chooseall / upgrade_masterchoose) will be blocked with an error.")
    print("  - Every other command will ask for confirmation before proceeding.")
    print("Run 'unshelf' to resume normal operation.")


def cmd_unshelf(config):
    if not config.get("shelved"):
        print("This profile is not shelved.")
        return
    config.pop("shelved", None)
    save_config(config)
    print("Profile UNSHELVED. Normal operation resumed.")


# ---------------------------------------------------------------------------
# Clear (point 2): delete mod files, quarantine resource/shader pack files
# ---------------------------------------------------------------------------

def _clear_mod(config, mod):
    _condemn_before_clear(config, mod, "mods")
    if mod.get("file"):
        if delete_file(entry_dir(config, mod, "mods_dir"), mod["file"]):
            print(f"  Deleted mod file: {mod['file']}")
    mod["file"]    = None
    mod["pending"] = True
    mod.pop("unloaded", None)
    mod.pop("patched",  None)


def _clear_pack(config, pack, dir_key, is_shader):
    packs_dir = entry_dir(config, pack, dir_key)
    _condemn_before_clear(config, pack, dir_key[:-len("_dir")])
    if pack.get("file"):
        qdir = get_quarantine_dir(config)
        src = Path(packs_dir) / pack["file"]
        if src.exists():
            dest = quarantine_file(qdir, src)
            if dest:
                print(f"  Quarantined: {pack['file']}  →  {dest}")
        if is_shader:
            cfg = Path(packs_dir) / (pack["file"] + ".txt")
            if cfg.exists():
                cdest = quarantine_file(qdir, cfg)
                if cdest:
                    print(f"  Quarantined shader config: {cfg.name}  →  {cdest}")
    pack["file"]     = None
    pack["pending"]  = True
    pack["outdated"] = False
    pack.pop("unloaded", None)
    pack.pop("patched",  None)


def cmd_clear(config, target):
    do_mods = target in ("all", "mods")
    do_rp   = target in ("all", "rp", "resourcepacks")
    do_sp   = target in ("all", "sp", "shaderpacks")
    do_dp   = target in ("all", "dp", "datapacks")

    if do_mods or do_rp or do_sp or do_dp:
        if do_mods:
            print("Mods (deleting files):")
            if not config.get("mods"):
                print("  (none)")
            for mod in config.get("mods", []):
                _clear_mod(config, mod)
            for own in config.get("own_mods", []):
                _clear_own(config, own)
        if do_rp:
            print("Resource packs (quarantining):")
            if not config.get("resourcepacks"):
                print("  (none)")
            for pack in config.get("resourcepacks", []):
                _clear_pack(config, pack, "resourcepacks_dir", False)
        if do_sp:
            print("Shader packs (quarantining):")
            if not config.get("shaderpacks"):
                print("  (none)")
            for pack in config.get("shaderpacks", []):
                _clear_pack(config, pack, "shaderpacks_dir", True)
        if do_dp:
            print("Datapacks (quarantining depot copy):")
            if not config.get("datapacks"):
                print("  (none)")
            for pack in config.get("datapacks", []):
                _clear_pack(config, pack, "datapacks_dir", False)
        save_config(config)
        print("\nCleared. Run 'upgrade' to re-download non-frozen entries (own mods are copied again from their build folders).")
        return

    # Single entry by slug.
    entry, key = _find_entry(config, target)
    if not entry:
        own = _own_find(config, target)
        if own:
            print(f"Clearing own mod '{own['name']}':")
            _clear_own(config, own)
            save_config(config)
            print("Done. 'upgrade' copies it again from its build folder.")
            return
        print(f"No managed mod/pack with slug '{target}' found.")
        return
    print(f"Clearing '{entry.get('name', target)}':")
    if key == "mods":
        _clear_mod(config, entry)
    elif key == "resourcepacks":
        _clear_pack(config, entry, "resourcepacks_dir", False)
    elif key == "shaderpacks":
        _clear_pack(config, entry, "shaderpacks_dir", True)
    else:
        _clear_pack(config, entry, "datapacks_dir", False)
    save_config(config)
    if entry.get("frozen"):
        print("Note: this entry is frozen, so 'upgrade' will NOT re-download it. Unfreeze first.")
    print("Done.")


# ---------------------------------------------------------------------------
# List command
# ---------------------------------------------------------------------------

def _legacy_label(entry):
    if not entry.get("legacy_versions"):
        return ""
    return f"  [legacy fallback: {', '.join(entry['legacy_versions'])}]"


def _status_of(entry, is_pack):
    tags = []
    if entry.get("frozen"):
        tags.append("FROZEN")
    if entry.get("unloaded"):
        tags.append("UNLOADED")
    if not is_pack and entry.get("choose"):
        tags.append("CHOOSE")
    if is_pack and entry.get("outdated"):
        tags.append("OUTDATED")
    if entry.get("legacy_active"):
        ver = entry.get("legacy_active_version")
        tags.append(f"LEGACY:{ver}" if ver else "LEGACY")
    if entry.get("patched"):
        tags.append("PATCHED")
    if entry.get("condemned"):
        tags.append("CONDEMNED-TRIAL" if entry["condemned"].get("trial") else "CONDEMNED")
    if entry.get("pending"):
        tags.append("PENDING")
    if not tags:
        tags.append("OK")
    return "+".join(tags)


def cmd_list(config):
    if config.get("shelved"):
        print(bold(yellow("*** THIS PROFILE IS SHELVED — 'upgrade' is blocked, other commands require confirmation. Run 'unshelf' to resume. ***")))
        print()
    print(f"Minecraft {config['mc_version']}  |  loader: {config['loader']}  |  shader loader: {config.get('shader_loader', 'iris')}")
    if config.get("global_legacy_versions"):
        print(f"Global legacy fallback (tried first, for everything): {', '.join(config['global_legacy_versions'])}")
    print()

    # Mods
    mods = config.get("mods", [])
    print("=== Mods ===")
    if mods:
        for mod in mods:
            status   = _status_of(mod, is_pack=False)
            fileinfo = mod.get("file") or "(no file)"
            name     = mod.get("name", mod["slug"])
            legacy   = _legacy_label(mod)
            print(f"  [{status:8s}]  {name} ({mod['slug']})  —  {fileinfo}{legacy}")
    else:
        print("  (none)")

    manual_mods = config.get("manual_mods", [])
    if manual_mods:
        print("\n  Manual mods:")
        for e in manual_mods:
            print(f"    {_manual_label(e)}")

    _print_own_list(config, config.get("mods_dir", ""))

    # Resource packs
    print("\n=== Resource Packs ===")
    rps = config.get("resourcepacks", [])
    if rps:
        for pack in rps:
            status   = _status_of(pack, is_pack=True)
            fileinfo = pack.get("file") or "(no file)"
            name     = pack.get("name", pack["slug"])
            legacy   = _legacy_label(pack)
            print(f"  [{status:8s}]  {name} ({pack['slug']})  —  {fileinfo}{legacy}")
    else:
        print("  (none)")

    manual_rps = config.get("manual_resourcepacks", [])
    if manual_rps:
        print("\n  Manual resource packs:")
        for e in manual_rps:
            print(f"    {_manual_label(e)}")

    # Shader packs
    print("\n=== Shader Packs ===")
    sps = config.get("shaderpacks", [])
    if sps:
        for pack in sps:
            status   = _status_of(pack, is_pack=True)
            fileinfo = pack.get("file") or "(no file)"
            name     = pack.get("name", pack["slug"])
            legacy   = _legacy_label(pack)
            print(f"  [{status:8s}]  {name} ({pack['slug']})  —  {fileinfo}{legacy}")
    else:
        print("  (none)")

    manual_sps = config.get("manual_shaderpacks", [])
    if manual_sps:
        print("\n  Manual shader packs:")
        for e in manual_sps:
            print(f"    {_manual_label(e)}")

    # Datapacks — depot copies only; there's no live game folder for these.
    print("\n=== Datapacks (depot copies — copy into your world's datapacks folder) ===")
    dps = config.get("datapacks", [])
    if dps:
        for pack in dps:
            status   = _status_of(pack, is_pack=True)
            fileinfo = pack.get("file") or "(no file)"
            name     = pack.get("name", pack["slug"])
            legacy   = _legacy_label(pack)
            print(f"  [{status:8s}]  {name} ({pack['slug']})  —  {fileinfo}{legacy}")
    else:
        print("  (none)")

    manual_dps = config.get("manual_datapacks", [])
    if manual_dps:
        print("\n  Manual datapacks:")
        for e in manual_dps:
            print(f"    {_manual_label(e)}")

    # Frozen / unloaded overview
    frozen = []
    unloaded = []
    for key in _FREEZE_CATEGORIES:
        frozen   += [e.get("name", e["slug"]) for e in config.get(key, []) if e.get("frozen")]
        unloaded += [e.get("name", e["slug"]) for e in config.get(key, []) if e.get("unloaded")]
    if frozen:
        print(f"\n❄  Frozen ({len(frozen)}): {', '.join(frozen)}")
    if unloaded:
        print(f"\n📦  Unloaded ({len(unloaded)}): {', '.join(unloaded)}")

    print(f"\nMods dir:          {config.get('mods_dir', '(not set)')}")
    print(f"Resourcepacks dir: {config.get('resourcepacks_dir', '(not set)')}")
    print(f"Shaderpacks dir:   {config.get('shaderpacks_dir', '(not set)')}")
    print(f"Quarantine dir:    {config.get('quarantine_dir', '(not set)')}")
    print(f"Depot dir:         {config.get('depot_dir', '(not set)')}")
    if config.get("depot_dir"):
        print(f"  Shelf (unloaded): {get_shelf_dir(config)}")
        print(f"  Datapacks:        {get_datapack_depot_dir(config)}")


def print_help():
    print(f"""
Mcmods.py — Minecraft mod/resourcepack/shaderpack manager  (version {SCRIPT_VERSION}, {SCRIPT_VERSION_DATE})

Every command below is run as:  python Mcmods.py <profile> <command> [args...]
<profile> selects Mcmods_<profile>.json next to this script (e.g. 'main', 'side').
A profile is created the first time you run its 'init', and deleted simply by
deleting its Mcmods_<profile>.json file — there's no dedicated delete command.

Options (put them anywhere on the line):
  -p <name,name>                  Run the command on each of these profiles, in turn.
                                  Replaces the profile name: Mcmods.py -p main,side upgrade
  -pm                             The same for every profile.
  -wait                           For commands that upgrade: look everything up and
                                  show what would change, then ask before doing it.

Several names can be given at once to upgrade, remove*, freeze, unfreeze,
clear, unload, load, choose, unchoose, legacy_off*, patch_on, patch_off
and uncondemn.

Commands that move or delete files check whether Minecraft
is using the profile's folders, and then ask: [R] check again, [A] abort,
[I] ignore. An upgrade shows a preview first in that case.

Commands:
  init                            Interactive setup — creates the config file, then
                                  offers to 'scan' the folders and to add extra slugs
  scan                            Walk the managed folders and register the files
                                  already in them, one prompt per file: a Modrinth slug
                                  makes it managed, Enter makes it a manual entry, 'skip'
                                  leaves it unmanaged. Managed entries are then asked
                                  about freeze / choose / legacy (all default to no).
                                  Already-registered files are left alone, so it's safe
                                  to re-run whenever you drop new files in by hand.
  upgrade [slug ...]              Download/update mods, resource packs, and shader packs.
                                  With a slug, only that one mod/pack is checked/upgraded
                                  (still respects its FROZEN/UNLOADED/CHOOSE flags).
  set-version <version>           Change MC version and immediately run upgrade
  config <preset>                 Batch-add every slug from Presets/Clients/<preset>.json
                                  (matched case-insensitively). Then asks for any extra
                                  mods/resourcepacks/shaderpacks/datapacks to add by hand,
                                  and offers "Upgrade now? [Y/n]" (Enter = yes) once
                                  everything's been registered.
  list                            Show all entries by category (incl. FROZEN status)

  --- Mods ---
  add <slug> [slug2 ...]          Add one or more mods by Modrinth slug. After adding,
                                  you're asked "Upgrade now? [Y/n]" (Enter = yes).
  remove <slug>                   Remove a mod (also deletes the JAR)
  add-manual <filename> [name]    Register a manual JAR (never touched by upgrade). Name
                                  defaults to the filename; give it one to keep a stable
                                  handle across 'update-manual' file swaps.
  remove-manual <name|filename>   Unregister a manual mod (file is NOT deleted)
  update-manual <name|filename> <new_filename>
                                  Swap in a newer file you've already placed in the mods
                                  folder by hand — deletes the old file, keeps the name.
  legacy_on <slug> <v1> [v2 ...]  Set legacy fallback version(s) for a mod, first = highest
                                  priority. Overridden by the global list if one is set.
  legacy_off <slug>               Clear legacy mode, delete legacy file, re-upgrade to current
  link <slug> <filename>          Attach a manually downloaded file to a managed mod

  --- Own mods (JARs you build yourself) ---
  add_own <name> <build-folder> [pattern ...]
                                  {{mc}} in the folder or a pattern means the profile's
                                  Minecraft version (see README_OwnMods.md)
                                  Register a mod you build yourself. <build-folder> is where
                                  the finished JARs land (Gradle: <project>/build/libs).
                                  Every 'upgrade' copies the most recently built matching JAR
                                  into the mods folder if it's new, and deletes the old copy.
                                  -sources/-javadoc/-dev JARs are always ignored. Patterns
                                  (quote them) narrow the choice: 'mymod-*.jar' includes,
                                  '!*_test*' excludes. Run it again with the same name to
                                  change the folder or patterns (e.g. after a MC version
                                  switch moved your build to another folder).
  remove_own <name>               Unregister it and delete its copy in the mods folder
                                  (the build folder is never touched)
  upgrade <name>                  Copy just that own mod's newest build

  --- Resource packs ---
  add_rp <slug> [slug2 ...]       Add one or more resource packs by Modrinth slug
  remove_rp <slug>                Remove a resource pack (also deletes the file)
  add_manual_rp <filename> [name] Register a manual resource pack (name defaults to filename)
  remove_manual_rp <name|filename>  Unregister a manual resource pack (file NOT deleted)
  update_manual_rp <name|filename> <new_filename>
                                  Swap in a newer file placed in the resourcepacks folder
  legacy_on_rp <slug> <v1> [v2 ...]  Set legacy fallback version(s) for a resource pack
  legacy_off_rp <slug>            Clear legacy mode, delete legacy file, re-upgrade to current
  link_rp <slug> <filename>       Attach a manually downloaded file to a managed RP

  --- Shader packs ---
  add_sp <slug> [slug2 ...]       Add one or more shader packs by Modrinth slug
  remove_sp <slug>                Remove a shader pack (file deleted, .txt config quarantined)
  add_manual_sp <filename> [name] Register a manual shader pack (name defaults to filename)
  remove_manual_sp <name|filename>  Unregister a manual shader pack (file NOT deleted)
  update_manual_sp <name|filename> <new_filename>
                                  Swap in a newer file placed in the shaderpacks folder
                                  (the .txt config sidecar, if any, is renamed along with it)
  legacy_on_sp <slug> <v1> [v2 ...]  Set legacy fallback version(s) for a shader pack
  legacy_off_sp <slug>            Clear legacy mode, delete legacy file, re-upgrade to current
  link_sp <slug> <filename>       Attach a manually downloaded file to a managed SP

  --- Datapacks ---
  add_dp <slug> [slug2 ...]       Add one or more datapacks by Modrinth slug (kept in
                                  depot/Datapacks — datapacks are per-world, so there's
                                  no live folder for them)
  remove_dp <slug>                Remove a datapack (also deletes its depot file)
  add_manual_dp <filename> [name] Register a manual datapack (never touched by upgrade)
  remove_manual_dp <name|filename>  Unregister a manual datapack (file is NOT deleted)
  update_manual_dp <name|filename> <new_filename>
                                  Swap in a newer file placed in the datapack depot folder
  legacy_on_dp <slug> <v1> [v2 ...]  Set legacy fallback version(s) for a datapack
  legacy_off_dp <slug>            Clear legacy mode, delete legacy file, re-upgrade to current
  link_dp <slug> <filename>       Attach a manually downloaded file to a managed datapack

  --- Global legacy fallback (all categories) ---
  legacy_on_global <v1> [v2 ...]  Set the profile-wide fallback list — tried before any
                                  per-entry legacy list, for every mod/pack that's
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

  --- Patch mode (your own band-aid file, all categories) ---
  link_patch <slug> <filename>    Like 'link', but also marks it PATCHED: while Modrinth has
                                  nothing for the current MC version, upgrade keeps this file
                                  (instead of deleting it / trying legacy). The first official
                                  release replaces it and clears the flag. Reported in the
                                  upgrade summary under 🩹.
  link_patch_rp / link_patch_sp / link_patch_dp <slug> <filename>
                                  Same for resource / shader / datapacks
  patch_on <slug>                 Mark the already-linked file as PATCHED (if you used plain
                                  'link' and forgot the patch variant)
  patch_off <slug>                Clear the PATCHED flag; file stays, next upgrade handles it
                                  normally

  --- Condemn (your own fix for a version with a bug, all categories) ---
  condemn <slug> <filename>       Use your fixed file instead of the installed version.
                                  The file must already be in the entry's folder. When a
                                  new version appears, upgrade asks: [I]nstall it,
                                  [C]ondemn it too, or [S]kip for now. Installing moves
                                  your file to quarantine; the next upgrade asks whether
                                  to delete it, which lifts the condemn.
  condemn <slug>                  The installed new version is bad too: delete it, bring
                                  your file back from quarantine and condemn that version
  uncondemn <slug>                Lift the condemn now (your file goes to quarantine)
                                  and download the current version

  --- Freeze / unload / clear ---
  freeze <slug|all>               Pin: keep the current file, skip updating it
  unfreeze <slug|all>             Resume normal updating
  unload <slug|all>               Move the file into the depot; still upgraded/frozen/
                                  chosen normally, flagged with 📦 in the upgrade summary.
                                  Doesn't apply to datapacks — they already live in the depot.
  load <slug|all>                 Move the file back from the depot; no update check
  clear <slug|all|mods|rp|sp|dp>  Delete mod files; quarantine resource/shader/data packs
                                  (incl. the shader .txt config). 'all' covers everything.

  --- Shelf / unshelf (whole profile) ---
  shelf                           Park the whole profile: loads every unloaded entry back
                                  out of the depot, offers to 'clear all' so the install's
                                  folders are left empty, then marks it shelved. The config
                                  is kept in full. 'upgrade' (and set-version /
                                  upgrade_chooseall / upgrade_masterchoose) is then blocked
                                  with an error; every other command warns and requires
                                  typing 'continue' to proceed.
  unshelf                        Clear the shelved flag, resume normal operation.

  --- Manual version selection ---
  choose <slug>                   Flag a mod: you will be prompted to pick a version
                                  whenever a new release appears on Modrinth
  unchoose <slug>                 Remove the flag, resume auto-updating
  unchoose_all                    Remove the choose flag from every mod
  upgrade_chooseall               Re-show the version picker for every choose-flagged mod,
                                  regardless of whether a new version has appeared —
                                  useful when you want to switch to a specific alpha/beta
  upgrade_masterchoose            Show the version picker for every mod (not just
                                  choose-flagged). Picking a non-installed version
                                  automatically enables choose on that mod. Skipping
                                  or picking the already-installed version does nothing.

  help                            Show this help text

Notes:
  - 'scan' is how you adopt a folder that already had mods/packs in it before this
    script was involved. It never moves, renames or deletes anything — it only writes
    config entries pointing at the files that are already there, with 'file' set and
    'pending' cleared, so the next 'upgrade' replaces one only if Modrinth has a newer
    version. Slugs are validated against Modrinth as you type them (a typo re-prompts
    instead of being written to the config). Entering a slug that's already registered
    links the file to that entry instead of creating a duplicate.
  - Only loose files are scanned (.jar for mods, .zip for packs/datapacks). Folder-style
    shaderpacks are ignored — the rest of the script assumes an entry's file is a single
    file it can delete or move.
  - 'config <preset>' reads Presets/Clients/<preset>.json (next to this script) and
    registers every slug listed under its "mods" / "resourcepacks" / "shaderpacks" /
    "datapacks" keys — same as running 'add'/'add_rp'/'add_sp'/'add_dp' once per slug.
    The preset name is matched case-insensitively against filenames in that folder.
    It never re-registers an already-added slug. Afterwards it asks, once per
    category, for any extra mods/resourcepacks/shaderpacks/datapacks to add by hand
    (space-separated slugs, Enter to skip each), prints a summary of everything
    added/skipped, and offers "Upgrade now? [Y/n]" (Enter = yes) to download it all
    immediately. See Presets/Clients/README.md for the file format.
  - 'add'/'add_rp'/'add_sp'/'add_dp' all accept multiple slugs in one call
    (e.g. 'add sodium lithium fabric-api') — just separate them with spaces, the
    same way you'd pass any other multiple command-line arguments. Each command
    prints a summary of what was added/already-registered, then asks "Upgrade
    now? [Y/n]" (Enter = yes) if anything new was added.
  - 'upgrade <slug>' upgrades just that one mod/resourcepack/shaderpack/datapack —
    everything else in the profile is left untouched. Plain 'upgrade' (no slug) does all.
  - Datapacks are per-world, not per-install, so they're never placed in a live game
    folder — the depot's Datapacks subfolder IS the managed copy. Copy it into a
    world's datapacks folder yourself. Updated datapacks get a loud 🔔 callout (and a
    final reminder line) in the upgrade summary, since a file change there is easy to miss.
  - The depot folder (used for 'unload'/'load') is split into a Shelf subfolder
    (unloaded mod/pack files) and a Datapacks subfolder. Both are created automatically,
    and any files left over from the old flat depot layout are swept into Shelf.
  - Frozen entries keep their current file and are listed (with ❄) in the upgrade summary.
  - 'clear' deletes mod JARs (re-downloaded on next upgrade unless frozen) and MOVES
    resource/shader pack files into the quarantine folder. Shader .txt configs are
    quarantined too, never deleted.
  - If a file of the same name already exists in quarantine, the incoming dupe goes
    into a Dupes_HH_mm_ss subfolder (24h clock) so the existing file is preserved.
  - 'link' lets you point a managed entry at a file you downloaded by hand, so you can
    freeze it without registering a separate manual item.
  - 'unload' moves an entry's file into the depot folder (separate from quarantine).
    It keeps freezing/upgrading/choosing working as normal — 'upgrade' just downloads
    into the depot instead of the active folder — and is flagged with 📦 in the
    summary and 'list'. 'load' moves the file back to its active folder but performs
    no update check. Freeze and unload are independent and can be combined.
  - 'shelf' is a whole-profile flag, unlike freeze/unload which target one entry (or
    'all'). It's for an install you're parking but whose config you want to keep, so it
    tidies up on the way out: every unloaded entry is loaded back out of the depot first
    (leaving the depot's Shelf folder empty and the profile in one place), then it offers
    to run 'clear all' — mod JARs deleted, resource/shader/data packs quarantined — and
    you can decline to keep the files. Either way the config survives intact, so
    'unshelf' + 'set-version' + 'upgrade' rebuilds the install on a newer Minecraft
    version later. While shelved, 'upgrade' always errors out; every other
    command (except 'list'/'help'/'shelf'/'unshelf') prints a warning and requires
    typing 'continue' at the prompt, so accidental changes to a parked profile need a
    deliberate confirmation.
  - choose-flagged mods are listed with ✎ in the upgrade summary, always.
    Skipping a version (Enter or -1) remembers that version — no re-prompt until
    something newer is uploaded. 'upgrade_chooseall' overrides this memory.
  - Mods unavailable for the current version are removed and retried each upgrade.
  - If a mod has a legacy fallback set, upgrade tries the legacy version before giving up.
  - Resource/shader packs unavailable for the current version are kept and marked OUTDATED.
  - Slugs are the last part of the Modrinth URL, e.g. 'sodium' or 'complementary-reimagined'.
  - Config file is Mcmods_<profile>.json next to this script, e.g. 'main' → Mcmods_main.json.
""")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _available_profiles():
    names = []
    for p in SCRIPT_DIR.glob("Mcmods_*.json"):
        stem = p.stem  # "Mcmods_<profile>"
        if stem.startswith("Mcmods_server"):
            continue
        names.append(stem[len("Mcmods_"):])
    return sorted(names)


# Every recognized command — used to spot the common mistake of typing a
# command as the first argument and forgetting the profile in front of it.
_ALL_COMMANDS = {
    "init", "scan", "upgrade", "upgrade_chooseall", "upgrade_masterchoose", "set-version", "config", "list",
    "add", "remove", "add-manual", "remove-manual", "update-manual", "legacy_on", "legacy_off", "choose", "unchoose",
    "unchoose_all", "link", "add_own", "remove_own",
    "add_rp", "remove_rp", "add_manual_rp", "remove_manual_rp", "update_manual_rp", "link_rp",
    "legacy_on_rp", "legacy_off_rp",
    "add_sp", "remove_sp", "add_manual_sp", "remove_manual_sp", "update_manual_sp", "link_sp",
    "legacy_on_sp", "legacy_off_sp",
    "add_dp", "remove_dp", "add_manual_dp", "remove_manual_dp", "update_manual_dp", "link_dp",
    "legacy_on_dp", "legacy_off_dp",
    "legacy_on_global", "legacy_off_global", "legacy_on_global_rc",
    "link_patch", "link_patch_rp", "link_patch_sp", "link_patch_dp", "patch_on", "patch_off", "condemn", "uncondemn",
    "freeze", "unfreeze", "unload", "load", "clear",
    "shelf", "unshelf",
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
                print(f"Usage: python Mcmods.py <profile> {profile} [args...]")
                print(f"Example: python Mcmods.py main {profile}")
            else:
                print(f"Usage: python Mcmods.py {profile} <command> [args...]")
            print("Run 'python Mcmods.py help' for the full command list.")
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
            print("'init' creates one profile at a time: python Mcmods.py <profile> init")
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

    CONFIG_FILE = SCRIPT_DIR / f"Mcmods_{profile}.json"

    if cmd == "init":
        cmd_init()
        return

    if not CONFIG_FILE.exists():
        print(f"No config found for profile '{profile}' (expected {CONFIG_FILE.name}).")
        available = _available_profiles()
        if available:
            print(f"Available profiles: {', '.join(available)}")
        print(f"Run 'python Mcmods.py {profile} init' to create it, or check for typos.")
        sys.exit(1)

    config = load_config()
    migrate_depot_layout(config)
    _migrate_manual_entries(config)
    _migrate_legacy_fields(config)
    _migrate_own_dirs(config)

    _UPGRADE_CMDS = {"upgrade", "upgrade_chooseall", "upgrade_masterchoose", "set-version"}
    _SHELF_EXEMPT_CMDS = {"list", "help", "shelf", "unshelf"}

    if config.get("shelved") and len(sys.argv) > 1 and any(a.lower() in ("-pm", "--all-profiles") for a in sys.argv) \
            and cmd not in _SHELF_EXEMPT_CMDS:
        print("Skipped - this profile is shelved.")
        return

    if config.get("shelved"):
        if cmd in _UPGRADE_CMDS:
            print(f"✗  This profile is SHELVED — '{cmd}' is blocked. Run 'unshelf' first.")
            sys.exit(1)
        elif cmd not in _SHELF_EXEMPT_CMDS:
            print("⚠  This profile is SHELVED.")
            print(f"You're about to run '{cmd}' on a shelved profile — this is usually unintentional.")
            resp = input("Type 'continue' to proceed anyway, or press Enter to abort: ").strip().lower()
            if resp != "continue":
                print("Aborted.")
                return

    # These move or delete files straight away, so ask first if the game is running.
    if cmd in {"upgrade_chooseall", "upgrade_masterchoose", "remove", "remove_own", "update-manual", "legacy_off", "link", "link_patch", "clear", "condemn", "uncondemn", "remove_rp", "remove_sp", "update_manual_rp", "update_manual_sp", "legacy_off_rp", "legacy_off_sp", "link_rp", "link_sp", "link_patch_rp", "link_patch_sp", "unload", "load", "shelf", "unshelf"} and not _guard(config):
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
        "unload": cmd_unload,
        "load": cmd_load,
        "remove_rp": cmd_remove_rp,
        "remove_manual_rp": cmd_remove_manual_rp,
        "legacy_off_rp": cmd_legacy_off_rp,
        "remove_sp": cmd_remove_sp,
        "remove_manual_sp": cmd_remove_manual_sp,
        "legacy_off_sp": cmd_legacy_off_sp,
        "remove_dp": cmd_remove_dp,
        "remove_manual_dp": cmd_remove_manual_dp,
        "legacy_off_dp": cmd_legacy_off_dp,
    }
    if cmd in multi:
        if not rest:
            print(f"Usage: python Mcmods.py {profile} {cmd} <name> [name2 ...]")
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
        if len(rest) < 1:
            print(f"Usage: python Mcmods.py {profile} set-version <version>")
            sys.exit(1)
        cmd_set_version(config, rest[0])
    elif cmd == "config":
        if len(rest) < 1: print(f"Usage: python Mcmods.py {profile} config <preset>"); sys.exit(1)
        cmd_config(config, rest[0])
    elif cmd == "list":
        cmd_list(config)
    elif cmd == "scan":
        cmd_scan(config)

    # Mods
    elif cmd == "add":
        if len(rest) < 1: print(f"Usage: python Mcmods.py {profile} add <slug> [slug2 ...]"); sys.exit(1)
        cmd_add(config, rest)
    elif cmd == "add-manual":
        if len(rest) < 1: print(f"Usage: python Mcmods.py {profile} add-manual <filename> [name]"); sys.exit(1)
        cmd_add_manual(config, rest[0], rest[1] if len(rest) > 1 else None)
    elif cmd == "update-manual":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} update-manual <name|filename> <new_filename>"); sys.exit(1)
        cmd_update_manual(config, rest[0], rest[1])
    elif cmd == "legacy_on":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} legacy_on <slug> <version1> [version2 ...]"); sys.exit(1)
        cmd_legacy_on(config, rest[0], rest[1:])
    elif cmd == "condemn":
        if not rest or len(rest) > 2:
            print(f"Usage: python Mcmods.py {profile} condemn <slug> [filename]")
            sys.exit(1)
        cmd_condemn(config, rest[0], rest[1] if len(rest) > 1 else None)
    elif cmd == "unchoose_all":
        cmd_unchoose_all(config)
    elif cmd == "link":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} link <slug> <filename>"); sys.exit(1)
        cmd_link(config, rest[0], rest[1])
    elif cmd in ("link_patch", "link_patch_rp", "link_patch_sp", "link_patch_dp"):
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} {cmd} <slug> <filename>"); sys.exit(1)
        link_fn = {"link_patch": cmd_link, "link_patch_rp": cmd_link_rp,
                   "link_patch_sp": cmd_link_sp, "link_patch_dp": cmd_link_dp}[cmd]
        link_fn(config, rest[0], rest[1], patch=True)
    elif cmd == "add_own":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} add_own <name> <build-folder> [pattern ...]"); sys.exit(1)
        cmd_add_own(config, rest[0], rest[1], rest[2:])

    # Resource packs
    elif cmd == "add_rp":
        if len(rest) < 1: print(f"Usage: python Mcmods.py {profile} add_rp <slug> [slug2 ...]"); sys.exit(1)
        cmd_add_rp(config, rest)
    elif cmd == "add_manual_rp":
        if len(rest) < 1: print(f"Usage: python Mcmods.py {profile} add_manual_rp <filename> [name]"); sys.exit(1)
        cmd_add_manual_rp(config, rest[0], rest[1] if len(rest) > 1 else None)
    elif cmd == "update_manual_rp":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} update_manual_rp <name|filename> <new_filename>"); sys.exit(1)
        cmd_update_manual_rp(config, rest[0], rest[1])
    elif cmd == "link_rp":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} link_rp <slug> <filename>"); sys.exit(1)
        cmd_link_rp(config, rest[0], rest[1])
    elif cmd == "legacy_on_rp":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} legacy_on_rp <slug> <version1> [version2 ...]"); sys.exit(1)
        cmd_legacy_on_rp(config, rest[0], rest[1:])

    # Shader packs
    elif cmd == "add_sp":
        if len(rest) < 1: print(f"Usage: python Mcmods.py {profile} add_sp <slug> [slug2 ...]"); sys.exit(1)
        cmd_add_sp(config, rest)
    elif cmd == "add_manual_sp":
        if len(rest) < 1: print(f"Usage: python Mcmods.py {profile} add_manual_sp <filename> [name]"); sys.exit(1)
        cmd_add_manual_sp(config, rest[0], rest[1] if len(rest) > 1 else None)
    elif cmd == "update_manual_sp":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} update_manual_sp <name|filename> <new_filename>"); sys.exit(1)
        cmd_update_manual_sp(config, rest[0], rest[1])
    elif cmd == "link_sp":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} link_sp <slug> <filename>"); sys.exit(1)
        cmd_link_sp(config, rest[0], rest[1])
    elif cmd == "legacy_on_sp":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} legacy_on_sp <slug> <version1> [version2 ...]"); sys.exit(1)
        cmd_legacy_on_sp(config, rest[0], rest[1:])

    # Datapacks
    elif cmd == "add_dp":
        if len(rest) < 1: print(f"Usage: python Mcmods.py {profile} add_dp <slug> [slug2 ...]"); sys.exit(1)
        cmd_add_dp(config, rest)
    elif cmd == "add_manual_dp":
        if len(rest) < 1: print(f"Usage: python Mcmods.py {profile} add_manual_dp <filename> [name]"); sys.exit(1)
        cmd_add_manual_dp(config, rest[0], rest[1] if len(rest) > 1 else None)
    elif cmd == "update_manual_dp":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} update_manual_dp <name|filename> <new_filename>"); sys.exit(1)
        cmd_update_manual_dp(config, rest[0], rest[1])
    elif cmd == "link_dp":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} link_dp <slug> <filename>"); sys.exit(1)
        cmd_link_dp(config, rest[0], rest[1])
    elif cmd == "legacy_on_dp":
        if len(rest) < 2: print(f"Usage: python Mcmods.py {profile} legacy_on_dp <slug> <version1> [version2 ...]"); sys.exit(1)
        cmd_legacy_on_dp(config, rest[0], rest[1:])
    elif cmd == "legacy_on_global":
        if len(rest) < 1: print(f"Usage: python Mcmods.py {profile} legacy_on_global <version1> [version2 ...]"); sys.exit(1)
        cmd_legacy_on_global(config, rest)
    elif cmd == "legacy_off_global":
        cmd_legacy_off_global(config)
    elif cmd == "legacy_on_global_rc":
        cmd_legacy_on_global_rc(config, rest)

    # Freeze / clear

    # Shelf / unshelf
    elif cmd == "shelf":
        cmd_shelf(config)
    elif cmd == "unshelf":
        cmd_unshelf(config)

    else:
        print(f"Unknown command: '{cmd}'")
        print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
