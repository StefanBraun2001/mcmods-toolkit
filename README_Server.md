# Minecraft Server Mod Manager — README

**Script:** `Mcmods_server.py` — **Version:** R_1.12 (2026-12-11)

This is the **server** variant of the mod manager: it downloads the mods and datapacks you want to run on a Minecraft server from [Modrinth](https://modrinth.com) into a download folder of your choosing, ready to be copied onto the server (or symlinked into it). Unlike the game-profile manager (`Mcmods.py`, see [README.md](README.md)), it has no concept of resource packs or shader packs, and it doesn't touch your actual server installation directly — it's an intermediate staging folder that you move into place yourself.

---

## Requirements

- **Python 3.10 or newer** — download from [python.org](https://www.python.org/downloads/)
- No extra packages needed — the script uses only Python's built-in libraries.

---

## Optional: PowerShell Shortcuts

If you use PowerShell on Windows, `Install-PowerShellIntegration.ps1` (next to this script) adds a `Minecraft_server` function to your PowerShell profile — one installer covers both this script and `Mcmods.py`. Afterwards, `Minecraft_server <command> [args...]` (e.g. `Minecraft_server upgrade`) prompts you for which server profile to use, remembering your last choice as the default (`Minecraft_server setdefault <profile>` to set one explicitly). See [README.md](README.md#optional-powershell-shortcuts) for the full details, including where the remembered default is stored.

> **Requires PowerShell 7 or newer** (`pwsh`) — both to run the installer and to actually use `Minecraft_server` afterward. Windows PowerShell 5.1 (the one built into Windows) uses a different profile file and won't have the function available. See [README.md](README.md#optional-powershell-shortcuts) for how to install PowerShell 7+.

The same installer can also optionally add a `Minecraft_backup` function for world-save backups — unrelated to this server script, but installed the same way. See [README_Backup.md](README_Backup.md).

---

## Profiles

One script (`Mcmods_server.py`) manages any number of servers — "profiles" — each with its own mod/datapack set and its own download folder, so mods for different servers never mix. Every command takes the profile name as its first argument:

```
python Mcmods_server.py <profile> <command> [args...]
```

For example `python Mcmods_server.py survival upgrade` or `python Mcmods_server.py creative list`.

- Each profile's settings and tracked mods live in their own `Mcmods_server_<profile>.json` file next to the script.
- Each profile has its own download directory, chosen when you run `init` — give each profile a different folder to keep servers isolated.
- **Creating a profile:** run `python Mcmods_server.py <profile> init` — see [First-Time Setup](#first-time-setup) below.
- **Deleting a profile:** just delete its `Mcmods_server_<profile>.json` file (and its download folder, if you want the downloaded files gone too). There's no dedicated delete command.
- **Typos:** if you run a command against a profile whose config doesn't exist yet, the script tells you so and lists the profiles it did find, instead of failing with a cryptic error.

---

## First-Time Setup

Open a terminal (Command Prompt or PowerShell on Windows), navigate to the folder where you put the script, and run:

```
python Mcmods_server.py <profile> init
```

Replace `<profile>` with a short name for this server, e.g. `survival` or `creative`.

The script will ask you a few questions:

| Question | What to enter |
|---|---|
| Minecraft version | e.g. `1.21.4` |
| Mod loader | e.g. `fabric` or `forge` |
| Download directory | Full path to a folder where mods/datapacks for this server should be downloaded (e.g. `C:\MC_Server_Survival`) |

A config file (`Mcmods_server_<profile>.json`) is created next to the script, and the download directory is created if it doesn't already exist. **Don't delete the config file** — it tracks everything (and deleting it is also how you remove the profile, see [Profiles](#profiles)).

Once the config is written, `init` offers two more steps:

1. **"Scan that folder now and register what's already in it?"** (Enter = yes) — adopts files that are already in the download directory. See [Adopting an Existing Folder](#adopting-an-existing-folder-scan) below.
2. **Extra slugs to add by hand**, for mods and datapacks — the same prompt `config <preset>` uses. Press Enter to skip. If you added anything, it then offers `Upgrade now? [Y/n]`.

Both are optional; pressing Enter through them leaves you with an empty profile you can fill in later with `add`, `config` or `scan`.

---

## Adopting an Existing Folder (`scan`)

If the download directory already has mods or datapacks in it — say you were managing that server by hand before — `scan` adopts them:

```
python Mcmods_server.py <profile> scan
```

It's offered automatically at the end of `init`, and available any time afterwards — which matters, because `init` refuses to run once a config exists, so `scan` is the only way to adopt files you drop into the folder later.

**`scan` never moves, renames or deletes anything.** It only writes config entries pointing at files that are already on disk. It asks about every `.jar` and `.zip` it finds:

| You type | What happens |
|---|---|
| A **Modrinth slug** | The file becomes a managed entry. Checked against Modrinth right away — a typo re-prompts instead of being saved. |
| **Enter** (empty) | Registered as a **manual** entry: it shows up in `list` but `upgrade` never touches it. Same as `add-manual` / `add_manual_dp`. |
| `skip` | Left completely alone and unmanaged. |

Since mods and datapacks share one download folder here, every file you don't skip is then asked **mod or datapack** — `.jar` defaults to mod, `.zip` to datapack, and Enter accepts the default.

For each file you gave a slug to, it then asks three more follow-ups. **All of them default to no — press Enter to accept:**

| Prompt | Effect if you say yes |
|---|---|
| Freeze it? | Keeps this exact file forever, skips updates ([Freezing](#freezing-a-mod-or-datapack)) |
| Pick versions by hand (choose)? | Prompts you to pick a version on every upgrade ([Manual Version Selection](#manual-version-selection-advanced)) |
| Legacy fallback MC version | Type one or more versions, space-separated, e.g. `1.21.1` or `26.3-rc-1 1.21.1`, to try (in that order) if the current one isn't available ([Legacy Fallback](#legacy-fallback)) |

There's no freeze/choose/legacy prompt for manual entries — a manual entry is just a filename with no Modrinth project behind it, so there's no version to pin, pick or fall back to.

Useful details:

- **Files already registered are reported and skipped**, so re-running `scan` after dropping a new mod into the folder only asks about the new file.
- **Entering a slug that's already registered links the file to that existing entry** instead of creating a duplicate — the same thing `link` does. The entry's existing freeze/choose/legacy flags are left alone.
- Entries created by `scan` have their file recorded and are **not** marked pending, so the next `upgrade` only replaces one if Modrinth actually has a newer version.
- **Anything you `skip`** is ignored completely — the file stays in the folder but won't appear in `list` and won't be managed.

---

## Everyday Use

### Update everything
```
python Mcmods_server.py <profile> upgrade
```
Downloads the latest version of every mod and datapack you have registered for that profile. Already up-to-date items are skipped.

**Missing files are re-fetched.** "Up to date" means the recorded version is still the newest one *and* its file is actually in the download folder. If you deleted or moved a file by hand, `upgrade` downloads the same version again and lists it as 🔁 **Redownloaded** (not a new release). This is intended behavior from R_1.9.2 on and matches the client script. Before R_1.9.2 the server script only compared filenames in its config and silently treated a missing file as up to date.

### Update just some mods or datapacks
```
python Mcmods_server.py <profile> upgrade <slug> [slug2 ...]
```
Checks and upgrades only the given slugs — everything else in the profile is left completely untouched. Works whether the slug is a mod or a datapack, and still respects that entry's FROZEN/CHOOSE flags.

### See what you have installed
```
python Mcmods_server.py <profile> list
```

### Get the mods onto your actual server

This script only fills the download directory you chose at `init` — it does not know where your server's actual `mods`/`world/datapacks` folders are. After `upgrade`, copy (or symlink) the downloaded files into your server install yourself.

---

## Command-Line Options

These can go anywhere on the line.

With the [PowerShell shortcut](#optional-powershell-shortcuts) it's the same, e.g. `Minecraft_server upgrade sodium lithium -wait`. With `-p` or `-pm` it doesn't ask for a profile. If you installed the shortcut before R_1.11, refresh it once with `.\Install-PowerShellIntegration.ps1 -Force`, otherwise PowerShell rejects the new options.

### Several names at once
```
python Mcmods_server.py <profile> upgrade sodium lithium
```
`upgrade`, `remove*`, `freeze`, `unfreeze`, `clear`, `choose*`, `unchoose*`, `legacy_off*`, `patch_on`, `patch_off` and `uncondemn` all take more than one name. Each is handled in turn; a name that doesn't exist is reported and the others still run (`upgrade` is the exception: it stops before changing anything). Put names with spaces in quotes.

### Several profiles: `-p` and `-pm`
```
python Mcmods_server.py -p survival,creative upgrade
python Mcmods_server.py -pm upgrade -wait
```
`-p` takes a comma-separated list and replaces the profile name; `-pm` means every profile. The command runs once per profile.

### Preview first: `-wait`
```
python Mcmods_server.py <profile> upgrade -wait
```
Looks everything up and shows the normal summary of what would happen, without downloading, deleting or saving anything. Then it asks `Apply these changes now? [y/N]`. Choose-flagged entries only ask for a version after you've said yes. It works with every command that ends in an upgrade (`upgrade`, `set-version`, `add*`, `config`, `legacy_on_global`, `legacy_on_global_rc`, `add_own`); with `set-version`, the new version is only saved if you apply.

### While the server is running
Commands that move or delete files first check whether the server is using this profile's folders:

```
[R] check again   [A] abort   [I] ignore and try anyway:
```

An upgrade switches to `-wait` by itself, so you see the preview first and only decide when it would actually change something. A running server holds a lock on `<world>/session.lock`. The check only applies when the download folder is a server's `mods` folder (or the server folder itself), i.e. there's a `server.properties` there or one level up. For a separate staging folder there's nothing to check, and a server on another PC can't be detected.

---

## Adding and Removing Things

The script uses **Modrinth slugs** to identify mods and datapacks. The slug is the last part of the Modrinth URL.

> Example: `https://modrinth.com/mod/lithium` → slug is `lithium`

### Mods
```
python Mcmods_server.py <profile> add <slug> [slug2 ...]
python Mcmods_server.py <profile> remove <slug>
```

### Datapacks
```
python Mcmods_server.py <profile> add_dp <slug> [slug2 ...]
python Mcmods_server.py <profile> remove_dp <slug>
```

Datapacks are looked up on Modrinth using the `datapack` loader, independent of your mod loader.

`add` / `add_dp` both accept **more than one slug** — just list them separated by spaces, the normal way command-line arguments work. Each command prints a summary of what was added vs. already registered, then asks:

```
Upgrade now? [Y/n]:
```

Press Enter (or `y`) to download everything you just added right away, or `n` to just register it and run `upgrade` yourself later.

---

## Batch-Adding via Presets

If you regularly set up the same bundle of mods/datapacks on new server profiles, save that bundle as a **preset** and apply it in one command instead of running `add` over and over:

```
python Mcmods_server.py <profile> config Performance_full
```

This looks for `Performance_full.json` in the `Presets\Servers` folder next to the script — the match is **case-insensitive**, so `config performance_full` finds the same file. Every slug listed in it gets registered (same as running `add` / `add_dp` once per entry); nothing already registered is touched twice, and nothing is downloaded yet.

Once the preset's entries are registered, `config` asks once per category:

```
Add anything else by hand before downloading? (space-separated slugs, Enter to skip each)
  Extra mods:
  Extra datapacks:
```

so you can top up the bundle — mods or datapacks — without separate `add`/`add_dp` calls. Press Enter on either line to skip that category. It then prints a summary of everything added/skipped and asks:

```
Upgrade now? [Y/n]:
```

Press Enter (or `y`) to download everything right away, or `n` to run `upgrade` yourself whenever you're ready.

A preset file looks like this:

```json
{
  "mods":      ["lithium"],
  "datapacks": ["terralith"]
}
```

Either category can be omitted or left empty (no `resourcepacks` / `shaderpacks` here — the server variant doesn't support those). See `Presets\Servers\README.md` (and the included `Example.json`) for the full format and how to create your own.

---

## Manually Downloaded Files

For mods/datapacks that aren't on Modrinth, register them so the script knows about them without touching them:

```
python Mcmods_server.py <profile> add-manual <filename> [name]       # Mods
python Mcmods_server.py <profile> add_manual_dp <filename> [name]    # Datapacks
```

The optional `[name]` labels the entry independently of its filename (defaults to the filename) — see [Updating a manual entry](#updating-a-manual-entry) below for why that matters.

Use `remove-manual` / `remove_manual_dp <name-or-filename>` to unregister them. The file itself is never deleted by these commands.

Registering a lot of them at once is easier with [`scan`](#adopting-an-existing-folder-scan) — pressing Enter at its slug prompt registers that file as a manual entry and also asks for a name.

### Updating a manual entry

`upgrade` never touches manual entries — there's no Modrinth project behind them to check. If you've downloaded a newer version by hand, copy the new file into the download folder yourself, then point the entry at it:

```
python Mcmods_server.py <profile> update-manual <name-or-filename> <new_filename>       # Mods
python Mcmods_server.py <profile> update_manual_dp <name-or-filename> <new_filename>    # Datapacks
```

The new file must already be sitting in the download folder — this only updates the script's record and deletes the old file, it doesn't fetch anything itself. The entry keeps its name; only the tracked filename changes.

You can also attach a manually downloaded file to an already-managed entry so the script tracks it (e.g. so you can `freeze` it):

```
python Mcmods_server.py <profile> link <slug> <filename>
python Mcmods_server.py <profile> link_dp <slug> <filename>
```

If the file is your own stand-in for a version the author hasn't released yet, link it with `link_patch` instead — see [Patched Files](#patched-files-using-your-own-jar-until-the-author-updates) below.

---

## Patched Files (Using Your Own JAR Until the Author Updates)

When a new Minecraft version drops and a mod's author takes a while to update, you can supply your own working file (e.g. a jar you patched or rebuilt yourself, or a build from the author's GitHub) and mark it **PATCHED**:

```
python Mcmods_server.py <profile> link_patch <slug> <filename>
python Mcmods_server.py <profile> link_patch_dp <slug> <filename>
```

Put the file into the download folder first (same as `link`). If you already used plain `link` and forgot the patch variant, mark the linked file afterwards — works for mods and datapacks alike, like `freeze`:

```
python Mcmods_server.py <profile> patch_on <slug>
python Mcmods_server.py <profile> patch_off <slug>
```

What `upgrade` does with a patched entry:

- **Modrinth has a release for your MC version** → it's installed, your patched file is replaced, and the flag is cleared. For choose-flagged entries you get the version picker instead, and the flag is cleared once you pick one.
- **Nothing for your MC version** → your file is left alone. No deleting, no PENDING, and legacy fallback (per-entry or global) is skipped — your patch wins over a legacy download.
- Either way, the upgrade summary gets a 🩹 **Patched** block saying which happened. If the patched file has gone missing from the folder, that's flagged there too.

`patch_off` only clears the flag — the file stays, and the next `upgrade` treats the entry like any other one. `clear` also drops the flag, since the file is gone afterwards. The difference to `freeze`: a frozen entry is never checked at all, a patched one is checked on every `upgrade` and lets go on its own.

---

## Condemning a Buggy Version (Your Own Fix)

Use this when the current version of a mod or datapack has a bug that you have fixed yourself. **Condemn** is a stopgap: your fixed file is used instead of the buggy version, and the script asks before anything newer replaces it.

Put the fixed file into the download folder, then:

```
python Mcmods_server.py <profile> condemn <slug> <filename>
```

The downloaded buggy file is deleted (Modrinth can always supply it again), and its version is remembered as condemned.

**While nothing new is out**, `upgrade` keeps your file and lists it under ⛔ **Condemned**.

**When Modrinth has a version you haven't condemned**, `upgrade` asks:

| Answer | What happens |
|---|---|
| `I` (install) | The new version is installed and your file is moved to a folder next to the download folder, named like it plus `_Quarantine` (set `"quarantine_dir"` in the profile's config to use another one). |
| `C` (condemn) | That version is condemned as well; you keep your file. |
| `S` or Enter (skip) | Nothing changes; you're asked again on the next `upgrade`. |

**After installing**, the new version is on trial (`list` shows **CONDEMNED-TRIAL**). The next `upgrade` asks whether to delete the quarantined file:

- **Yes** deletes it and lifts the condemn. The entry updates normally again.
- **No** (the default) keeps it, and you're asked again next time.

**If the new version is just as broken**, condemn it again, without naming a file:

```
python Mcmods_server.py <profile> condemn <slug>
```

The installed new version is deleted, your file comes back from quarantine, and that version is condemned too.

To drop a condemn at any other time:

```
python Mcmods_server.py <profile> uncondemn <slug>
```

Your file goes to quarantine and the current version is downloaded.

Good to know:

- Your own file is never deleted by `remove`, `clear`, `uncondemn` or by linking a newer fix; it goes to quarantine. The only thing that deletes it is answering **Yes** to the question above.
- `clear` keeps the condemn: your file waits in quarantine and the next `upgrade` puts it back.
- To swap in a better fix, run `condemn <slug> <newfile>` again.
- `freeze` still wins (a frozen entry is not checked at all). Condemn wins over choose, patched and legacy fallback. After `set-version`, your file is kept while there's no release for the new version, and you're asked as soon as there is one.
- In a `-wait` preview nothing is asked or moved; the questions come after you apply.

**Condemn or patch?** [Patched files](#patched-files-using-your-own-jar-until-the-author-updates) are for a version that *doesn't exist yet*: the first official release replaces your file on its own. Condemn is for a version that *does* exist but is broken: nothing replaces your file without asking.

---

## Own Mods (Mods You Build Yourself)

If you build a mod yourself, you can link its build folder to a profile, and `upgrade` copies the newest JAR into your download folder whenever there's a new build:

```
python Mcmods_server.py <profile> add_own MyMod "C:\Users\me\Projects\my-mod\26.4\build\libs"
python Mcmods_server.py <profile> remove_own MyMod
```

A folder in that path named after the profile's Minecraft version follows it when you `set-version`. How to lay out a project, patterns, version handling and all the details are in **[README_OwnMods.md](README_OwnMods.md)**.

---

## Switching Minecraft Version

```
python Mcmods_server.py <profile> set-version 1.21.5
```

Mods/datapacks without a release for the new version have their file **deleted** and are marked **PENDING**; they're retried automatically on the next `upgrade`. If you want one to fall back to an older working version instead, set up a legacy fallback first (see below).

### When a New Minecraft Version Has Just Dropped

Many authors publish builds tagged with a release candidate (e.g. `26.4-rc-2`) that work on the final release, and only add the real `26.4` tag days later. The usual routine:

1. **Probe the RC builds for everything at once.** `legacy_on_global_rc` asks Modrinth which release candidates of the new version exist, and sets all of them as the global legacy list, highest RC first:
   ```
   python Mcmods_server.py <profile> legacy_on_global_rc 26.4
   python Mcmods_server.py <profile> set-version 26.4
   ```
   Since the profile isn't on 26.4 yet, the first command only sets the list, and `set-version` then does the upgrade with it. Doing it in this order matters: an upgrade on the *old* version with the new RC list would fetch 26.4 RC builds for any mod that lacks an old-version release. If the profile is already on the new version, leave out the version (`legacy_on_global_rc`) and it upgrades right away. Add `--pre` to also include the pre-releases, after the RCs. If a newer RC comes out later, just run it again; it replaces the list.

   You can also type the list yourself with `legacy_on_global` (Modrinth names them `26.4-rc-2`, or `1.21.4-rc2` for the older numbering), but run that only *after* `set-version`, for the reason above.

   The real `26.4` release is always tried first; the RC tags only come into play for entries that don't have one yet. Those show as **LEGACY:26.4-rc-2** and switch to the real release on their own once it appears.
2. **Use your own JAR for mods that have no build at all** — drop the file in and mark it with `link_patch` or `patch_on` (see [Patched Files](#patched-files-using-your-own-jar-until-the-author-updates)). It's kept until Modrinth has a release, then replaced automatically.
3. **The RC list turns itself off.** After a full `upgrade` where every mod has a real release for the profile's version (none PENDING, patched or on LEGACY, and no errors), the global legacy list is removed and the summary says so. Frozen entries don't count, and neither do packs without any release, since those keep their file. A list set ahead of a version switch (`legacy_on_global_rc 26.4` while still on 26.3) is left alone until you've run `set-version`. `legacy_off_global` still removes it by hand. Per-entry lists work as before.

Keep in mind that a configured fallback list changes what happens when *nothing* is found: the file is deleted and the entry goes PENDING (see the caveat under [Legacy Fallback](#legacy-fallback)). A patched entry is exempt from this; it always keeps your file.

---

## Freezing a Mod or Datapack

Freezing keeps the currently installed file and skips it during upgrades:

```
python Mcmods_server.py <profile> freeze <slug|all>
python Mcmods_server.py <profile> unfreeze <slug|all>
```

Frozen items show up with a ❄ in the upgrade summary and in `list`.

---

## Legacy Fallback

If a mod/datapack hasn't been updated for your current Minecraft version yet, tell the script to fall back to one or more other versions automatically:

```
python Mcmods_server.py <profile> legacy_on <slug> 1.20.1
python Mcmods_server.py <profile> legacy_off <slug>

python Mcmods_server.py <profile> legacy_on_dp <slug> 1.20.1
python Mcmods_server.py <profile> legacy_off_dp <slug>
```

You can give more than one version, space-separated — they're tried in order, first to last, and the first one that actually has a release wins:

```
python Mcmods_server.py <profile> legacy_on <slug> 26.3-rc-2 26.3-rc-1 1.20.1
```

This is also useful right when a new Minecraft version drops: some mod authors publish a release-candidate-tagged build (e.g. `26.3-rc-1`) on Modrinth that works fine on the actual release, before the "real" `26.3`-tagged version shows up. Listing those RC tags ahead of a genuinely older version means the script tries the freshest, most-likely-to-be-correct option first.

The entry shows as **LEGACY:\<version>** in `list`/the upgrade summary — the version shown is whichever candidate actually ended up active. Once the mod/datapack author releases a version for your current Minecraft version, the script switches back automatically, and clears the configured legacy list for that entry (so if it goes unavailable again later, you'd run `legacy_on` again).

Running `legacy_off`/`legacy_off_dp` **deletes the legacy file** if it was still active and immediately runs `upgrade` to fetch the current version. If there's no active legacy file (e.g. `upgrade` already switched the entry to a current release on its own), it just clears the setting — nothing deleted, nothing re-downloaded.

**A caveat carried over from how this has always worked**: if none of the configured candidates have a release either, the existing file is deleted and the entry marked PENDING — it does not fall back to "just keep what's there." This only matters once a legacy fallback is actually configured for that entry.

### Global Legacy Fallback (Applies to Everything)

Instead of configuring `legacy_on`/`legacy_on_dp` for every entry by hand, you can set a profile-wide fallback list that applies to *every* mod and datapack that's unavailable for your current version:

```
python Mcmods_server.py <profile> legacy_on_global 26.3-rc-2 26.3-rc-1
python Mcmods_server.py <profile> legacy_off_global

python Mcmods_server.py <profile> legacy_on_global_rc [version] [--pre]   # fills the list with every RC Modrinth knows, highest first
```

**The global list always takes priority over any per-entry list** — its versions are tried first, in the order given, before falling through to whatever that specific entry has configured. So if the global list is `26.3-rc-2, 26.3-rc-1` and a mod's own list is `1.20.1`, the effective try-order for that mod is `26.3-rc-2, 26.3-rc-1, 1.20.1`.

This is the intended way to handle the release-candidate scenario above across a whole profile: set it once right after a new MC version drops, and every currently-unavailable mod/datapack automatically probes those RC tags without you touching each one individually. `list` shows the active global list at the top. A full `upgrade` removes the list once every mod has a real release — see [When a New Minecraft Version Has Just Dropped](#when-a-new-minecraft-version-has-just-dropped).

### Modrinth Request Throttling

Since legacy fallback can mean several extra Modrinth lookups per entry (one per candidate version tried), API calls are throttled client-side: a flat 2-second minimum gap between requests, and a rolling cap of 30 requests per 60-second window. A large profile's `upgrade` may take noticeably longer than before, especially right after a big Minecraft version bump when a lot of entries need extra candidate lookups at once. File downloads themselves aren't throttled (they go straight to Modrinth's CDN, a different host from the metadata API).

---

## Manual Version Selection (Advanced)

Pick a specific version yourself instead of always getting the latest:

```
python Mcmods_server.py <profile> choose <slug>          # Mods
python Mcmods_server.py <profile> choose_dp <slug>        # Datapacks
```

Whenever `upgrade` finds a new version, it shows a numbered list and lets you pick or skip. Skipping remembers that version — no re-prompt until something newer appears.

```
python Mcmods_server.py <profile> unchoose <slug>
python Mcmods_server.py <profile> unchoose_dp <slug>
```

Re-show the picker for every choose-flagged entry, or for everything regardless of flag:

```
python Mcmods_server.py <profile> upgrade_chooseall
python Mcmods_server.py <profile> upgrade_masterchoose
```

---

## Clearing Files

```
python Mcmods_server.py <profile> clear <slug>          # Clear one entry
python Mcmods_server.py <profile> clear mods            # Clear all mods
python Mcmods_server.py <profile> clear dp              # Clear all datapacks
python Mcmods_server.py <profile> clear all             # Clear everything
```

Deletes the files locally (nothing is quarantined — there's no quarantine folder in the server variant). Run `upgrade` afterwards to re-download non-frozen entries.

---

## Status Icons in the Upgrade Summary

| Icon / Label | Meaning |
|---|---|
| (listed normally) | Up to date |
| ❄ FROZEN | Skipped — you pinned this version |
| ⚠ PENDING | Not available for your MC version yet — will retry next upgrade |
| ⚠ LEGACY | Running a build for another MC version as a fallback — an older release or a release candidate (the label shows which) |
| ✎ CHOOSE | You manually selected a version for this entry |
| 🩹 PATCHED | Your own band-aid file — kept while nothing is on Modrinth for your version, replaced (and flag cleared) once there is |
| 🔁 REDOWNLOADED | Same version as before, but the file was missing from the download folder and got re-fetched — not a new release |
| ⬆ (Own mods block) | A newer build of one of your [own mods](#own-mods-mods-you-build-yourself) was copied from its build folder |
| ✗ | Something went wrong — error message shown next to it |

---

## Getting Help

```
python Mcmods_server.py help
```

---

## Tips

- Each config file (`Mcmods_server_<profile>.json`) is just a text file. You can open it with Notepad to see what's tracked, but avoid editing it by hand unless you know what you're doing.
- The script only uses Modrinth — mods/datapacks from CurseForge or other sites need to be added as manual entries. Mods you build yourself can be linked as [own mods](#own-mods-mods-you-build-yourself) instead.
- Resource packs and shader packs aren't a thing on the server side — this variant only handles mods and datapacks.
- This is a different tool from the game-profile manager (`Mcmods.py`) — see [README.md](README.md) for that one.
