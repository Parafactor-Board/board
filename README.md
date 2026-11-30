# ParaFactor Board

Indítóprogram társasjáték-kiegészítőkhöz. Felül a logó, alatta a telepített játékok. Minden játék egy plugin a `plugins/` mappában. Az első plugin a Gyűrűk Ura – Utazások Középföldén (`plugins/jime/`, leírása: `plugins/jime/README-3D.md`).

Az ablak címe a `core/config.json` `name` mezőjéből jön. Logó: a `core/config.json` `logo` mezője (alapból `core/assets/logo.png`). Ha a fájl nincs meg, a név jelenik meg felirattal. Megjelenés: az `appearance` mező (`dark`, `light` vagy `system`).

Az indító és a JiME Útitárs ablaka CustomTkinterrel készül; a közös `.venv`-be telepíteni kell: `.venv\Scripts\python.exe -m pip install customtkinter`.

## Indítás

Dupla kattintás a `ParaFactor Board.exe`-n (parancsikon is készíthető róla). Kézzel:

```powershell
.venv\Scripts\python.exe core\launcher.py
```

A `ParaFactor Board.exe` egy kis C# indító (`core/indito/Indito.cs`): a saját mappájából, a közös `.venv` Pythonjával, konzolablak nélkül indítja a `core/launcher.py`-t. Ezért a keret gyökerében kell állnia. A launcher módosítása után nem kell újrafordítani. Ikon: `core/assets/icon.ico` (fehér hatszög, benne „P”; a `core/indito/make_icon.py` rajzolja). Ez látszik az ablakon és a tálcán, mert a launcher saját alkalmazásazonosítót kap (nem a `pythonw.exe` csoportjába kerül), és ez kerül az exe-be is. Fordítás (a Windows beépített .NET-fordítójával):

```powershell
.\core\indito\build.ps1
```

- Egy játékkártyán a gombok a játék műveletei; dupla kattintás a kártyán: az alapművelet.
- `F5` vagy „Frissítés”: újraolvassa a `plugins/` mappát, így egy frissen bemásolt játék újraindítás nélkül megjelenik.
- Ha egy plugin hibás, a kártyája szürke, a hiba oka piros betűvel látszik, és a gombjai le vannak tiltva.

## Szerkezet

| Hely | Szerep |
|---|---|
| `ParaFactor Board.exe` | indító (forrás: `core/indito/`) |
| `core/launcher.py` | az indítóablak (CustomTkinter) |
| `core/plugins.py` | plugin-felderítés, manifest-ellenőrzés, indítás |
| `core/config.json` | a keret neve, logója, nyelve és megjelenése |
| `plugins/<id>/` | egy játék, saját fájljaival |
| `.venv/` | közös Python 3.12, minden plugin ezt használja |
| `.godot-bin/` | közös hordozható Godot 4.7.2 |

## Új játék telepítése

Másold a játék mappáját a `plugins/` alá. A `.`-tal vagy `_`-sal kezdődő mappákat a keret nem veszi figyelembe. A mappában legyen egy `plugin.json`:

```json
{
  "id": "jime",
  "name": "A Gyűrűk Ura – Utazások Középföldén",
  "description": "Rövid leírás a kártyára",
  "icon": "data/map/middle_earth.png",
  "actions": [
    {"id": "narrator", "label": "Útitárs", "run": "start.ps1", "args": ["-NoGame"], "default": true},
    {"id": "game", "label": "Játék indítása", "run": "start_game.ps1"}
  ]
}
```

| Mező | Kötelező | Jelentés |
|---|---|---|
| `name` | igen | a kártya címe |
| `actions` | igen, legalább egy | indítógombok: `label` (felirat), `run` (fájl a plugin mappájában), `args` (paraméterlista, nem kötelező), `default` (dupla kattintásra ez indul) |
| `id` | nem | alapból a mappa neve |
| `description` | nem | a kártya szövege |
| `icon` | nem | kép a plugin mappájában; ha hiányzik, nincs kép, és ez nem hiba |

A `run` lehet `.ps1` (PowerShell, `-ExecutionPolicy Bypass`), `.py` (a közös `.venv` Pythonja), `.cmd`/`.bat` vagy `.exe`. A `run` és az `icon` nem mutathat a plugin mappáján kívülre.

Minden művelet saját konzolablakban indul. A munkakönyvtára a plugin mappája, és a `KERET_ROOT` környezeti változó a keret gyökerére mutat. Ebből éri el a plugin a közös `.venv`-et és `.godot-bin`-t. A JiME szkriptjei ennek hiányában két szinttel feljebb keresik ezeket (`..\..\`), így önállóan is indíthatók.

## Nyelvek

Az indító nyelve az alsó sáv „Nyelv” választójával állítható: magyar, angol, német, francia, spanyol, olasz vagy lengyel. A választás azonnal érvényes, és a `core/config.json` `language` mezőjébe kerül. Az indító ezt a `KERET_LANG` környezeti változóban adja át az elindított játéknak.

- A forrásszöveg a kódban a magyar. A fordítások a `core/lang/<kód>.json` fájlokban vannak `{"magyar szöveg": "fordítás"}` alakban. Ami hiányzik, magyarul marad.
- A `plugin.json` `name`, `description` és a műveletek `label` mezője lehet egyszerű szöveg vagy nyelvenkénti szótár: `{"hu": "Útitárs", "en": "Companion"}`. Ha nincs meg az indító nyelvén, a magyar változat jelenik meg, ha az sincs, az első.
- A hiányzó vagy nem használt fordításokat ez listázza (a JiME plugin szövegeit is): `.venv\Scripts\python.exe plugins\jime\tools\i18n_keys.py`. Az `--update` kapcsoló üres bejegyzésként felveszi a hiányzó kulcsokat.

## GitHub

Az alapprogram és minden plugin külön tárolóban van, egy GitHub-szervezet alatt: a keret a `board`, egy plugin a mappája nevét kapja (pl. `jime`). A gyökér `.gitignore`-ja a `plugins/` mappát kihagyja, a pluginok saját `.git`-tel rendelkeznek.

```powershell
.\github.ps1 board "Új gomb"        # csak az alapprogram: commit + push
.\github.ps1 jime "Javítás"         # csak a JiME plugin
.\github.ps1                        # mindegyik, aminek van változása (üzenet nélkül: "Frissites <dátum>")
.\github.ps1 jime -Org ParaFactor   # első alkalommal: létrehozza a nyilvános ParaFactor/jime tárolót
```

Kell hozzá a GitHub CLI (`winget install GitHub.cli`), egyszeri `gh auth login` és `gh auth setup-git`. A JiME `.gitignore`-ja kihagyja a játékból kinyert, szerzői jogvédett anyagot (lapképek, térkép, jelzők, csatatér-modellek, `downloads/`), a hangfelvételeket, a nagy letölthető csomagokat (hangmodellek, mélységbecslő modell, `jime3d/thirdparty`), és a gépfüggő beállításokat (`narrator/settings.json`, benne a hangszerver jelszavával). Ezeket egy új gépen a saját játékpéldányból kell előállítani (README-3D).

## Tesztek

```powershell
cd core; ..\.venv\Scripts\python.exe -m unittest; cd ..
cd plugins\jime\narrator; ..\..\..\.venv\Scripts\python.exe -m unittest; cd ..\..\..
```

## Ismert korlátok

- A `plugins/jime/downloads/anim_test/` munkafájljai (pl. `tune_light.py`) még a költözés előtti szerkezet szerint keresik a Godotot, nincsenek átírva.
- A `plugins/jime/data/3d/layout_*.json` fájlok `source.image` mezője a régi abszolút útvonalat tartalmazza. Ezt semmi nem olvassa, csak tájékoztató.
