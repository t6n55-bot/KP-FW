# KP FW

## Current status (2026-12-10)

- **Colour modes:** a Custom Image preset is a 3x3 colour matrix plus a tone curve. Both are located, and
  both have been replaced in the emulator with the predicted result. A Portra 400 film look runs in the
  emulator from a real KP raw file. The 12-sector hue block in the ISP can be switched on in the emulator.
  **Nothing has been changed on a real camera yet.**
- **Camera access:** debug mode, script mode and an SD-loaded RAM loader work on a real KP. They write
  nothing to the firmware area; the boot ROM was read this way.
- **Flashing: on hold.** There is no demonstrated recovery path if a flash goes wrong.

### Solved
- Update-file format and integrity checks (no cryptography), with a tool to unpack and verify it.
- The KP 1.31 firmware runs in the pentax-rom QEMU emulator on macOS.
- Where colour and tone come from: ROM matrix list, curve generator, slider parameters, hue block.
- The boot ROM: read and disassembled; there is no hidden loader in NAND.

### Still open
- The first colour change on the real camera, applied at boot from the SD card (zero-flash).
- The visible effect of the hue block; a 3D-LUT stage; adding new menu entries rather than replacing presets.
- A tested recovery path (ROM tail, boot-mode strap, I2C monitor pins) before any flash.

## What this is

Research toward **improving the Pentax KP's firmware** (version 1.31), starting with **new colour
modes**: Custom Image looks beyond the stock eleven, such as film emulations, the KF's newer looks, or
per-hue colour control. The work is reverse engineering of Ricoh's own firmware, tested first in an
emulator, then on a real camera without flashing.

This repository started as "can the Ricoh GR III recipes be ported to the KP?". The answer was no (different
SoC generation and build), but the work mapped the KP firmware well enough to change it directly.

## Documents

| File | What it is |
|------|-----------|
| [COLOUR_MODES.md](COLOUR_MODES.md) | How the colour modes work in the firmware, what has been changed, how to make a new one, and how it can reach the camera. |
| [RECOVERY.md](RECOVERY.md) | Boot chain, what an update writes, failure cases, every recovery candidate and its blocker, safe zero-flash access, the plan. |
| [STATUS.md](STATUS.md) | Short status report: where the project stands, what is solved, what is open. |

## Tools

| Path | What it is |
|------|-----------|
| `tools/kpfw.py` | Pure-Python KP firmware container tool: verify, unpack, pack, roundtrip. |
| `tools/look_ini.py` | A colour matrix (ROM form or wanted final matrix) → `patch16` lines for a Custom Image slot. |
| `tools/film2kp.py` | A Sigma DP2M film-pack recipe → KP matrix + tone curve (JSON). |
| `tools/ci_matrix_ini.py` | Earlier KF → KP matrix helper (superseded by `look_ini.py`). |
| `tools/emu/` | Boot and drive the KP in the emulator (`boot.sh`, `k.sh`), extract colour registers per shot (`ciregs.py`, `mcregs.py`), breakpoint tracing (`bp_trace.py`). |
| `tools/emu/look/` | The film-look test: curve override, dial driver, DNG decoder, JPEG carver. |

### `tools/kpfw.py`

Needs Python 3, no dependencies, and a KP firmware update file (`FWDC232B.BIN`) that you download yourself
from Ricoh. Firmware images are not included (copyright).

```
python3 tools/kpfw.py verify    FW.bin                       # check all checksums and integrity fields
python3 tools/kpfw.py unpack    FW.bin main.bin sub.bin      # decompress main and sub images
python3 tools/kpfw.py pack      TEMPLATE_FW.bin main.bin sub.bin OUT.bin
python3 tools/kpfw.py roundtrip FW.bin OUT.bin               # unpack, recompress, pack, verify
```

`verify` should report every field OK (tested on 1.11, 1.30, 1.31). `main.bin` is the code image, mapped at
`0x40000000`; load it in Ghidra as ARMv7-A little-endian. **Never flash `pack` or `roundtrip` output:** it
decompresses correctly but its stream is shaped differently from Ricoh's, and nothing shows the camera
would accept it.

### Running the KP in the emulator (macOS)

The [pentax-rom](https://github.com/hcarvalhoalves/pentax-rom) QEMU fork has a `pentax-kp` machine that runs
the unmodified KP 1.31 firmware: menus, dials, live view and stills to the emulated SD card. It models the
boot ROM, so it tests code changes, not update files.

1. Clone and build per its `prime-iv/README.md` (`git submodule update --init --depth 1 qemu`, then
   `configure` + `ninja qemu-system-arm contrib/plugins/libk1hle.dylib`). Needs Homebrew `ninja`,
   `pkg-config` and `glib`.
2. In a work folder (set `KPEMU`), build the inputs with that repo's tools: `pdecomp.py FWDC232B.BIN plain.bin`,
   `respkg.py FWDC232B.BIN drives`, `mknand.py nand.img`, `mksd.sh sd.img 256 100_0101`. `plain.bin` equals
   `kpfw.py unpack`'s `main.bin`.
3. `tools/emu/boot.sh RUNDIR &` starts it headless with an MMIO log and a QMP socket. `tools/emu/k.sh RUNDIR
   key spc 1000` presses keys, `k.sh RUNDIR shot NAME` takes a screenshot, `k.sh RUNDIR mark TEXT` marks the log.
   Keys: `;`/`'` step the function dial (C1 = Custom Image), `-`/`=` the setting dial.
4. `tools/emu/ciregs.py RUNDIR out.json` extracts each shot's colour matrix and gamma LUTs;
   `tools/emu/mcregs.py` the hue block.

The emulator keeps settings in `nand.img`; work on a copy. The upstream `run.sh` needs GNU `timeout`
(`brew install coreutils`); `boot.sh` avoids it.

## Safety

- Read [RECOVERY.md](RECOVERY.md) before doing anything on a camera. Flashing a modified image can brick it,
  and no recovery path has been demonstrated.
- Prefer zero-flash methods: anything loaded from the SD card at boot is gone when the card is removed.
- Debug-mode actions that write calibration data or format NAND exist. RECOVERY.md lists what never to run.

## Not included

- Firmware images (`*.bin`, `*.frm`) for the KP, KF, K-1 II, GR II and GR III. Get them from the vendor.
  `tools/kpfw.py verify` tells you whether your file has the expected layout.
- Camera dumps (boot ROM, NAND, RAM, calibration data) and emulator captures.
- Third-party documents (a German forum guide to the Pentax debug mode, a print of
  [this Pentaxians thread](https://pentaxians.com/viewtopic.php?t=51862)).

## Related projects

- [hcarvalhoalves/pentax-rom](https://github.com/hcarvalhoalves/pentax-rom): emulator and patch builder for
  several Pentax bodies.
- [sinu0/pentax-kp-fw](https://github.com/sinu0/pentax-kp-fw): KP zero-flash loader, runtime patcher, notes.

## Disclaimer

Independent research for interoperability and education. Not affiliated with or endorsed by Ricoh Imaging,
Pentax, Socionext or Fujitsu. Use at your own risk.
