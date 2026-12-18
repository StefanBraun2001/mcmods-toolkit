# Own Mods — Setting Up Projects That Work Well With the Toolkit

**For:** `Mcmods.py` and `Mcmods_server.py`, 1.11 and newer.

If you develop a mod yourself, or build someone else's from source, you can link its project on your PC to a profile. On every `upgrade`, the script looks into the project's build output folder and copies the newest JAR over if it's new. No copying by hand after a build.

The script never builds anything and never changes your project. You run your build as usual (e.g. `gradlew build`); the script only picks up the result.

The examples use `Mcmods.py`. `Mcmods_server.py` works the same way, copying into the download folder instead of the mods folder.

---

## Quick Start

```
cd <your project>
gradlew build
python Mcmods.py <profile> add_own MyMod "<your project>/build/libs"
python Mcmods.py <profile> upgrade
```

---

## Recommended Project Layout

The one thing the script can't know is **which Minecraft version a JAR was built for**. Pick a layout that puts the version somewhere it can read: the folder path or the filename. Then switching versions needs no changes to your own mods.

### Layout A: one folder per Minecraft version (recommended)

```
my-mod/
├── 26.3/
│   ├── build.gradle
│   ├── gradle.properties        minecraft_version=26.3
│   ├── src/
│   └── build/libs/mymod-1.4.jar
└── 26.4/
    ├── build.gradle
    ├── gradle.properties        minecraft_version=26.4
    ├── src/
    └── build/libs/mymod-1.4.jar
```

Each folder is a complete project (or a separate `git worktree` of one repository, so each version has its own branch).

```
python Mcmods.py main add_own MyMod "C:\Projects\my-mod\26.4\build\libs"
```

If the profile is on 26.4, the script stores the path as `...\my-mod\{mc}\build\libs`. After `set-version 26.3` it reads from `...\my-mod\26.3\build\libs`.

Each version has its own build output, so a rebuild of the 26.3 version can never end up in your 26.4 game.

### Layout B: one build folder, version in the filename

If all versions build into the same `build/libs`, put the Minecraft version into the JAR name. In a Gradle project (Fabric Loom shown):

```groovy
// build.gradle
version = "${project.mod_version}+mc${project.minecraft_version}"
```

This produces `mymod-1.4+mc26.4.jar`. Use `{mc}` in a pattern:

```
python Mcmods.py main add_own MyMod "C:\Projects\my-mod\build\libs" "mymod-*mc{mc}.jar"
```

Keep the quotes. The script replaces `{mc}` with the profile's version every time it looks.

### Layout C: one folder, one branch per version (not recommended)

Switching Git branches and building into the same `build/libs` with the same filenames works only as long as the last thing you built is for the profile's version, because **the most recently built JAR wins**. If you must work this way, add the version to the filename as in layout B.

---

## Tell Fabric Which Version You Built For

Whatever the layout, declare the Minecraft version in `fabric.mod.json`:

```json
"depends": {
  "minecraft": ">=26.4- <26.5-"
}
```

The script doesn't read this. It means that if a wrong build does get copied, the game refuses to load it with a clear message instead of crashing somewhere later. NeoForge and Forge have the same idea in their `mods.toml`.

---

## Linking a Project

```
python Mcmods.py <profile> add_own <name> <build-folder> [pattern ...]
```

- **`<name>`** is a label of your choice. Put it in quotes if it contains spaces. You use it later for `upgrade`, `clear` and `remove_own`; upper/lower case doesn't matter.
- **`<build-folder>`** is where your build tool puts the finished JAR, not the project folder itself:

  | Build tool | Build folder |
  |---|---|
  | Gradle (Fabric Loom, NeoForge, Forge, Quilt …) | `<project>/build/libs` |
  | Maven | `<project>/target` |

  For a multi-module project (separate `fabric/` and `neoforge/` subprojects), use the one that matches your loader, e.g. `<project>/fabric/build/libs`.

```
python Mcmods.py main add_own MyMod "C:\Users\me\Projects\my-mod\build\libs"
python Mcmods.py main add_own MyMod ~/projects/my-mod/build/libs
```

A relative path also works; it's converted to a full one when you add the mod.

`add_own` shows which JAR it would take right now and offers to copy it (Enter = yes). If the folder doesn't exist yet or has no matching JAR, the mod is still registered, and `upgrade` reports the problem until the build is there.

---

## How `{mc}` Works

- `{mc}` stands for the profile's current Minecraft version. It works in the build folder and in patterns.
- You don't have to type it for folders: a folder in the path named **exactly** like the profile's version (`26.4`) is turned into `{mc}` by itself. This also happens to own mods added before R_1.11, the next time you run any command on the profile, and the script says so once.
- A folder named after a **different** version is left as written, so you can point a 26.4 profile at a 26.3 build on purpose. It starts following once the profile's version matches it.
- Only whole folder names count. `my-mod-26.4` or `mc26.4` stay as they are; write `{mc}` yourself there (`my-mod-{mc}`).
- **Patch versions (since 1.13):** a profile on `26.4` also accepts build folders named `26.4.1`, `26.4.2` and so on (the pattern is `26.4` followed by any number of `.number`; `26.40` does not count). The **highest** one wins; if it has no matching JAR yet, the next lower one (down to `26.4`) is used. So when 26.4.1 comes out, create `my-mod\26.4.1` and your 26.4 profile picks it up, with no change to the registration. In patterns, `{mc}` matches both the folder's version and the profile's version, so `mymod-*mc{mc}.jar` finds `mymod-1.4+mc26.4.1.jar` as well as `mymod-1.4+mc26.4.jar`.
- A profile on `26.4.1` looks for `26.4.1` first and falls back to `26.4` (not to higher ones such as `26.4.2`), so a folder you made for 26.4 keeps working after you set the profile to 26.4.1.
- This only applies to a whole folder named `{mc}`, not to `my-mod-{mc}`.

---

## Which JAR Gets Picked

- Only `.jar` files count. Gradle's side files (`-sources.jar`, `-javadoc.jar`, `-dev.jar`, `-dev-shadow.jar`) are ignored.
- From the rest, the **most recently built** one wins, judged by the file's modification time, not the version number in its name. You get whatever you built last, even if you went back to an older version to test something.
- A rebuild under the same filename is detected too and copied over.

Build folders collect old builds, variants, or even several mods (e.g. after a rename). **Patterns** narrow down which files count:

- `*` matches anything and `?` matches one character. Case doesn't matter.
- A pattern starting with `!` excludes matching files.
- Several patterns can be given, separated by spaces. A file must match at least one normal pattern and none of the `!` patterns.
- Always put patterns in quotes.

```
# only "mymod-..." JARs, but never the "_debug" variants
python Mcmods.py main add_own MyMod "C:\...\build\libs" "mymod-*.jar" "!*_debug*"
```

---

## What `upgrade` Does

Own mods are checked on every plain `upgrade`, without asking Modrinth. `upgrade <name>` checks just that one.

| Summary | Meaning |
|---|---|
| ⬆ `old.jar → new.jar` | A newer build was found: copied over, old copy deleted |
| ⬆ rebuilt under the same filename | Same filename, newer build: copied over the old copy |
| 🔁 copied again | The copy had gone missing: the same build was copied again |
| Up to date | You already have the newest build |
| ✗ build folder not found / no matching .jar | Nothing to copy: the copy already there (if any) is left alone |

**Watch for ✗ after a version switch.** If there's no build for the new version yet, the JAR for the old version stays where it is, and the game may refuse to start. Build the new version and run `upgrade` again, or remove the copy with `clear <name>`.

---

## Switching Minecraft Version

1. Build your mods for the new version (layout A: in the new version's folder).
2. `python Mcmods.py <profile> set-version 26.4 -wait` — the preview shows what would be copied and which mods would be missing.
3. Answer `y` to apply.

---

## Changing, Clearing and Removing

- **Different folder or patterns:** run `add_own` again with the same name. Give the patterns again; they're replaced, not added to.
- **`list`** shows every own mod with its copy and build folder, and points out a waiting build or a missing folder.
- **`clear <name>`** deletes the copy; `clear mods` and `clear all` include own mods. The next `upgrade` copies them again.
- **`remove_own <name>`** unregisters the mod and deletes the copy. Your project is untouched.
- `scan` skips the copies. Own mods have no freeze, unload, legacy or choose settings; those are for Modrinth entries.
