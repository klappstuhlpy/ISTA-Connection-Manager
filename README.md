# ISTA Connection Manager

Kleines Windows-Tool, das die Anschluss-Konfiguration der BMW-Diagnose-Software
**ISTA+** komfortabel zwischen **K+D/CAN (STD:OBD)** und **Ethernet (ENET)**
umschaltet. Das mitgelieferte EasyConnect wird unter der Haube automatisiert,
und anschließend wird der `Interface=` Eintrag in den passenden `EDIABAS.ini`
Dateien aktualisiert.

## Features

- Wechsel zwischen **ENET** und **STD:OBD** per Klick
- Anzeige des aktuell konfigurierten Modus beim Start (gelesen aus `EDIABAS.ini`)
- Automatischer **oder** manueller EasyConnect-Modus (Checkbox)
- Patcht alle bekannten `EDIABAS.ini` Dateien (INPA, ISTA)
- Hell-/Dunkel-Theme passt sich an die Windows-Einstellung an (`sv_ttk`)
- Menüleiste mit *About*-Dialog (zeigt gefundene Pfade)
- Live-Statusanzeige inkl. Progressbar während des Umschaltens

## Voraussetzungen

- Windows (getestet auf Windows 11)
- Python **3.14**
- [Poetry](https://python-poetry.org/)
- Installierte BMW-Tools mit EasyConnect, z. B. unter:
  - `C:\EDIABAS\EasyConnect.exe`
  - `C:\EC-APPS\EasyConnect\EasyConnect.exe`
- `EDIABAS.ini` Dateien an mindestens einem der bekannten Pfade:
  - `C:\EC-APPS\INPA\BIN\EDIABAS.ini`
  - `C:\EC-APPS\ISTA\Ediabas\BIN\EDIABAS.ini`

## Installation

```powershell
git clone https://github.com/klappstuhlpy/ISTAConfigurator
cd ISTAConfigurator
poetry install
```

## Starten

Aus der Poetry-Umgebung:

```powershell
poetry run python main.py
```

Oder, da ein Console-Script registriert ist:

```powershell
poetry run ista-configurator
```

## Build / Kompilieren

Das fertige `.exe` wird mit [PyInstaller](https://pyinstaller.org/) gebaut.

### 1. PyInstaller einmalig zur Dev-Gruppe hinzufügen

```powershell
poetry add --group dev pyinstaller
```

### 2. Poetry-Umgebung aktivieren

```powershell
poetry env activate
```

### 3. Standalone-Executable bauen

Variante A — direkt per CLI:

```powershell
pyinstaller --onefile --windowed --icon=logo.ico --add-data "logo.ico;." main.py
```

Variante B — über die mitgelieferte Spec-Datei:

```powershell
pyinstaller main.spec
```

Das fertige Binary landet in `dist/main.exe`.

> Hinweis: Bei `--add-data` ist unter Windows das Trennzeichen `;` (unter Linux/macOS wäre es `:`).

## Projektstruktur

```
ISTAConfigurator/
├── main.py                        # Entry Point (startet die GUI)
├── main.spec                      # PyInstaller-Konfiguration
├── logo.ico                       # Icon
├── pyproject.toml                 # Poetry-/Build-Konfiguration
├── README.md
└── ista_configurator/             # Python-Paket
    ├── __init__.py
    ├── config.py                  # Konstanten: Pfade, Modi, App-Metadaten
    ├── utils.py                   # resource_path (PyInstaller-tauglich)
    ├── ediabas.py                 # EDIABAS.ini lesen/aktualisieren
    ├── easyconnect.py             # EasyConnect via pywinauto steuern
    ├── tooltip.py                 # Tk-Tooltip-Widget
    └── app.py                     # Tk-GUI
```

## Hinweise zur Nutzung

- **Auto-modify EasyConnect** (Standard): die Comboboxen werden automatisch
  gesetzt und EasyConnect anschließend geschlossen. Während dieser Sekunden
  bitte die Maus nicht bewegen, da pywinauto Pixel-Klicks ausführt.
- **Deaktiviert**: EasyConnect öffnet sich und Du konfigurierst es selbst.
  Sobald Du EasyConnect schließt, übernimmt das Tool den Rest und schreibt die
  `EDIABAS.ini` Dateien.

## Ursprüngliches Repository

<https://github.com/klappstuhlpy/ISTAConfigurator>
