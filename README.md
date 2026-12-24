# ParaFactor Board

A Windows launcher for board game companion apps. Choose **Install games…** to add [The Lord of the Rings: Journeys in Middle-earth](https://github.com/Parafactor-Board/jime) or [Sleeping Gods](https://github.com/Parafactor-Board/sleeping-gods). Each game has its own folder under `plugins/`.

The window title comes from the `name` field of `core/config.json`. Logo: the `logo` field (default `core/assets/logo.png`); if the file is missing, the name is shown as text. Appearance: the `appearance` field (`dark`, `light` or `system`).

The launcher and the JiME Companion window use CustomTkinter. The launcher's packages are listed in `core/requirements.txt`.

## Installing

Download `ParaFactor-Board-Setup-<version>.exe` from the [latest release](https://github.com/Parafactor-Board/board/releases/latest) and run it. It asks whether to install for all users (into `Program Files`, needs admin rights) or only for you (into `%LOCALAPPDATA%\Programs`, no admin rights), and adds a Start menu and an optional desktop shortcut. If the Microsoft Visual C++ runtime is missing (a fresh Windows; Python brings only part of it, native packages of plugins such as UnityPy's `astc_encoder` need `MSVCP140.dll`), the installer downloads `vc_redist.x64.exe` from Microsoft and installs it quietly; a failure is reported but does not stop the install. Python itself is not part of the installer, the first start sets it up (see below).

An installed copy keeps the program and the data apart:

| Folder | Contents |
|---|---|
| program folder (`Program Files\ParaFactor Board`) | the exe, `core/`, `VERSION`, and the `installed` marker file written by the installer; read-only |
| data folder (`%LOCALAPPDATA%\ParaFactor Board`) | `.venv/`, `.godot-bin/`, `plugins/` (the games with their generated data and settings), `config.json` (the user's settings; missing keys come from the program's `core/config.json`) |

Without the `installed` marker (a developer copy, or the release zip extracted by hand) both are the same folder, as in the layout below. `core/plugins.py` (`data_root`) and the exe (`core/indito/Indito.cs`) decide the same way. The plugins get the data folder in `KERET_ROOT`.

Updating an installed copy runs the new installer silently (admin rights are asked for if it was installed for all users). The installer first removes the old `core/`, so files deleted from the program do not stay behind, then starts the program again. Uninstalling removes the program and asks whether to delete the data folder too. The 26.11.30003 installer put everything into `%LOCALAPPDATA%\ParaFactor Board`; the new installer removes that copy first and keeps its `plugins/`.

## Running

Double-click `ParaFactor Board.exe` (you can make a shortcut to it). On the first start (e.g. right after downloading a release) there is no `.venv` yet: the exe asks, then runs `core/setup.ps1` in a console window. It looks for Python 3.12 (`py -3.12`, the usual install folders, `PATH`), and if there is none, it offers to install it for the current user (winget, or the python.org installer), with no admin rights needed. Then it creates the shared `.venv` and installs `core/requirements.txt`. `truststore` is among them: downloads check HTTPS certificates through Windows with it (`updater.ssl_context()`), since a fresh Windows downloads missing root certificates only when Windows itself checks, and Python's own check fails there with `CERTIFICATE_VERIFY_FAILED`. Plugins that download should do the same; it is not turned on globally, because that breaks pip. When `core/requirements.txt` changes (e.g. after an update), the exe runs the setup again without asking; it compares the file with `.venv/board-requirements.txt`. Manually: `powershell -ExecutionPolicy Bypass -File core\setup.ps1`.

Starting the launcher manually:

```powershell
.venv\Scripts\python.exe core\launcher.py
```

`ParaFactor Board.exe` is a small C# starter (`core/indito/Indito.cs`): it starts `core/launcher.py` from its own folder with the shared `.venv` Python, without a console window, so it must stay in the root folder. Changing the launcher does not require rebuilding it. Icon: `core/assets/icon.ico` (a white hexagon with a "P", drawn by `core/indito/make_icon.py`). It is shown on the window and the taskbar, because the launcher sets its own AppUserModelID (it is not grouped under `pythonw.exe`), and it is also compiled into the exe. Build (with the .NET compiler that ships with Windows):

```powershell
.\core\indito\build.ps1
```

- The buttons on a game card are the game's actions; double-clicking the card runs the default action.
- `F5` or "Refresh" rescans `plugins/`, so a newly copied game appears without restarting.
- A broken plugin is shown greyed out with the error in red, and its buttons are disabled.

## Moving game data to another computer

Close the game and its companion windows first. Use a launcher that shows **Export…** and **Import…** on the game's card on both computers. Support for Sleeping Gods and Journeys in Middle-earth starts at 26.12.20001.

1. Click **Export…** on a game card and save the ZIP. Each game has its own archive.
2. Install the same plugin on the other computer. Click **Import…** on its card and select your ZIP.
3. Check the import summary. Files and databases with matching names are backed up under `userdata/backups/` and replaced, not merged. Other files are left in place.

The ZIP contains game data and plugin preferences, not the plugin itself. For Sleeping Gods, keep the original scans available during export so the editor can display them on the new computer. For Journeys in Middle-earth, the archive includes generated 2D and 3D assets, the companion database and custom pronunciation entries. The game, its mod and the Godot runtime are installed separately.

For [Hogwarts Battle](https://github.com/Parafactor-Board/hogwarts-battle), the ZIP includes the selected backgrounds, local gallery, last location, card sizes, both board views and saved playlist links. The original images are not needed on the new computer. The AI model cache and previous backups stay on the original computer.

Any other game gets the two buttons when its `plugin.json` lists its portable files in `transfer` (see Installing a game); the launcher needs no change for it. This needs launcher 26.12.24001 or later on both computers.

Keep archives private and only import ones you trust. They can contain scans, game material and voice recordings. Passwords, API keys and the launcher's display settings stay on the original computer.

## Keys and addresses of external services

**Services…** at the bottom of the launcher lists the external services the installed games can use (speech, AI): an API key, a server address, a region. Each service appears once, with the games that use it, so one OpenAI key serves every game. A game only reads these values; which service it uses and how (voice, speed, consent) is still set in the game.

- An empty address or region means the default shown in grey. An empty key field keeps the saved key; **Clear** removes it.
- The values are saved to `userdata/services.json` in the data folder. This is a plain, readable file, not an operating system keyring, so it works the same on every system: protect it like the rest of the data folder, and leave it out of anything you share.
- **Export…** writes the addresses and, only if you agree, the keys to a JSON file for another computer; **Import…** reads such a file and replaces the values it names. A file with keys is as sensitive as the keys: delete it after the import.
- A game's own **Export…** archive never contains these values.

The list comes from the games' `plugin.json` (`services`, see Installing a game). Games released before this window keep their own key settings until they are updated.

## Layout

| Path | Purpose |
|---|---|
| `ParaFactor Board.exe` | starter (source: `core/indito/`) |
| `core/launcher.py` | the launcher window (CustomTkinter) |
| `core/plugins.py` | plugin discovery, manifest validation, launching |
| `core/plugin_transfer.py` | export and import of per-game data archives |
| `core/services.py` | the shared keys and addresses of external services, and their window |
| `core/updater.py` | versions, GitHub Releases, downloading and installing updates |
| `core/config.json` | name, logo, language, appearance and update sources |
| `core/setup.ps1`, `core/requirements.txt` | first-start setup: Python 3.12, `.venv`, the launcher's packages |
| `core/installer/board.iss` | the Inno Setup installer, built by `release.ps1` |
| `release.ps1`, `github.ps1` | making a release, pushing to GitHub |
| `plugins/<id>/` | one game with its own files |
| `.venv/` | shared Python 3.12, used by every plugin |
| `.godot-bin/` | shared portable Godot 4.7.2 |

## Installing a game

Copy the game's folder into `plugins/`. Folders starting with `.` or `_` are ignored. The folder needs a `plugin.json`:

```json
{
  "id": "jime",
  "name": {"hu": "A Gyűrűk Ura – Utazások Középföldén", "en": "The Lord of the Rings: Journeys in Middle-earth"},
  "description": "Short text for the card",
  "icon": "data/map/middle_earth.png",
  "actions": [
    {"id": "narrator", "label": {"hu": "Útitárs", "en": "Companion"}, "run": "start.ps1", "args": ["-NoGame"], "default": true},
    {"id": "game", "label": "Start game", "run": "start_game.ps1"}
  ]
}
```

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | card title |
| `actions` | yes, at least one | buttons: `label`, `run` (a file in the plugin folder), `args` (optional argument list), `default` (runs on double-click) |
| `id` | no | defaults to the folder name |
| `description` | no | card text |
| `icon` | no | an image in the plugin folder; a missing icon is not an error |
| `status` | no | a script in the plugin folder that prints `{"<action id>": {"state": "ok" \| "warn" \| "error", "text": "..."}}` as JSON; the text is shown under the action's button (green, orange, red) |
| `transfer` | no | the data files **Export…** and **Import…** may move to another computer, see below |
| `services` | no | the external services the game can use; their keys and addresses are entered in the launcher's **Services…** window, see below |
| `repo` | no | GitHub `owner/name` the plugin is updated from |
| `version` | no | `YY.MM.DDBBB`, written by `release.ps1` |

`run` can be `.ps1` (PowerShell, `-ExecutionPolicy Bypass`), `.py` (the shared `.venv` Python), `.cmd`/`.bat` or `.exe`. Neither `run` nor `icon` may point outside the plugin folder.

A `requirements.txt` next to `plugin.json` lists the plugin's Python packages. Before an action starts, the launcher compares it with the copy saved at the last install (`.venv/plugin-<id>-requirements.txt`); if they differ, `pip install -r` runs first in the action's console.

`transfer` makes the card show **Export…** and **Import…** (see Moving game data to another computer). The plugin keeps its data under `userdata/<id>/` in the launcher's data folder (`KERET_ROOT`) and lists what is worth moving:

```json
"transfer": {
  "files": ["settings.json", "campaign.json", "deck/[0-9][0-9].txt", "maps/*.png"],
  "settings": ["settings.json"]
}
```

- `files`: paths relative to `userdata/<id>/`, with `/` between folders. `*`, `?` and `[...]` match within one folder and letter case matters; there is no `**`. Only files matching a pattern are exported, and an archive holding anything else is refused on import, so list data only, never something the plugin would run.
- `settings` (optional): the JSON files among `files` (exact names ending in `.json`) that hold preferences. Values whose key is `key`, `api_key`, `apikey`, `token`, `password`, `secret` or `authorization` are left out of the archive, and the importing computer keeps its own ones for the same `url`.
- Pictures (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tif`, `.tiff`) must open as images on both sides. Replaced files are backed up under `userdata/backups/`.
- A broken `transfer` is shown as an error on the card. The plugin `id` may only contain letters, digits, `_` and `-`.

`services` lists the external services a game can use, so their keys and addresses are entered once in the launcher (see Keys and addresses of external services) instead of in every game. A new game or a new provider needs no change in the launcher:

```json
"services": [
  {"id": "openai", "name": "OpenAI", "fields": [
    {"id": "key", "label": {"hu": "API-kulcs", "en": "API key"}, "secret": true}]},
  {"id": "xtts", "name": "XTTS", "fields": [
    {"id": "url", "label": {"hu": "Szervercím", "en": "Server address"}, "default": "http://127.0.0.1:8020"},
    {"id": "key", "label": {"hu": "Kulcs (nem kötelező)", "en": "Key (optional)"}, "secret": true}]}
]
```

- A service `id` and a field `id` are lower-case letters, digits, `_` and `-`. Games naming the same service `id` share one entry, so use the common ones where they fit: `openai`, `elevenlabs`, `azure`, `google`, `xtts`, `openai_compat`. The first game to name a field decides its label and default; other games only add fields.
- `fields`: `label` (a string or a per-language object), `default` (shown in grey; what the game uses while the field is empty) and `secret` (typed masked, never shown again, and exported only on request). A field with the `id` `url` must be an `http(s)` address without a password or parameters.
- The game reads the values itself from `userdata/services.json` under `KERET_ROOT`: `{"openai": {"key": "..."}, "xtts": {"url": "..."}}`. A missing file, service or field means "not set": use your default or tell the player to open **Services…**. Read the file when the value is needed, as it can change while the game runs. Do not copy the values into the game's own settings, saves, command lines or logs.
- A broken `services` is shown as an error on the card.

The `status` script runs without a window in the background (30 s limit) when the list is drawn or refreshed, and again when an action started from the card ends, so e.g. a finished installer turns its line green. It gets the same environment as the actions.

Every action starts in its own console window, with the plugin folder as working directory. The `KERET_ROOT` environment variable points to the launcher's root, so the plugin can find the shared `.venv` and `.godot-bin`. Without it, the JiME scripts look two levels up (`..\..\`), so they also run on their own.

## Languages

The launcher language is chosen in the "Language" box at the bottom: Hungarian, English, German, French, Spanish, Italian or Polish. It applies immediately, is saved to the `language` field of `core/config.json`, and is passed to started games in the `KERET_LANG` environment variable.

- The source text in the code is Hungarian. Translations are in `core/lang/<code>.json` as `{"Hungarian text": "translation"}`; anything missing stays Hungarian.
- In `plugin.json`, `name`, `description` and an action's `label` can be a plain string or a per-language object: `{"hu": "Útitárs", "en": "Companion"}`. If the launcher's language is missing, the Hungarian text is used, otherwise the first one.
- Missing or unused translations (including the JiME plugin's) are listed by `.venv\Scripts\python.exe plugins\jime\tools\i18n_keys.py`; `--update` adds the missing keys as empty entries.

## Table screen

A monitor built into a table is usually partly covered by the table's frame, and not evenly on every side. **Table screen…** at the bottom of the launcher sets this up once:

1. Choose which monitor is the table screen (**Identify** shows a big number on every monitor).
2. **Set edges…** opens a full-screen view on it with four yellow lines. Drag each line (mouse or touch) to where the cover begins, so that the line and its triangle just stay visible; the red part is the covered area. Keys: `Tab` next edge, arrows move it (`Shift`: 10 pixels), `Enter` save, `Esc` cancel.

It is saved in `config.json` as `table_screen`: the monitor's device name and how much of each edge is covered, as a fraction of the monitor's size (so it stays right after a resolution or scaling change).

Every action and status script of a plugin gets it in the `KERET_TABLE_SCREEN` environment variable (missing if no table screen is set):

```json
{"device": "\\\\.\\DISPLAY2", "connected": true,
 "monitor": [2560, 0, 3840, 2160],
 "visible": [2656, 108, 3360, 2052],
 "insets": {"left": 0.025, "top": 0.05, "right": 0.1, "bottom": 0.0},
 "desktop_origin": [-1440, -758]}
```

`monitor` and `visible` are `[x, y, width, height]` in physical desktop pixels, the monitor looked up again by its device name at start. `desktop_origin` is the top-left corner of all monitors together: engines that count from there (Godot does) subtract it. A plugin that is not DPI aware, or that uses its own monitor list, should apply the `insets` fractions to its own rectangle of the same `device`. `connected` is false when that monitor is not plugged in; the rectangles are then the ones saved during setup.

## GitHub

The launcher and every plugin live in separate repositories under the [Parafactor-Board](https://github.com/Parafactor-Board) organization: the launcher is `board`, a plugin is named after its folder (e.g. `jime`). The root `.gitignore` skips `plugins/`; every plugin has its own `.git`.

```powershell
.\github.ps1 board "New button"            # launcher only: commit + push
.\github.ps1 jime "Fix"                    # JiME plugin only
.\github.ps1                               # every repository with changes (default message: "Frissites <date>")
.\github.ps1 mygame -Org Parafactor-Board  # first time: creates the public Parafactor-Board/mygame repository
```

Requires the GitHub CLI (`winget install GitHub.cli`), a one-time `gh auth login` and `gh auth setup-git`.

## Updates and releases

Versions are dates with a build number: `YY.MM.DDBBB`, e.g. `26.11.30001` is the first build of 30 November 2026, `26.11.30002` the second one. The launcher's version is in the `VERSION` file, a plugin's in the `version` field of its `plugin.json`.

The launcher checks GitHub Releases in the background at startup (unauthenticated API, no login needed):

- **Launcher:** if the latest release of `update_repo` (`core/config.json`, default `Parafactor-Board/board`) is newer, a green bar offers "Update now". An installed copy downloads and runs the release's installer (see Installing). A portable copy downloads the release zip, extracts it over the root and restarts; `plugins/`, `.venv/`, `.godot-bin/` and `core/config.json` are kept, only new config keys are added.
- **Plugins:** a plugin with a `repo` field in its `plugin.json` (e.g. `"repo": "Parafactor-Board/jime"`) gets an "Update: <version>" button when its repository has a newer release.
- **Install games…:** lists the repositories of `plugin_org` that have the `plugin_topic` topic (defaults: `Parafactor-Board`, `parafactor-plugin`) with their latest release, and installs one into `plugins/<repository name>/`.
- A folder that is a git working copy (has `.git`) is a developer copy: it is never overwritten, update it with git.

Making a release (needs the GitHub CLI, like `github.ps1`):

```powershell
.\release.ps1 board "New updater"   # launcher: writes VERSION, commits, tags, pushes, creates the release with the zip
.\release.ps1 jime "Fixes"          # plugin: writes "version" into plugin.json, same steps, adds the parafactor-plugin topic
```

For the launcher, `release.ps1` only writes `VERSION`, commits and pushes the tag; the tag's message is the release notes. The `release` workflow (`.github/workflows/release.yml`) then builds everything on a clean GitHub runner: the zip (`git archive`), the starter exe from source, `ParaFactor-Board-Setup-<version>.exe` (Inno Setup), has the installer signed by SignPath, and creates the release. `.\release.ps1 board "..." -Local` makes the same release on your machine without signing (needs Inno Setup 6: `winget install JRSoftware.InnoSetup`).

Signing (so Windows SmartScreen does not warn about the downloaded installer) uses [SignPath Foundation](https://signpath.org), free for open-source projects. Until the repository has these settings, the workflow skips the step and releases an unsigned installer:

| Setting (repository → Settings → Secrets and variables → Actions) | Kind |
|---|---|
| `SIGNPATH_API_TOKEN` | secret: the API token of the SignPath CI user |
| `SIGNPATH_ORGANIZATION_ID` | variable |
| `SIGNPATH_PROJECT_SLUG`, `SIGNPATH_POLICY_SLUG` | variables: the SignPath project and its signing policy (e.g. `board`, `release-signing`) |

The build number continues after today's existing tags. The commit contains every change in the repository (`git add -A`). The zip is `git archive` of the tag, so ignored files (`.venv`, game assets, `settings.json`) are never in it. On a fresh machine the first start of the exe sets up Python and the `.venv` (see Running). A plugin's own packages are in its `requirements.txt`; the launcher installs them into the shared `.venv` before an action starts, whenever the list changed (`core/plugin_env.py`, in the action's console).

## Tests

```powershell
cd core; ..\.venv\Scripts\python.exe -m unittest; cd ..
cd plugins\jime\narrator; ..\..\..\.venv\Scripts\python.exe -m unittest; cd ..\..\..
```

## Known limitations

- The scratch files in `plugins/jime/downloads/anim_test/` (e.g. `tune_light.py`) still look for Godot in the old, pre-plugin layout.
- The `source.image` field of `plugins/jime/data/3d/layout_*.json` holds an old absolute path. Nothing reads it.

## Code signing policy

Free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org).

Only the installer (`ParaFactor-Board-Setup-<version>.exe`) is signed. It is built from this repository by the `release` workflow on a GitHub-hosted runner (see Updates and releases), and every signing request is approved by hand.

- Committers and reviewers: [members of Parafactor-Board](https://github.com/orgs/Parafactor-Board/people)
- Approvers: [owners of Parafactor-Board](https://github.com/orgs/Parafactor-Board/people?query=role%3Aowner)

## Privacy

This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it, with one exception: at startup the launcher asks the public GitHub API (`api.github.com`, without any account or identifier) for the latest releases of the launcher and the installed plugins. Set `"check_updates": false` in `config.json` to turn this off.

Everything else happens only on request:

- the installer downloads the Microsoft Visual C++ runtime from Microsoft, only when it is missing;
- the first start installs Python 3.12 (winget or python.org) and the packages of `core/requirements.txt` (PyPI), after asking;
- "Update now", "Install games…" and a plugin's update button download from GitHub;
- before a plugin action, the packages of the plugin's `requirements.txt` are installed from PyPI.

Plugins are separate programs in their own repositories, with their own privacy notes (for example, the JiME plugin sends text to the speech service the user chooses).

## License

ParaFactor Board is free software under the [GNU General Public License v3.0](LICENSE). The plugins live in their own repositories with their own licenses.
