# Minecraft Mod Manager — README

**Script:** `Mcmods.py` — **Version:** R_1.12 (2026-12-11)

This script automatically downloads and updates your Minecraft mods, resource packs, shader packs, and datapacks from [Modrinth](https://modrinth.com). Instead of hunting down updates manually, you just run one command and everything gets updated at once.

This covers the **game-profile** manager (`Mcmods.py`). If you're looking for the dedicated **server** mod/datapack manager, see [README_Server.md](README_Server.md) instead — it's a separate, simpler script.

---

## Requirements

- **Python 3.10 or newer** — download from [python.org](https://www.python.org/downloads/)
- No extra packages needed — the script uses only Python's built-in libraries.

---

## Optional: PowerShell Shortcuts

If you use PowerShell on Windows, `Install-PowerShellIntegration.ps1` (next to this script) adds `Minecraft` and `Minecraft_server` functions to your PowerShell profile.

> **Requires PowerShell 7 or newer** (`pwsh`), not the older Windows PowerShell 5.1 that ships built into Windows. This applies both when *running the installer* and every time afterward when *using* `Minecraft`/`Minecraft_server`/`Minecraft_backup` — they're added to the PowerShell 7 profile file specifically, so running them from a Windows PowerShell 5.1 window won't find them at all (Windows PowerShell 5.1 uses a different, unrelated profile file). If you don't have PowerShell 7+ yet: `winget install --id Microsoft.PowerShell --source winget` (the `--source winget` matters — it avoids installing the sandboxed Microsoft Store build, which is known to cause its own file-access problems), or download it from [aka.ms/powershell](https://aka.ms/powershell). The installer itself checks this and will tell you if it's missing.

Run the installer once, from a PowerShell 7 (`pwsh`) terminal:

```
.\Install-PowerShellIntegration.ps1
```

Afterwards, `Minecraft <command> [args...]` prompts you for which profile to use (e.g. `Minecraft upgrade` asks "Which profile?"), instead of you typing `python "...\Mcmods.py" <profile> <command>` every time. Your last answer is remembered as the default — press Enter to reuse it, or set one explicitly:

```
Minecraft setdefault main
```

`Minecraft help` and `Minecraft readme` work without prompting for a profile. The remembered default lives in a small `PowerShell_Automation.json` file created next to the scripts — separate from your `Mcmods_<profile>.json` configs, and not needed at all if you'd rather call the scripts directly.

The installer also asks whether you want to install an optional third function, `Minecraft_backup`, for world-save backups — see [README_Backup.md](README_Backup.md) for what it does. Answer the prompt, or skip it with `-IncludeBackup` / `-SkipBackup`.

The installer only ever appends to your profile (creating one if you don't have one) and never touches anything else already there. Safe to re-run; pass `-Force` to refresh it after moving the scripts to a new folder (existing `PowerShell_Automation.json`/`Backup_Automation.json` are left untouched either way).

> **Important:** if you move the Scripts folder to a new location, re-run the installer with `-Force` from the new location — otherwise the functions keep pointing at the old path.

---

## Profiles

One script (`Mcmods.py`) manages any number of installs — "profiles" — such as your main install, a second install, or a test install. Every command takes the profile name as its first argument:

```
python Mcmods.py <profile> <command> [args...]
```

For example `python Mcmods.py main upgrade` or `python Mcmods.py side list`. Each profile's settings and tracked mods live in their own `Mcmods_<profile>.json` file next to the script (e.g. `Mcmods_main.json`).

- **Creating a profile:** run `python Mcmods.py <profile> init` — see [First-Time Setup](#first-time-setup) below.
- **Deleting a profile:** just delete its `Mcmods_<profile>.json` file. There's no dedicated delete command — the config file *is* the profile.
- **Typos:** if you run a command against a profile whose config doesn't exist yet, the script tells you so and lists the profiles it did find, instead of failing with a cryptic error.

---

## First-Time Setup

Open a terminal (Command Prompt or PowerShell on Windows), navigate to the folder where you put the script, and run:

```
python Mcmods.py <profile> init
```

Replace `<profile>` with a short name for this install, e.g. `main` or `side`.

The script will ask you a few questions:

| Question | What to enter |
|---|---|
| Minecraft version | e.g. `1.21.4` |
| Mod loader | e.g. `fabric` or `forge` |
| Mods directory | Full path to your `.minecraft/mods` folder |
| Resourcepacks directory | Full path to your `.minecraft/resourcepacks` folder |
| Shaderpacks directory | Full path to your `.minecraft/shaderpacks` folder |
| Quarantine directory | A folder where removed/old packs are backed up (e.g. `C:\MC_Backup`) |
| Depot directory | A separate folder used for temporarily **unloaded** mods/packs and for datapacks (e.g. `C:\MC_Depot`) |
| Shader loader | `iris` or `optifine` (press Enter to use `iris` as default) |

A config file (`Mcmods_<profile>.json`) will be created in the same folder as the script. **Don't delete it** — it tracks everything (and deleting it is also how you remove the profile, see [Profiles](#profiles)).

There's no separate question for a datapacks folder — datapacks are per-**world**, not per-install, so the script never places them in a live game folder. See [Datapacks](#datapacks) below.

Once the config is written, `init` offers two more steps:

1. **"Scan those folders now and register what's already in them?"** (Enter = yes) — walks your mods/resourcepacks/shaderpacks folders and lets you adopt the files that are already there. See [Adopting an Existing Mods Folder](#adopting-an-existing-mods-folder-scan) below.
2. **Extra slugs to add by hand**, once per category — the same prompt `config <preset>` uses. Press Enter to skip a category. If you added anything, it then offers `Upgrade now? [Y/n]`.

Both are optional; pressing Enter through them leaves you with an empty profile you can fill in later with `add`, `config` or `scan`.

---

## Adopting an Existing Mods Folder (`scan`)

If you already have mods, resource packs, or shader packs installed before using this script for the first time, `scan` adopts them:

```
python Mcmods.py <profile> scan
```

It's offered automatically at the end of `init`, and available any time afterwards — which matters, because `init` refuses to run once a config exists, so `scan` is the only way to adopt files you drop into a folder later.

**`scan` never moves, renames or deletes anything.** It only writes config entries pointing at files that are already on disk. It walks each folder in turn (`.jar` for mods, `.zip` for resource/shader packs and depot datapacks) and asks about every file it finds:

| You type | What happens |
|---|---|
| A **Modrinth slug** | The file becomes a managed entry. Checked against Modrinth right away — a typo re-prompts instead of being saved. |
| **Enter** (empty) | Registered as a **manual** entry: it shows up in `list` but `upgrade` never touches it. Same as `add-manual`. |
| `skip` | Left completely alone and unmanaged. |

For each file you gave a slug to, it then asks three follow-ups. **All of them default to no — press Enter to accept:**

| Prompt | Effect if you say yes |
|---|---|
| Freeze it? | Keeps this exact file forever, skips updates ([Freezing](#freezing-a-mod-or-pack)) |
| Pick versions by hand (choose)? | Prompts you to pick a version on every upgrade ([Manual Version Selection](#manual-version-selection-advanced)) |
| Legacy fallback MC version | Type one or more versions, space-separated, e.g. `1.21.1` or `26.3-rc-1 1.21.1`, to try (in that order) if the current one isn't available ([Legacy Fallback](#legacy-fallback-for-mods)) |

There's no freeze/choose/legacy prompt for manual entries — a manual entry is just a filename with no Modrinth project behind it, so there's no version to pin, pick or fall back to.

Useful details:

- **Files already registered are reported and skipped**, so re-running `scan` after dropping a new mod into the folder only asks about the new file.
- **Entering a slug that's already registered links the file to that existing entry** instead of creating a duplicate — the same thing `link` does. The entry's existing freeze/choose/legacy flags are left alone.
- Entries created by `scan` have their file recorded and are **not** marked pending, so the next `upgrade` only replaces one if Modrinth actually has a newer version.
- **Folder-style shaderpacks are ignored** — only loose files are scanned, because the rest of the script assumes an entry's file is a single file it can delete or move.
- **Anything you `skip`** is ignored completely. The file stays in the folder and Minecraft will still load it, but it won't appear in `list` and won't be managed.

If you'd rather do it by hand, the old approach still works: `add <slug>` then `upgrade` (note the old file usually isn't deleted, since filenames include version numbers and won't match), or `add-manual <filename>` for things not on Modrinth.

---

## Everyday Use

### Update everything
```
python Mcmods.py <profile> upgrade
```
Downloads the latest version of every mod, resource pack, shader pack, and datapack you have registered. Already up-to-date items are skipped — but only if the file is actually still there. If a tracked file goes missing (e.g. you deleted it, or moved it instead of copying it), `upgrade` notices it's gone even though the config still points at the latest version, and re-downloads it. This is reported as **🔁 Redownloaded**, separate from **Updated** — it's the same version as before, just fetched again, not a new release. This check is standard behavior for both scripts: the server script does the same since R_1.9.2.

### Update just some mods or packs
```
python Mcmods.py <profile> upgrade sodium lithium
```
Checks and upgrades only the given slugs — everything else in the profile is left completely untouched. Works for mods, resource packs, shader packs, and datapacks alike (whichever category the slug belongs to), and still respects that entry's FROZEN/UNLOADED/CHOOSE flags. Handy when you only want to grab an update for one thing without triggering a full run.

### See what you have installed
```
python Mcmods.py <profile> list
```

---

## Command-Line Options

These can go anywhere on the line.

With the [PowerShell shortcut](#optional-powershell-shortcuts) it's the same, e.g. `Minecraft upgrade sodium lithium -wait`. With `-p` or `-pm` it doesn't ask for a profile. If you installed the shortcut before R_1.11, refresh it once with `.\Install-PowerShellIntegration.ps1 -Force`, otherwise PowerShell rejects the new options.

### Several names at once
```
python Mcmods.py <profile> upgrade sodium lithium
```
`upgrade`, `remove*`, `freeze`, `unfreeze`, `clear`, `unload`, `load`, `choose`, `unchoose`, `legacy_off*`, `patch_on`, `patch_off` and `uncondemn` all take more than one name. Each is handled in turn; a name that doesn't exist is reported and the others still run (`upgrade` is the exception: it stops before changing anything). Put names with spaces in quotes.

### Several profiles: `-p` and `-pm`
```
python Mcmods.py -p main,side upgrade
python Mcmods.py -pm upgrade -wait
```
`-p` takes a comma-separated list and replaces the profile name; `-pm` means every profile. The command runs once per profile. With `-pm`, shelved profiles are skipped.

### Preview first: `-wait`
```
python Mcmods.py <profile> upgrade -wait
```
Looks everything up and shows the normal summary of what would happen, without downloading, deleting or saving anything. Then it asks `Apply these changes now? [y/N]`. Choose-flagged entries only ask for a version after you've said yes. It works with every command that ends in an upgrade (`upgrade`, `set-version`, `add*`, `config`, `legacy_on_global`, `legacy_on_global_rc`, `add_own`); with `set-version`, the new version is only saved if you apply.

### While Minecraft is running
Commands that move or delete files first check whether Minecraft is using this profile's folders:

```
[R] check again   [A] abort   [I] ignore and try anyway:
```

An upgrade switches to `-wait` by itself, so you see the preview first and only decide when it would actually change something. The script looks for a running Java game and reads its game folder (`--gameDir`). It warns if that folder contains the profile's mods, resource pack or shader pack folder, or if the folder can't be determined (some launchers, such as Prism, don't put it on the command line). A game running from a different folder doesn't count.

---

## Adding and Removing Things

The script uses **Modrinth slugs** to identify mods and packs. The slug is the last part of the Modrinth URL.

> Example: `https://modrinth.com/mod/sodium` → slug is `sodium`

### Mods
```
python Mcmods.py <profile> add <slug>           # Add a mod
python Mcmods.py <profile> add <slug1> <slug2> <slug3>   # Add several at once
python Mcmods.py <profile> remove <slug>        # Remove a mod (also deletes the file)
```

### Resource Packs
```
python Mcmods.py <profile> add_rp <slug> [slug2 ...]
python Mcmods.py <profile> remove_rp <slug>
```

### Shader Packs
```
python Mcmods.py <profile> add_sp <slug> [slug2 ...]
python Mcmods.py <profile> remove_sp <slug>
```

### Datapacks
```
python Mcmods.py <profile> add_dp <slug> [slug2 ...]
python Mcmods.py <profile> remove_dp <slug>
```
See [Datapacks](#datapacks) below for why these behave a bit differently from the other three categories.

`add` / `add_rp` / `add_sp` / `add_dp` all accept **more than one slug** — just list them separated by spaces, the normal way command-line arguments work (Modrinth slugs never contain spaces themselves, so there's no ambiguity). Each command prints a summary of what was added vs. already registered, then asks:

```
Upgrade now? [Y/n]:
```

Press Enter (or `y`) to download everything you just added right away, or `n` to just register it and run `upgrade` yourself later.

---

## Batch-Adding via Presets

If you regularly set up the same bundle of mods/packs on new profiles (e.g. a "performance" bundle or a full modpack list), you can save that bundle as a **preset** and apply it in one command instead of running `add` over and over:

```
python Mcmods.py <profile> config Performance_full
```

This looks for `Performance_full.json` in the `Presets\Clients` folder next to the script — the match is **case-insensitive**, so `config performance_full` finds the same file. Every slug listed in it gets registered (same as running `add` / `add_rp` / `add_sp` / `add_dp` once per entry); nothing already registered is touched twice, and nothing is downloaded yet.

Once the preset's entries are registered, `config` asks once per category:

```
Add anything else by hand before downloading? (space-separated slugs, Enter to skip each)
  Extra mods:
  Extra resource packs:
  Extra shader packs:
  Extra datapacks:
```

so you can top up the bundle — with any of the four types, not just mods — without separate `add`/`add_rp`/`add_sp`/`add_dp` calls. Press Enter on any line to skip that category. It then prints a summary of everything added/skipped and asks:

```
Upgrade now? [Y/n]:
```

Press Enter (or `y`) to download everything right away, or `n` to run `upgrade` yourself whenever you're ready.

A preset file looks like this:

```json
{
  "mods":          ["sodium", "lithium"],
  "resourcepacks": ["faithful-64x"],
  "shaderpacks":   ["complementary-reimagined"],
  "datapacks":     ["terralith"]
}
```

Any category can be omitted or left empty. See `Presets\Clients\README.md` (and the included `Example.json`) for the full format and how to create your own.

---

## Manually Downloaded Files

Some mods or packs aren't on Modrinth (e.g. you downloaded them from a website). You can register them so the script knows about them and won't touch them:

```
python Mcmods.py <profile> add-manual <filename> [name]       # Mods
python Mcmods.py <profile> add_manual_rp <filename> [name]    # Resource packs
python Mcmods.py <profile> add_manual_sp <filename> [name]    # Shader packs
python Mcmods.py <profile> add_manual_dp <filename> [name]    # Datapacks
```

The optional `[name]` is a label for the entry, independent of the actual filename — it defaults to the filename if you don't give one. Since a manual entry has no Modrinth project behind it, `upgrade` can't check it for you, but a stable name lets you swap in a newer file yourself (see below) without the entry losing its identity when the filename changes (e.g. a version number bump).

Use `remove-manual` / `remove_manual_rp` / `remove_manual_sp` / `remove_manual_dp <name-or-filename>` to unregister an entry. The file itself is never deleted by these commands.

Registering a lot of them at once is easier with [`scan`](#adopting-an-existing-mods-folder-scan) — pressing Enter at its slug prompt registers that file as a manual entry and also asks for a name.

### Updating a manual entry

`upgrade` never touches manual entries — there's no Modrinth project to check. If you've downloaded a newer version by hand, copy the new file into the managed folder yourself, then point the entry at it:

```
python Mcmods.py <profile> update-manual <name-or-filename> <new_filename>       # Mods
python Mcmods.py <profile> update_manual_rp <name-or-filename> <new_filename>    # Resource packs
python Mcmods.py <profile> update_manual_sp <name-or-filename> <new_filename>    # Shader packs
python Mcmods.py <profile> update_manual_dp <name-or-filename> <new_filename>    # Datapacks
```

The new file must already be sitting in the managed folder (mods/resourcepacks/shaderpacks directory, or the datapack depot folder) — this only updates the script's record and deletes the old file, it doesn't fetch anything itself. The entry keeps its name; only the tracked filename changes. For shader packs, the `.txt` config sidecar (if any) is renamed to match automatically, same as it would be for a Modrinth-managed pack.

> If the file is a mod you **build yourself**, use an [own mod](#own-mods-mods-you-build-yourself) instead. It picks up new builds automatically, with no `update-manual` needed.

---

## Own Mods (Mods You Build Yourself)

If you build a mod yourself, you can link its build folder to a profile, and `upgrade` copies the newest JAR into your mods folder whenever there's a new build:

```
python Mcmods.py <profile> add_own MyMod "C:\Users\me\Projects\my-mod\26.4\build\libs"
python Mcmods.py <profile> remove_own MyMod
```

A folder in that path named after the profile's Minecraft version follows it when you `set-version`. How to lay out a project, patterns, version handling and all the details are in **[README_OwnMods.md](README_OwnMods.md)**.

---

## Datapacks

Datapacks are different from mods, resource packs, and shader packs in one important way: they belong to a **world**, not to your Minecraft install. There's no single "datapacks folder" the script could drop them into and expect Minecraft to load them — every world has its own.

So instead of a live game folder, datapacks are tracked and downloaded straight into the **depot's `Datapacks` subfolder** (a sibling of the `Shelf` subfolder described in [Unloading](#unloading-a-mod-or-pack-temporary-removal)). Adding and updating a datapack otherwise works exactly like a resource pack — Modrinth slug, `add_dp`, `upgrade`, `freeze`, `clear dp`, `link_dp` all behave the same way.

```
python Mcmods.py <profile> add_dp terralith
python Mcmods.py <profile> upgrade
```

The download lands in `<depot_dir>\Datapacks\...`. From there, **you copy the file into the `datapacks` folder of whichever world(s) you want it in** — the script has no way to know which worlds you care about, so this step is manual.

> If you grab the file with a *move* instead of a *copy* (or otherwise delete it from the depot), don't worry about it — the next `upgrade` notices the depot copy is gone and re-downloads it, even if the version you had was still the latest. This is **not** reported as a new update: it shows up as **🔁 REDOWNLOADED** instead of 🔔 UPDATED, and it's left out of the "copy into your world" reminder banner, since the script can't tell whether you moved it there on purpose — it just puts the depot back in sync.

Because that copy step is manual and easy to forget, `upgrade` calls out *genuine* datapack updates loudly instead of quietly listing them like everything else:

- Each updated datapack gets a 🔔 line of its own in the summary.
- A final reminder banner repeats the list of updated datapacks at the very bottom of the `upgrade` output.
- A missing-file re-fetch (same version, just gone from the depot) gets its own quieter 🔁 line and closing note instead, so you don't confuse "the depot healed itself" with "there's a new release to go grab."

`unload` / `load` don't apply to datapacks (there's no "active" location to move them out of — they already live in the depot). Use `freeze` to pin a version, or `clear dp` / `clear all` to quarantine the depot copy.

---

## Switching Minecraft Version

```
python Mcmods.py <profile> set-version 1.21.5
```

This updates your config and immediately runs `upgrade` to download versions for the new version.

> **Important:** Mods that don't have a release for the new version yet will have their JAR file **deleted** and be marked **PENDING**. They will be re-downloaded automatically on the next `upgrade` once the mod author releases a compatible version. Resource packs and shader packs are treated differently — their files are kept and marked **OUTDATED** instead of being deleted.
>
> If you want a mod to fall back to an older working version instead of being deleted, set up a legacy fallback before switching (see [Legacy Fallback](#legacy-fallback-for-mods) below).

### When a New Minecraft Version Has Just Dropped

Many authors publish builds tagged with a release candidate (e.g. `26.4-rc-2`) that work on the final release, and only add the real `26.4` tag days later. The usual routine:

1. **Probe the RC builds for everything at once.** `legacy_on_global_rc` asks Modrinth which release candidates of the new version exist, and sets all of them as the global legacy list, highest RC first:
   ```
   python Mcmods.py <profile> legacy_on_global_rc 26.4
   python Mcmods.py <profile> set-version 26.4
   ```
   Since the profile isn't on 26.4 yet, the first command only sets the list, and `set-version` then does the upgrade with it. Doing it in this order matters: an upgrade on the *old* version with the new RC list would fetch 26.4 RC builds for any mod that lacks an old-version release. If the profile is already on the new version, leave out the version (`legacy_on_global_rc`) and it upgrades right away. Add `--pre` to also include the pre-releases, after the RCs. If a newer RC comes out later, just run it again; it replaces the list.

   You can also type the list yourself with `legacy_on_global` (Modrinth names them `26.4-rc-2`, or `1.21.4-rc2` for the older numbering), but run that only *after* `set-version`, for the reason above.

   The real `26.4` release is always tried first; the RC tags only come into play for entries that don't have one yet. Those show as **LEGACY:26.4-rc-2** and switch to the real release on their own once it appears.
2. **Use your own JAR for mods that have no build at all** — drop the file in and mark it with `link_patch` or `patch_on` (see [Patched Files](#patched-files-using-your-own-jar-until-the-author-updates)). It's kept until Modrinth has a release, then replaced automatically.
3. **The RC list turns itself off.** After a full `upgrade` where every mod has a real release for the profile's version (none PENDING, patched or on LEGACY, and no errors), the global legacy list is removed and the summary says so. Frozen entries don't count, and neither do packs without any release, since those keep their file. A list set ahead of a version switch (`legacy_on_global_rc 26.4` while still on 26.3) is left alone until you've run `set-version`. `legacy_off_global` still removes it by hand. Per-entry lists work as before.

Keep in mind that a configured fallback list changes what happens to a **mod** when *nothing* is found: the file is deleted and the entry goes PENDING (see the caveat under [Legacy Fallback](#legacy-fallback-for-mods)). A patched entry is exempt from this; it always keeps your file. Resource packs, shader packs and datapacks keep their file and show OUTDATED.

---

## Freezing a Mod or Pack

Freezing keeps the currently installed file and skips it during upgrades — useful if a new version is broken.

```
python Mcmods.py <profile> freeze sodium        # Freeze one mod
python Mcmods.py <profile> freeze all           # Freeze everything

python Mcmods.py <profile> unfreeze sodium      # Resume updating
python Mcmods.py <profile> unfreeze all
```

Frozen items show up with a ❄ in the upgrade summary as a reminder.

---

## Unloading a Mod or Pack (Temporary Removal)

Unloading moves a mod/pack's file out of your active mods/resourcepacks/shaderpacks folder and into the depot's **`Shelf`** subfolder, without removing it from the config. Unlike `clear`, it's meant to be temporary and doesn't lose track of the entry.

> The depot folder (`depot_dir`) has two subfolders managed automatically: `Shelf` for unloaded mod/pack files, and `Datapacks` for datapack depot copies (see [Datapacks](#datapacks)). Both are created the first time you run any command, and any files left over from an older, flat depot layout are swept into `Shelf` automatically.

```
python Mcmods.py <profile> unload sodium        # Unload one entry
python Mcmods.py <profile> unload all           # Unload everything

python Mcmods.py <profile> load sodium          # Move it back
python Mcmods.py <profile> load all
```

Key points:

- **Everything else still works on an unloaded entry.** You can still `freeze` it, `choose` a specific version for it, and `upgrade` will still check Modrinth for it — it just downloads into the depot instead of your active folder. This is different from `freeze`, which skips the entry entirely.
- Unloaded entries show up with a 📦 in both the upgrade summary and `list`, so you don't forget they're parked.
- `load` only moves the file back — it does **not** check for updates. If you want the latest version after loading it back, run `upgrade` afterwards.
- `freeze` and `unload` are independent — an entry can be frozen, unloaded, both, or neither.
- Shader pack `.txt` config files move to the depot along with the pack, and move back together with `load`.
- Datapacks don't support `unload`/`load` — they already live in the depot's `Datapacks` subfolder permanently (see [Datapacks](#datapacks)).

---

## Shelving a Whole Profile (Parking an Unused Install)

`shelf` parks a whole install you won't be using for a while — but whose **config you want to keep**, so you can bring the same mod set back later, typically on a newer Minecraft version. Unlike `freeze`/`unload`, this isn't per-entry; it's a single flag for the whole config.

```
python Mcmods.py <profile> shelf                # Tidy up, empty the folders, park the profile

python Mcmods.py <profile> unshelf              # Resume normal operation
```

`shelf` does three things, in this order:

1. **Loads every unloaded entry back out of the depot**, so nothing is left sitting in the depot's `Shelf` folder and the whole profile is in one place.
2. **Offers to run `clear all`** (`[Y/n]`, Enter = yes) — mod JARs are deleted, resource/shader/data packs are moved to quarantine. Decline it if you want the files left in their folders.
3. **Marks the profile shelved.**

The config file itself is never touched by any of this. Every mod, pack, datapack and their freeze/choose/legacy flags stay registered, so bringing the install back later is just:

```
python Mcmods.py <profile> unshelf
python Mcmods.py <profile> set-version 1.21.8   # optional — park on one version, come back on another
python Mcmods.py <profile> upgrade              # re-downloads everything that was cleared
```

While a profile is shelved:

- **`upgrade` (and `set-version`, `upgrade_chooseall`, `upgrade_masterchoose`) is blocked outright** with an error message — there's no way to skip this short of unshelving.
- **Every other command** (`add`, `remove`, `freeze`, `unload`, `clear`, `choose`, `link`, `scan`, etc.) prints a warning and asks you to type `continue` to proceed. Pressing Enter (or anything else) aborts the command. This is meant to catch accidental changes to a profile you'd parked on purpose — you can still push through if you really mean it.
- `list` and `help` always work normally, and `list` prints a banner reminding you the profile is shelved.

---

## Manual Version Selection (Advanced)

If you want to pick a specific version of a mod instead of always getting the latest:

```
python Mcmods.py <profile> choose sodium
```

From now on, whenever `upgrade` finds a new version of that mod, it will show you a numbered list and let you pick — or skip it. Pressing Enter skips without installing, and the script won't ask again until something even newer is uploaded.

```
python Mcmods.py <profile> unchoose sodium      # Go back to auto-updating
```

To re-show the version picker for all choose-flagged mods at once (useful if you want to switch to an alpha or beta):
```
python Mcmods.py <profile> upgrade_chooseall
```

---

## Linking a Manual File to a Managed Entry

Sometimes a mod is on Modrinth but you already downloaded it by hand. You can attach that file to the managed entry so the script tracks it:

```
python Mcmods.py <profile> link <slug> <filename>
python Mcmods.py <profile> link_rp <slug> <filename>
python Mcmods.py <profile> link_sp <slug> <filename>
python Mcmods.py <profile> link_dp <slug> <filename>
```

After linking, you can `freeze` the entry if you want to keep that exact file — or, if it's your own stand-in for a version the author hasn't released yet, link it with `link_patch` instead (see [Patched Files](#patched-files-using-your-own-jar-until-the-author-updates)).

---

## Patched Files (Using Your Own JAR Until the Author Updates)

When a new Minecraft version drops and a mod's author takes a while to update, you can supply your own working file (e.g. a jar you patched or rebuilt yourself, or a build from the author's GitHub) and mark it **PATCHED**:

```
python Mcmods.py <profile> link_patch <slug> <filename>
python Mcmods.py <profile> link_patch_rp <slug> <filename>
python Mcmods.py <profile> link_patch_sp <slug> <filename>
python Mcmods.py <profile> link_patch_dp <slug> <filename>
```

Put the file into the matching folder first (same as `link`). If you already used plain `link` and forgot the patch variant, mark the linked file afterwards — works for any category, like `freeze`:

```
python Mcmods.py <profile> patch_on <slug>
python Mcmods.py <profile> patch_off <slug>
```

What `upgrade` does with a patched entry:

- **Modrinth has a release for your MC version** → it's installed, your patched file is replaced, and the flag is cleared. For choose-flagged mods you get the version picker instead, and the flag is cleared once you pick one.
- **Nothing for your MC version** → your file is left alone. No deleting, no PENDING, and legacy fallback (per-entry or global) is skipped — your patch wins over a legacy download.
- Either way, the upgrade summary gets a 🩹 **Patched** block saying which happened. If the patched file has gone missing from the folder, that's flagged there too.

`patch_off` only clears the flag — the file stays, and the next `upgrade` treats the entry like any other one (so if there's still nothing for your version, that means PENDING / legacy / OUTDATED as usual). `clear` also drops the flag, since the file is gone afterwards. The difference to `freeze`: a frozen entry is never checked at all, a patched one is checked on every `upgrade` and lets go on its own.

If the version you're replacing already exists but has a bug, use [condemn](#condemning-a-buggy-version-your-own-fix) instead.

---

## Condemning a Buggy Version (Your Own Fix)

Use this when the current version of a mod or pack has a bug that you have fixed yourself. **Condemn** is a stopgap: your fixed file is used instead of the buggy version, and the script asks before anything newer replaces it.

Put the fixed file into the folder of that kind (mods, resourcepacks, shaderpacks or the depot's `Datapacks`), then:

```
python Mcmods.py <profile> condemn <slug> <filename>
```

The downloaded buggy file is deleted (Modrinth can always supply it again), and its version is remembered as condemned.

**While nothing new is out**, `upgrade` keeps your file and lists it under ⛔ **Condemned**.

**When Modrinth has a version you haven't condemned**, `upgrade` asks:

| Answer | What happens |
|---|---|
| `I` (install) | The new version is installed and your file is moved to your quarantine folder. |
| `C` (condemn) | That version is condemned as well; you keep your file. |
| `S` or Enter (skip) | Nothing changes; you're asked again on the next `upgrade`. |

**After installing**, the new version is on trial (`list` shows **CONDEMNED-TRIAL**). The next `upgrade` asks whether to delete the quarantined file:

- **Yes** deletes it and lifts the condemn. The entry updates normally again.
- **No** (the default) keeps it, and you're asked again next time.

**If the new version is just as broken**, condemn it again, without naming a file:

```
python Mcmods.py <profile> condemn <slug>
```

The installed new version is deleted, your file comes back from quarantine, and that version is condemned too.

To drop a condemn at any other time:

```
python Mcmods.py <profile> uncondemn <slug>
```

Your file goes to quarantine and the current version is downloaded.

Good to know:

- Your own file is never deleted by `remove`, `clear`, `uncondemn` or by linking a newer fix; it goes to quarantine. The only thing that deletes it is answering **Yes** to the question above.
- `clear` keeps the condemn: your file waits in quarantine and the next `upgrade` puts it back.
- To swap in a better fix, run `condemn <slug> <newfile>` again.
- `freeze` still wins (a frozen entry is not checked at all). Condemn wins over choose, patched and legacy fallback. After `set-version`, your file is kept while there's no release for the new version, and you're asked as soon as there is one.
- Shader pack `.txt` settings follow whichever file is installed.
- `upgrade_chooseall` and `upgrade_masterchoose` leave condemned mods alone. A choose-flagged mod gets the condemn question instead of the version picker until the condemn is lifted.
- In a `-wait` preview nothing is asked or moved; the questions come after you apply.

**Condemn or patch?** [Patched files](#patched-files-using-your-own-jar-until-the-author-updates) are for a version that *doesn't exist yet*: the first official release replaces your file on its own. Condemn is for a version that *does* exist but is broken: nothing replaces your file without asking.

---

## Clearing Files

The `clear` command removes files locally (mods are deleted; resource/shader packs are moved to your quarantine folder as a backup):

```
python Mcmods.py <profile> clear sodium         # Clear one entry
python Mcmods.py <profile> clear mods           # Clear all mods
python Mcmods.py <profile> clear rp             # Clear all resource packs
python Mcmods.py <profile> clear sp             # Clear all shader packs
python Mcmods.py <profile> clear dp             # Clear all datapacks (depot copies)
python Mcmods.py <profile> clear all            # Clear everything
```

After clearing, run `upgrade` to re-download everything.

> Shader pack `.txt` config files (which store your in-game settings) are always moved to quarantine, never deleted, so you don't lose your shader settings.

---

## Legacy Fallback for Mods

If a mod hasn't been updated for your current Minecraft version, you can tell the script to fall back to one or more other versions automatically:

```
python Mcmods.py <profile> legacy_on modslug 1.20.1
python Mcmods.py <profile> legacy_off modslug
```

You can give more than one version, space-separated — they're tried in order, first to last, and the first one that actually has a release wins:

```
python Mcmods.py <profile> legacy_on modslug 26.3-rc-2 26.3-rc-1 1.20.1
```

This is also useful right when a new Minecraft version drops: some mod authors publish a release-candidate-tagged build (e.g. `26.3-rc-1`) on Modrinth that works fine on the actual release, before the "real" `26.3`-tagged version shows up. Listing those RC tags ahead of a genuinely older version means the script tries the freshest, most-likely-to-be-correct option first.

The mod will show as **LEGACY:\<version>** in the upgrade summary and `list` — the version shown is whichever candidate actually ended up active, not necessarily the first one in your list. Once the mod gets updated for your current version, the script switches automatically, and clears the configured legacy list for that entry (so if it goes unavailable again later, you'd run `legacy_on` again — this is intentional, so a legacy pin doesn't linger forever after it's stopped being needed).

Running `legacy_off` will **delete the legacy JAR** if it was still active and immediately run `upgrade` to fetch the current version. If there's no active legacy file — e.g. `upgrade` already switched the mod to a current release on its own, or you never ran `upgrade` after setting it — it just clears the setting, with no file deleted and nothing re-downloaded.

### Global Legacy Fallback (Applies to Everything)

Instead of configuring `legacy_on` for every mod/pack by hand, you can set a profile-wide fallback list that applies to *every* mod, resource pack, shader pack, and datapack that's unavailable for your current version:

```
python Mcmods.py <profile> legacy_on_global 26.3-rc-2 26.3-rc-1
python Mcmods.py <profile> legacy_off_global

python Mcmods.py <profile> legacy_on_global_rc [version] [--pre]   # fills the list with every RC Modrinth knows, highest first
```

**The global list always takes priority over any per-entry list** — its versions are tried first, in the order given, before falling through to whatever that specific entry has configured. So if the global list is `26.3-rc-2, 26.3-rc-1` and a mod's own list is `1.20.1`, the effective try-order for that mod is `26.3-rc-2, 26.3-rc-1, 1.20.1` — the global candidates aren't a replacement for the entry's own list, they're tried first, on top of it.

This is the intended way to handle the release-candidate scenario above across a whole profile: set it once right after a new MC version drops, and every currently-unavailable mod/pack automatically probes those RC tags without you touching each one individually. `list` shows the active global list at the top, above the per-category listings. A full `upgrade` removes the list once every mod has a real release — see [When a New Minecraft Version Has Just Dropped](#when-a-new-minecraft-version-has-just-dropped).

### Legacy Fallback for Resource Packs, Shader Packs, and Datapacks

The same fallback works for the other three categories, with per-category commands (each also accepting multiple space-separated versions, same as mods):

```
python Mcmods.py <profile> legacy_on_rp packslug 1.20.1     # Resource packs
python Mcmods.py <profile> legacy_off_rp packslug

python Mcmods.py <profile> legacy_on_sp packslug 1.20.1     # Shader packs
python Mcmods.py <profile> legacy_off_sp packslug

python Mcmods.py <profile> legacy_on_dp packslug 1.20.1     # Datapacks
python Mcmods.py <profile> legacy_off_dp packslug
```

Behaves the same as the mod version — shows as **LEGACY:\<version>** in `list` and the upgrade summary, switches back automatically once a current-version release appears, and `legacy_off_*` deletes a still-active legacy file and immediately runs `upgrade` to fetch the current version (or just clears the setting if there's no active legacy file). This is a separate mechanism from the existing **OUTDATED** status: without any legacy fallback set (per-entry or global) for a pack, an unavailable current version is simply kept as-is (OUTDATED); with one set, the script actively fetches a specific other release instead.

If none of the configured candidates (global + per-entry combined) have a release either, the pack keeps its current file and is marked OUTDATED, the same as without any fallback. Only if there's no file on disk does it go PENDING. (Before R_1.10.2 the file was deleted in this case, which wiped packs as soon as a global RC list was set.)

### Modrinth Request Throttling

Since legacy fallback can mean several extra Modrinth lookups per entry (one per candidate version tried), API calls are throttled client-side: a flat 2-second minimum gap between requests, and a rolling cap of 30 requests per 60-second window. This applies to all mods/resourcepacks/shaderpacks/datapacks lookups, not just legacy ones — a large profile's `upgrade` may take noticeably longer than before, especially right after a big Minecraft version bump when a lot of entries need extra candidate lookups at once. File downloads themselves aren't throttled (they go straight to Modrinth's CDN, a different host from the metadata API).

---

## Status Icons in the Upgrade Summary

| Icon / Label | Meaning |
|---|---|
| (listed normally) | Up to date |
| ❄ FROZEN | Skipped — you pinned this version |
| 📦 UNLOADED | File lives in the depot, not the active folder — still gets checked/updated there |
| ⚠ PENDING | Not available for your MC version yet — will retry next upgrade |
| ⚠ LEGACY | Running a build for another MC version as a fallback — an older release or a release candidate (the label shows which) |
| ⚠ OUTDATED | Resource/shader/data pack not available for your version — kept as-is |
| 🩹 PATCHED | Your own band-aid file — kept while nothing is on Modrinth for your version, replaced (and flag cleared) once there is |
| ✎ CHOOSE | You manually selected a version for this mod |
| 🔔 UPDATED | Datapack changed in the depot — copy it into your world(s) manually |
| 🔁 REDOWNLOADED | Same version as before, but the file was missing and got silently re-fetched — not a new release |
| ⬆ (Own mods block) | A newer build of one of your [own mods](#own-mods-mods-you-build-yourself) was copied from its build folder |
| ✗ | Something went wrong — error message shown next to it |

A profile-wide banner also appears in `list` (and `upgrade` is blocked outright) when the whole profile is **SHELVED** — see [Shelving a Whole Profile](#shelving-a-whole-profile-parking-an-unused-install).

---

## Getting Help

```
python Mcmods.py help
```

---

## Tips

- Each config file (`Mcmods_<profile>.json`) is just a text file. You can open it with Notepad to see what's tracked, but avoid editing it by hand unless you know what you're doing.
- If you share this script with friends, each person runs `init` with a profile name of their choice to set up their own config pointing to their own Minecraft folders.
- The script only uses Modrinth — mods from CurseForge or other sites need to be added as manual entries. Mods you build yourself can be linked as [own mods](#own-mods-mods-you-build-yourself) instead.
