# ISTA Connection Manager

Small Windows tool that switches the BMW diagnostic software **ISTA+** / INPA
between **K+D/CAN (`STD:OBD`)** and **Ethernet (`ENET`)**. EasyConnect is no
longer needed.

*Private hobby project, not affiliated with or endorsed by BMW AG. Use at your
own risk.*

## Download

Get `ISTA-Connection-Manager.exe` from
[Releases](https://github.com/klappstuhlpy/ISTA-Connection-Manager/releases/latest).
The exe is unsigned, so Windows SmartScreen may warn on first start.

## What switching does

- Sets `Interface=` in every `EDIABAS.ini` it finds. It searches all local drives
  in the usual folders (`EDIABAS`, `EC-APPS`, `ISTA*`, `Rheingold`,
  `Program Files\BMW`, `ProgramData\BMW`) and on `PATH`. For other locations use
  *Files > Add EDIABAS.ini*. Missing or read-only files are reported.
- **ENET:** also sets `[XEthernet] RemoteHost=Autodetect` and removes a stray
  `Header` line left behind by EasyConnect.
- **STD:OBD:** also sets `Port=Com1` in the `[OBD]` section of each `obd.ini`
  next to those files.
- Keeps a `*.bak` copy of each file from before the first change.
- Warns if ISTA, INPA or similar are still running.

## Cable detection

The app shows the status of the ENET and/or K+DCAN adapter and offers
*Switch to …* when the configuration does not match the plugged-in cable. It
only switches when you click.

## K+DCAN adapter

EDIABAS needs the FTDI adapter on **COM1** with a **latency timer of 1 ms**
(Windows resets this, for example on another USB port). *Fix adapter* sets both
after a UAC prompt and restarts the device. Only Windows' own tools run with
admin rights.

## Run from source

Requires Python 3.14 and [Poetry](https://python-poetry.org/).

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

Result: `dist/main.exe`.
