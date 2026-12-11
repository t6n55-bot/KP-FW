# KP FW: recovery

## Current status (2026-12-10)

**There is no demonstrated way to recover a KP whose NAND holds a firmware that does not boot.** Every
candidate path below needs hardware access, missing pieces, or both. So nothing gets flashed, not even an
unmodified repack. The camera access described here is **zero-flash**: debug mode, script mode and an
SD-loaded RAM loader, which only read and write the SD card. The one exception is two settings flags that
Ricoh's own code writes to internal memory. The boot ROM has been read and disassembled. It has an SD
boot path with no signature check, but that path needs a boot-mode strap that has not been located on the board.

### Solved
- Update file format and every integrity field: additive sums and markers, no cryptography.
- What the in-camera updater checks before it writes, and what it writes: the compressed stream from file
  offset 0x200 to NAND blocks 1..0xbf.
- `C:\FWBYPASS` only suppresses factory flashing; it bypasses no check.
- The running firmware does not re-check itself at boot.
- RX113 supervisor: a failed handshake with the main SoC is tolerated, not acted on.
- **No resident software loader and no software decompressor exist.** Block 0 holds a `FUJITSU!` header and
  two lookup tables; the boot ROM drives the **NAND controller to decode the compressed stream in hardware**
  (mode-3 read of 128 blocks into DRAM 0x40000000, per-page ECC), then jumps to the flat entry 0x40300000.
  The whole 128 KiB ROM contains no LZ loop and no hash/signature. The old "block-1
  conflict" is moot.
- Boot ROM read from a camera without flashing (64 KiB at `0xffff0000`) and disassembled. Boot-mode dispatch, SD boot
   (mode 4), link download and an I2C-slave monitor are understood statically.
- The camera's debug and script modes can be entered and used without flashing.

### Still open
- **The ROM tail**: read on the camera (64 KiB from `0x12010000`; the whole ROM is 128 KiB of which about 96 KiB is used). It holds no
  signature or hash check: the helper every final jump goes through is a data-cache clean/invalidate, and there is no software
  decompressor in the ROM. **Resolved:** the NAND stream is decoded by the **NAND controller in hardware** during the
  mode-3 read (`FUN_120037d0(0x40000000, 0x80, 3)`), not by software; the decoder itself is not a routine we can read or emulate.
  Still open: who sets the link-download gate byte `0x010000bc` (nothing in the ROM does).
- Which board strap or pad drives `[0xd0000000]` bits 0-2 (boot mode) and bit 12 (I2C monitor).
- Whether the camera's LZ decoder accepts a stream that decompresses correctly but is shaped differently
  from Ricoh's own (`kpfw.py` output fails the factory envelope).
- Which bus the mode-4 link at `0x38010000` is (USB or serial), and who sets its gate byte
  `0x010000bc`.
- Which board pads carry the I2C bus the ROM monitor uses, and its slave address.
- What RAM is at `0xc0000000` (the no-DRAM-init load address).

## About this file

What happens between power-on and the running firmware, what a firmware update writes, and what is
known about getting a KP back if a write goes wrong. Labels: *observation* = seen in the code, the emulator
or on a camera, *inference* = follows from observations, *reported* = another project says so, unchecked.

---

## 1. The boot chain, as now known

```
power switch → RX113 supervisor (sub image, 0xFFFE0000) powers the main SoC, handshakes on PE.6/PE.7, P9.0/P9.1
             → boot ROM (linked at 0x12000000, readable at 0xffff0000), reads [0xd0000000]
                 bit 0x1000 → I2C-slave monitor (0x12002a18)
                 &7 = 0..3  → NAND: block 0 "FUJITSU!" header + LUTs → NAND controller decodes the stream
                              (blocks 1..128, hardware mode-3 read) into DRAM 0x40000000 → jump to DspCore entry 0x40300000
                               (bad block 0 → I2C monitor)
                 &7 = 4     → SD: DATAnnnn.BIN or SDRAM.PAR + SD.DAT → load → jump
                               (no card/file → wait for the 0x38010000 link → else NAND as above)
                 &7 = 5..7  → hang
             → DspCore (0x40300000) parks core 1, which jumps to CpuCore 0x40020000
```

- **Decompressed main image**: `[0, 0x100b8)` SD-Writer, 0xFF padding, `[0x20000, 0x300000)` CpuCore,
  `HOKKTKIYHTNTMU` version header at `0x2fff00`, `[0x300000, 0x12fffe8)` DspCore (the app).
- **NAND**: block 0 = `FUJITSU!` header with the parameter words (load base 0x40000000, 0x80 blocks,
  entry 0x40300000, 4 "sram" blocks) and two LUTs ("sram code" → blocks 61-64, "sdram code" → blocks 1-128
  in order). Blocks 1-128 hold the compressed stream, byte-identical to the update file where it can be
  compared. Blocks 61-63 are zeros; block 64 is mostly zeros, then a small image. After the raw region comes
  the FTL logical volume with the file systems (`A:` command lists, `B:\Mode.bin` flags, calibration).
- **Corrections on the way:** earlier readings assumed a resident "stage-2 loader" in
  NAND (the SD-Writer's "sram code"). Reading block 0 and the boot ROM disproved it. The `0xa0000000` "ROM window" is not CPU-mapped
  (AP=0, data abort).

## 2. What a firmware update does

The menu updater (`LoadFirmwareForUser` `FUN_405f8158`) reads `C:\FWDC232B.BIN` and checks, **before any
write**:
- battery OK, file size == `0x1201610`;
- header type (`0x24`), "compressed" flag (`0x1f6`), project `0x245` (`0x18`);
- marker pairs `{0x245·0x10001, 0xA55A5AA5}` at file `0x1f8` and `0x1201600`;
- whole-file u32 sum == 0 (skipped if the compensator word at `0x120160c` is `0xFFFFFFFF`);
- RX113 sub image: sub+0x80 == project, markers, 0x8000 big-endian word sum == 0 (skippable the same way).

**Not checked by the updater:** `0x34`, `0x38`, `0xa0`, `0xa4`, `0xb0`, `0x44`. A file with a wrong `0x38`
but a correct whole-file sum is accepted and written. The safe negative test is a wrong whole-file sum.

Write path: file bytes from `0x200` in 128 KiB chunks to NAND blocks 1..0xbf, each written, verified, and
rewritten on failure; bad blocks are skipped. Then the resources. The lower 3 MB of the image (SD-Writer,
CpuCore) are part of the rewritten stream; they are **not** an independent fallback. Chunks 60-63 are
written twice (purpose unknown).

## 3. Failure cases

| Case | What happens | Recovery |
|---|---|---|
| A: rejected before write | size/type/project/marker/whole-file-sum error | none needed; camera unchanged |
| B: written, does not boot | block 0 intact, stream bad → ROM decodes and jumps into garbage, or hangs | **none demonstrated** (see 4) |
| C: block 0 damaged | ROM falls into the I2C monitor | I2C monitor with wires, if the pins are reachable (4e) |

Case B is the realistic risk of a bad mod, and it is exactly the case the ROM's automatic fallbacks do not
cover: with block 0 intact the ROM never reaches the I2C monitor, and in modes 0-3 it never looks at SD.

## 4. Recovery candidates

### 4a. Ricoh service
Always possible in principle; replaces or reprograms the board.

### 4b. Boot ROM mode 4: SD boot
The ROM loads `DATAnnnn.BIN` (header: size, entry, 36 parameter words) or `SDRAM.PAR` + `SD.DAT` from the
SD root, with **no checksum, hash or signature in the code read so far**. With parameter word 0 = 2 it needs
no DRAM init and loads to `0xc0000000`. A card could carry the SD-Writer (4c) or a small rescue program.
**Blocker:** mode 4 needs `[0xd0000000] & 7 == 4`, a board-level strap that has not been located. sinu0 reports
no retail button combination that reaches it on board revision 0x0F.

### 4c. The SD-Writer
`main[0:0x100b8]` is Ricoh's factory NAND programmer (`FUN_40006adc`). It runs only if
`[0xd0000000] & 7` is 0 or 4. It reads `SDRAM.PAR`, `NAND.PAR` and `DATA.BIN` from SD, writes the "sram code"
and "sdram code" partitions with bad-block LUTs (`FUN_400012c8`, `FUN_40000e68`), then the LUTs and the block-0
descriptor ("write lut", "complete!"). With block 0 and the stream now known, the content of a `DATA.BIN`
could probably be built from the update file plus the block-0 parameters *(inference)*. Do **not** build it
from the raw NAND dump: the firmware's raw page read (`0x4062D5F8`) shifts the last 512-byte sector by 2 bytes
(reported). **Blocker:** reaching mode 0/4 with the SD-Writer loaded, i.e. the same strap as 4b.

### 4d. Mode-4 link download
After an SD failure in mode 4, the ROM waits ~2000 ticks for a host on `0x38010000` (IRQ 0x67) and accepts
`AA BB CC` + 8-byte commands: 0x10 parameters + DRAM init, 0x11 image ≤ 4 MiB + jump. **Blockers:** the
mode-4 strap, and the gate byte `0x010000bc` that nothing in the dumped ROM sets (probably in the tail).

### 4e. I2C-slave monitor
`0x12002a18` turns the F_I2C controller at `0x2c013000` into a slave (address most likely `0x1F`) with
memory read/write (8/16/32-bit), DRAM init and jump commands. An I2C master on that bus could load and start
a program with nothing on NAND or SD. **Blockers:** it is reached only with strap bit `0x1000` or a broken
block 0 (not case B); which board pads carry the bus at ROM time is unknown. The same controller talks to the
accelerometer (slave `0x1C`) in normal operation, so its pads are the obvious candidates.

### 4f. RX113 supervisor
On a failed handshake it logs `HS error, SD BOOT mode.`, waits (no timeout) for a pulse on P1.0 if PD.1 is
high, then software-resets itself. It drives no boot-mode line: it **tolerates** an SD-booted main SoC, it
does not cause one. Board-revision straps: P0.7/P0.2 ("CPU MODE" 3 = PP Final).

### 4g. JTAG or direct NAND reprogramming
Hardware-level; no work done here.

### Leads closed
- `RestoreFlashMemoryDrive*`, `OutputBackupFileUsed`, `WriteCameraLogData`: calibration-drive helpers, not a
  flash backup.
- `SYS_dmacopy`: a DMA self-test, not an arbitrary read.
- `DSP_ROM_STORE`: data-aborts at `0xa0000000`. Do not run again.
- The CpuCore "On Firmware Update Sequence": a pause handshake, not a recovery loader.

## 5. What can be backed up without flashing

| Backup | How | Use |
|---|---|---|
| NAND block 0, the stream blocks, the live MMU table, the boot ROM (64 KiB) | sinu0's RAM loader, dump mode | reference; **not** directly flashable (raw-read artefact) |
| `KB581.ADJ`, `KB581CPU.ADJ`, `KB581NF.ADJ`, `KB581WIF.DAT` | Debug Menu 2 | calibration data |
| `NANDFS.IMG` (two FAT16 partitions) | `[SAVE_NANDFS]` | logical file systems incl. `cmd_dc.txt`, `Mode.bin` |
| `KB581.DMP` (RAM `0x40020000..0x41300000`) | `[FW_CODE_AREA_DUMP]` | running image check |

Such dumps are camera-specific (serial numbers, calibration): keep them private.

## 6. Zero-flash access (what is safe today)

- **Debug mode:** SD root with the mode-set file `00078380.581` (`[OPEN_DEBUG_MENU]` etc.) and the 10-byte
  `DEVELOP.MOD`, card door open. Cold-boot entry on a real KP: power switch ON + door open, then
  insert the battery (reported). Only one action token runs per boot.
- **Persistent flags** (DEBUG, SCRIPT EN, SERIAL INPUT, log levels) live in the CAMERA_MODE NAND sector,
  backup `B:\Mode.bin`. They are written at shutdown and take effect at the **next** boot, hence the "two power
  cycles". Setting them is a NAND write by Ricoh's own code.
- **Script mode:** with SCRIPT EN set, `C:\script\startup.ttl` (Tera Term macro) runs at every normal boot
   (door closed); `sendln` reaches the debug shell. While `startup.ttl` is on the card, trigger files are
  ignored. `AUTORUN.581` / `CHKDAT.581` preempt it, so keep them off the card.
- **Shell:** `SYS_md <addr> -s <size> -f C:\FILE` dumps memory to SD. `SYS_reg get/set` is a
  single-access peek/poke.
- **RAM loader (sinu0):** `startup.ttl` loads code from the card into RAM at every boot; without the card the
  camera is stock. This is the route for colour tests ([COLOUR_MODES.md](COLOUR_MODES.md)).
- **Undo:** a mode-set card with `[SCRIPT_EN_MODE DIS]` / `[DEBUG_MODE DIS]`, or the debug menu.

### Never run
- The `.ADJ` / `CPU.ADJ` / `.USR` "SD=>CAMERA" handlers: they write calibration data.
- `MED_nfformat`, `MED_nfdriveformat`: format the NAND.
- `DSP_ROM_STORE` (aborts) and `SYS_md 0x01000000 -s 0x80000` (hangs).
- `SYS_mm` / `SYS_reg set` without a written-down reason: arbitrary memory writes.
- Blind address probing: a bad address can hang rather than abort.
- Flashing any output of `kpfw.py pack` / `roundtrip`.

## 7. Plan

Read-only and RAM-only steps first; each SD card is rehearsed in QEMU before it goes into a camera.

| Step | What | State |
|---|---|---|
| 1a | Read the ROM tail: probe `0xfffe0000` for a mirror + read DACR (one card) | planned |
| 1b | Unicorn harness running the real ROM in mode 4 | not started |
| 1c | Canary `DATA0001.BIN` (word 0 = 2, loads to `0xc0000000`, writes a marker, toggles the card LED) | not started |
| 2 | Static reading of the I2C monitor | **done** |
| 2+ | Find the I2C pads on the board; decode the IRQ `0x97` path | open |
| 3 | A known-good zero-flash SD app on the camera as a baseline | partly (a read-only dump loader works) |
| 4 | Any NAND write | **gated**: needs a demonstrated recovery path (tested, not inferred) and a full backup |

Offline check that would help: does block 0 page 0 carry the same 36-word parameter table as
`DATAnnnn.BIN` (word 0 / word 1 values, real DRAM parameters)? If so, the `0x40000000` canary path becomes
viable as well.

## 8. Other open questions
- Who reads header `0x1f0` (compressed sub length)?
- Is the camera's LZ decoder stricter than pfwtool's block rules? (The decoder is the NAND controller
  in hardware — not exercisable offline; keep repacks patch-in-place with stock block boundaries/sizes.)
- Why did `SYS_md 0x01000000 -s 0x80000` stall although the MMU maps it with full access?
- Why does the debug menu's MEMORY DUMP write only zeros?
- What does "adjust data backup file is used", logged at every boot, mean?
- What does `DEVELOP.MOD`'s content mean?
