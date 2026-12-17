# mp433remote

MicroPython remote for DI-O/Chacon 433 MHz sockets, with a web UI, display and button.
Runs on: Raspberry Pi Pico W / Pico 2 W, M5Stack AtomS3R, M5Stack Core, M5Stack NanoC6/NanoC3.

## Layout
- board.py picks the board from sys.implementation._machine; all other modules choose pins from it.
- dio433.py: radio protocol (26-bit sender, group, on/off, 4-bit unit, each frame sent 10x).
- switches.py: switch table + saved state (switchstate.json on the board, keyed by sender:unit).
- webserver.py: static page + /api/state (polled every 1s) + /api/l{n}on|off; old /l{n}on still works.
  Status polls do not count in nrequests, so an open page does not keep the display on.
- main.py: asyncio UI loop; button: long press = switch mode, tap = next, long = flip, 10s timeout.
- timesync.py: local gateway (SSID contains "xwaregw", returns local time) or NTP (UTC -> CET/CEST);
  re-syncs daily at 03:30, hourly while failing.
- button.py: debounced up/down state + press queue (fixed-size, no allocation in the IRQ handler).

## Deploy
- mpremote is at ~/Library/Python/3.9/bin (not on PATH in non-interactive shells).
- ./copyToDevice.sh copies everything for the connected board; for small changes:
  `mpremote cp <files> :`
- Copy files but do NOT reset the board: I reset it myself.
- `mpremote repl` needs a real terminal; it fails from Claude's shell.

## Rules
- MicroPython, not CPython: no new heap allocation in IRQ handlers; keep RAM use small (Pico W).
- Never transmit at boot: saved switch states are only displayed.
- Test host-side with stub modules (machine, board, lcd, dio433) in the scratchpad, not the repo.
- wifiConfig.py holds credentials: never commit it.
