# ISTA Connection Manager

Kleines Windows-Tool, das die Anschluss-Konfiguration der BMW-Diagnose-Software
**ISTA+** / INPA zwischen **K+D/CAN (STD:OBD)** und **Ethernet (ENET)**
umschaltet. EasyConnect wird nicht mehr benötigt.

## Download

Fertige `ISTAConfigurator.exe` unter
[Releases](https://github.com/klappstuhlpy/ISTAConfigurator/releases/latest).

*Privates Hobby-Projekt, nicht mit der BMW AG verbunden oder von ihr unterstützt.
Nutzung auf eigene Gefahr.*

## Was passiert beim Umschalten

- `Interface=` wird in allen gefundenen `EDIABAS.ini` gesetzt. Gesucht wird auf
  allen lokalen Laufwerken in den üblichen Ordnern (`EDIABAS`, `EC-APPS`, `ISTA*`,
  `Rheingold`, `Program Files\BMW`, `ProgramData\BMW`) und im `PATH`. Andere Orte:
  *Files > Add EDIABAS.ini*. Fehlende oder schreibgeschützte Dateien werden
  angezeigt.
- **ENET:** zusätzlich `[XEthernet] RemoteHost=Autodetect`; eine von EasyConnect
  hinterlassene `Header`-Zeile wird entfernt.
- **STD:OBD:** zusätzlich `Port=Com1` im Abschnitt `[OBD]` von
  `obd.ini` neben den gefundenen Dateien.
- Vor der ersten Änderung wird je Datei ein Backup `*.bak` angelegt.
- Läuft ISTA, INPA o. Ä. noch, erscheint eine Warnung.

## Kabel-Erkennung

Die App zeigt den passenden Status für ENET bzw. K+DCAN und bietet
*Switch to …* an, wenn die Konfiguration nicht zum angeschlossenen Kabel passt.
Umgeschaltet wird nur auf Klick.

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
