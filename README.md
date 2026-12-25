# ISTA Connection Manager

Kleines Windows-Tool, das die Anschluss-Konfiguration der BMW-Diagnose-Software
**ISTA+** / INPA zwischen **K+D/CAN (STD:OBD)** und **Ethernet (ENET)**
umschaltet. EasyConnect wird nicht mehr benötigt.

## Was passiert beim Umschalten

- `Interface=` wird in allen vorhandenen `EDIABAS.ini` gesetzt:
  - `C:\EDIABAS\BIN\EDIABAS.ini`
  - `C:\EC-APPS\INPA\BIN\EDIABAS.ini`
  - `C:\EC-APPS\ISTA\Ediabas\BIN\EDIABAS.ini`
- **ENET:** zusätzlich `[XEthernet] RemoteHost=Autodetect`; eine von EasyConnect
  hinterlassene `Header`-Zeile wird entfernt.
- **STD:OBD:** zusätzlich `Port=Com1` im Abschnitt `[OBD]` von
  `C:\EDIABAS\BIN\obd.ini`.
- Vor der ersten Änderung wird je Datei ein Backup `*.bak` angelegt.
- Läuft ISTA, INPA o. Ä. noch, erscheint eine Warnung.

## K+DCAN-Adapter

Beim Start wird geprüft, ob der FTDI-Adapter auf **COM1** mit **Latency Timer
1 ms** steht (Windows setzt das z. B. an einem anderen USB-Port zurück). Der
Button *Fix adapter* korrigiert beides (UAC-Abfrage) und startet das Gerät neu.

## Starten

```powershell
poetry install
poetry run python main.py
```

## Tests

```powershell
python -m unittest
```

## Build

```powershell
poetry run pyinstaller main.spec
```

Ergebnis: `dist/main.exe`.

## Ursprüngliches Repository

<https://github.com/klappstuhlpy/ISTAConfigurator>
