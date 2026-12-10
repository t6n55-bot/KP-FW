# KP FW: status

## Current status (2026-12-10)

The firmware is understood well enough to change a colour mode **in the emulator**. A Custom Image
preset is a 3x3 colour matrix plus a tone curve; both are located, and both have been patched with the
expected result. A hue/saturation-per-sector block (MC) exists in hardware and can be switched on by RAM
pokes in the emulator. Nothing has been changed on a real camera yet. Flashing stays on hold: there is
no demonstrated recovery path ([RECOVERY.md](RECOVERY.md)).

### Solved
- Update-file container: LZ format, all header/integrity fields, unpack/repack (`tools/kpfw.py`).
- Updater checks: no cryptography, only markers and additive sums.
- Debug mode, script mode and the debug shell: memory dumps to SD work without flashing.
- SoC: Milbeaut gen 7 ("M7M"), ARMv7-A, two REALOS cores.
- Emulator: KP 1.31 runs in pentax-rom's QEMU on macOS.
- Colour modes: preset = ROM matrix x Natural's matrix + tone curve. The ROM matrix list, the curve
  generator and its per-preset parameters are found; a ROM matrix patch is confirmed in the emulator
  ([COLOUR_MODES.md](COLOUR_MODES.md)).
- The KF's six extra looks (satobi, harubeni, katen, kyushu, fuyuno, gold) are plain 18-byte matrices.
- Multi-axis colour (MC) block: layout, commit function, on/off switch.
- Boot ROM: read (64 KiB, truncated) and disassembled. There is no resident NAND loader: the ROM decodes
  the firmware stream itself.

### Still open
- Any change on the real camera (first target: a colour patch applied at boot through the zero-flash loader).
- The visible effect of the MC block: the emulator treats it as identity.
- A 3D LUT stage: plan only.
- Tone curve: mapping preset names to the generator's two slider parameters is incomplete.
- Monochrome does not fit the matrix model.
- New menu entries: a new look can so far only replace an existing preset.
- Boot ROM tail past `0x12010000`, the boot-mode strap, and any check before the ROM jumps into the stream.
- Whether the camera's own LZ decoder accepts `kpfw.py` output (it fails the factory envelope; do not
  flash it).
