# DDLS Command Console

Local click-macro console for *Doomsday: Last Survivors*. It does **not** read game memory, inject into the client, or inspect network traffic. You calibrate real on-screen buttons; the console then moves the cursor with a short arc and a small random offset, and clicks.

Automating the game can still violate IGG’s terms of service. Bans are still possible. Use it on your own account, at your own risk.

## What it does

- **Gather** — runs a calibrated search → node → gather → march sequence, then waits on a countdown you set from the **last node you mined**. When the clock hits `00:00:00`, it sends the gather clicks again.
- **Alliance help** — Help All, either from the HUD hand icon or Alliance → Help.
- **Donate** — Alliance → Technology → Donate, repeated for the count you choose (in-game daily caps still apply).
- **Set rally** — target → Rally → confirm, after you pan the map to the target.

## Requirements

- Windows, macOS, or Linux
- Python 3.10+
- The game running in a **visible** window (official client or emulator such as BlueStacks / LDPlayer)
- If the emulator is started as Administrator on Windows, start this console the same way so clicks are accepted

```bash
cd doomsday-assistant
python -m pip install -r requirements.txt
python run.py
```

The dashboard opens at [http://127.0.0.1:8765](http://127.0.0.1:8765).

## First-time setup

1. Set the game to the resolution you will keep using. Do not move the window after calibration.
2. Open **Calibration**. For each control, hover it in the game and press **F2**, or click **Calibrate** and hover until the 3-second capture fires.
3. Use **Test** on a point to confirm the cursor lands on the right control.
4. On **Gather timer**, enter the duration of the node you just mined (or the remaining time shown in-game). Presets are there for common lengths.
5. Arm the console, enable the modules you want, and keep the game in the foreground.

### Gather timer

The timer is not guessed from the game. You type the last node’s duration. After a gather sequence finishes, the same duration (with a small optional variance) starts counting down. At zero, gather clicks run again if Gather is enabled and auto-repeat is on.

You can also start the countdown without sending clicks — useful if a march is already in flight.

### Click pacing

Settings control jitter radius, cursor travel time, and delay between steps. That only makes the motion less identical from click to click. It is not stealth software and it is not a ban shield.

## Hotkeys

| Key | Action |
| --- | --- |
| **F2** | Capture the cursor position for the point being calibrated |
| **F8** | Emergency stop — halt the current sequence and drain the queue |

## Data

Profiles are stored in:

- Windows: `%APPDATA%\ddls-command\config.json`
- macOS / Linux: `~/.config/ddls-command/config.json`

Override the path with `DDLS_CONFIG`.

## Tests

```bash
cd doomsday-assistant
python -m unittest discover -s tests -v
```
