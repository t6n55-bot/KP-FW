# KP FW: colour modes

## Current status (2026-12-10)

A Custom Image preset is a **3x3 colour matrix** plus a **tone curve**. Both are now located in the
firmware. Swapping a preset's matrix for another one (KF "katen") works in the emulator with an error of
at most 1 per coefficient. Overriding the tone curve with a film curve (Portra 400) reaches the hardware
gamma LUT in the emulator. A third stage, the multi-axis colour block (12 hue sectors, each with its own
3x3 matrix), exists in hardware and can be switched on by RAM pokes in the emulator. Its visible effect
is not shown yet. **Nothing has run on a real camera.** All results so far are from the pentax-rom
QEMU emulator.

### Solved
- What a preset is in hardware: CC matrix + 4 gamma LUTs. Everything else in B2Y is the same for every
  preset.
- The ROM matrix list and its mapping to presets: final CC = (ROM matrix / 8192) x Natural's CC.
- A ROM matrix patch changes the output as predicted, in the emulator.
- The tone curve is computed at run time by `0x4032c8dc`. Two small integers per preset drive it, and
  they come from the Custom Image sliders.
- The curve can be replaced after generation and reaches the hardware LUT.
- The KF's six extra looks are plain matrices that fit the same list.
- MC hue block: layout, commit function `FUN_4032f160`, and the on/off switch (the tail words).

### Still open
- A real-camera test of any of the above (first: one RAM-poke colour change through the zero-flash loader).
- The visible effect of the MC block. The emulator treats MC as identity, so this needs an MC model in
  QEMU or the camera.
- How MC behaves during the still's two B2Y passes: stock programs MC with fixed values for stills.
- The 3D LUT on the YCbCr output before JPEG encode: plan only.
- Mapping preset names to the curve parameters (+4, +8). How Monochrome (`P[0x44] == 6`, a separate
  path `0x4032d7bc`) builds its look.
- Where per-preset gamma "groups" (A, B, own) come from. They are not in per-mode arrays.
- New menu entries: so far a new look can only **replace** an existing preset slot. Adding a 12th preset
  to the menu is not studied.
- Sharpness and noise reduction are not modelled in the emulator.

## About this file

How the KP's Custom Image colour modes ("presets") are built inside firmware 1.31, what has been
changed so far, and what a new colour mode needs. Labels: *observation* = seen in the code or the emulator,
*inference* = follows from observations, *reported* = another project says so, unchecked.

---

## 1. Where colour happens: the B2Y stage

The KP's ISP turns sensor data into YCbCr in the **B2Y** block (registers at `0x20060000..0x20060FFF`).
Several firmware services feed it (K-1 II addresses from pentax-rom, KP checked in 9b):

| Service | Hardware target | Per preset? |
|---|---|---|
| ColorMatrixService | CC1-CC5 `0x200600A0-B0`: 3x3 signed 12-bit, rows sum to 256 (white stays neutral) | **yes** |
| GammaService | 4 x 256 B gamma LUTs `0x24123500..0x24123800`, 4 x 0x400 tone tables `0x24122400..` | **yes** |
| YCbCrMatrixService | YC1-YC5 `0x20060840-50` (RGB to YCbCr) | no |
| ToneControlService | TGCTL/TCYC/TCEP/GAMLV `0x20060800-1C`, u16 table `0x24120800` | no |
| Multi-axis colour (MC) | `0x20060400..0x2006076C` | no (stock writes fixed values) |
| EdgeEnhancementService | tables `0x24124800..` | not captured (not modelled) |

**Each still runs B2Y twice**. Pass 1 uses the preset's matrix. Pass 2 always programs one fixed
matrix `[[391,-136,1],[-54,401,-91],[9,-106,353]]` (purpose unknown, probably review/thumbnail). Capture
the state at the first B2Y start (`0x20060000` gets bit 8), not the last write. The first shot of an
emulator run shows the fixed matrix in pass 1, so use the second shot.

## 2. The colour matrix

### Captured per preset
Default parameters, AWB, ISO 100, colour bars. CC rows, unity 256:

| Preset | CC matrix rows | gamma group |
|---|---|---|
| Bright | [411,-155,0] [-52,432,-124] [3,-166,419] | B |
| Natural | [368,-149,37] [-44,367,-67] [16,-128,368] | A |
| Portrait | [372,-143,27] [-76,430,-98] [-3,-82,341] | A |
| Landscape | [422,-169,3] [-65,454,-133] [-16,-187,459] | B |
| Vibrant | [475,-222,3] [-65,508,-187] [-3,-115,374] | A |
| Radiant | [437,-216,35] [-134,541,-151] [-65,-396,717] | own |
| Muted | [262,-37,31] [-29,312,-27] [3,-33,286] | own |
| Flat | [369,-145,32] [-13,333,-64] [26,-116,346] | own |
| Bleach Bypass | [202,62,-8] [-8,255,9] [57,-11,210] | own |
| Reversal Film | [381,-184,59] [-33,381,-92] [16,-176,416] | own |
| Monochrome | [88,155,13] [86,157,13] [86,155,15] (= luma weights) | A |
| Cross Processing | = Vibrant's matrix | own, R/G/B curves differ |

Saturation and monochrome live in the matrix; contrast and tone live in the curves. The matrices are
already scaled by white balance, so compare presets only under the same WB.

### The ROM list
- KP 1.31: **11 entries x 18 bytes at `0x40B76622`**, nine signed 16-bit values each, Q2.13 (row sum 8192 =
  1.0). Entry order: Natural 0 (identity; entry 5 is also identity), Bright 1, Portrait 2, Landscape 3,
  Vibrant 4 (Cross Processing uses it too), Flat 6, Muted 7, Reversal Film 8, Bleach Bypass 9, Radiant 10.
  Monochrome matches no entry (best error about 195).
- **Model:** final CC = (ROM matrix / 8192) x (Natural's captured CC), in that order. Maximum error 1.8 per
  element; the reverse order gives 9.6 to 52.5 *(observation)*.
- RAM objects (from the emulator): 0x40 bytes per slot, KP array at `0x41055dc8` (11 slots). In the KF build,
  the extra slots differ from plain KP slots **only in word 1, the matrix pointer**. So for this stage a
  look is exactly its 18-byte matrix.
- KF 1.33 has the same first 11 entries byte for byte (at `0x40a27c2e`), then six more after Radiant:
  satobi, harubeni, katen, kyushu, fuyuno, gold (`0x40a27cf4..0x40a27d4e`). (Matching the internal names
  `cim_spring`, `cim_summer`, … to these looks by season order is an inference.)

### Patch confirmed in the emulator
We replaced the Bright entry (`0x40B76634`) with KF katen's matrix in a scratch copy of the flat image.
The emulator captured `[[428,-206,34],[-47,446,-143],[41,-178,393]]` against a prediction of
`[[428,-206,34],[-47,446,-143],[41,-179,394]]` (stock Bright: `[[411,-155,0],...]`).

### Making a matrix
`tools/look_ini.py` takes either a ROM matrix (`--rom`) or a wanted final CC (`--cc`, solved against
Natural's CC). It prints `patch16=ADDR,OLD,NEW` lines for a slot, in the `MODS.INI` format of sinu0's
runtime patcher. It reproduces the katen lines exactly.

## 3. The tone curve

### Chain (observation)
1. The constructor (`~0x4032cfc4`) and, per preset/shot, the caller `0x4032d99c` (call site
   lr `0x4032da98`) call the **curve generator `0x4032c8dc(obj, dst_u16[256], params)`**.
2. The generator writes a 256 x u16 curve on a 14-bit scale (0..16384) into a heap block. In the emulator
   that block is `0x42f935b4`; the address is not guaranteed stable. It blends ROM u16 tone tables (pointer
   array at `[0x4032d1c4]`) with three weights, picked by a level class from a scene value
    (`[0x4032d1b8] >> 6`) and the params. The single `strh` store is at `0x4032ced8-0x4032cee8`, so a hook
   there sees every `dst[k]`.
3. GammaService (`0x4032db58`) copies the result into the service object: source curves at obj+0x1410 /
   +0x1610 / +0x1810 / +0x1A10. Builder `0x4032d2a4` interpolates R/G/B with gains from the object returned
   by `0x405a9840` (+0x28/+0x2c/+0x30, probably WB) and forms a luma curve (77, 150, 29)/256.
4. `0x4032c848` writes **`dst8[k] = min(255, src[k] >> 6)`**, optionally through the ROM u16 table at
   `0x40B90CAC` (4096 entries, 0..4228), and fills the tone tables. The 8-bit tables land in hardware at
   `0x24123500..0x24123800`.

The curves are **not stored in the ROM**: no hit as u8, u16 or subsampled.

### Parameters
The caller builds the params struct on the stack from the live preset object `P = [obj+0x1c14]`
(obj = r4 − 0x1000):

| params field | source | meaning |
|---|---|---|
| +4 | `P[0x84] − 4` | tone slider 1 (moves the k=32 point; contrast-like) |
| +8 | `P[0x0c] − 4` | tone slider 2 (brightness-like shift, clamped −12..12) |
| +0x10 | `P[0x88] − 4` if `P[0x90] != 0` | per-channel offset added to +8 |
| +0xC | `4 − P[0x8c]` if `P[0x90] != 0` | per-channel offset added to +8 |
| +0x14 | 0 | byte; 1 = base 0x100 instead of 0x200 |
| +0x18 | word at `[[obj+0x1c10]+0x7ad4]` | gain, `0x2000` neutral (seen `0x2021`) |

The stored `P` values are 0..8 (= slider −4..+4). `P[0x44] == 6` takes another path (`0x4032d7bc`,
probably Monochrome). The caller skips regeneration when nothing changed (cache at obj+0x1c20..0x1c3c).

Sweep results, (+4, +8) → curve[1, 32, 64, 128]:

| (+4, +8) | curve | character |
|---|---|---|
| (0, 0) | 426, 7670, 10638, 13691 | neutral |
| (0, 1) | 402, 7670, 10870, 13904 | |
| (2, 3) | 479, 9627, 12813, 15120 | lifted |
| (4, −3) | 909, 10089, 12468, 14620 | flat, shadows up |
| (0, −4) | 524, 7670, 9979, 12591 | darker mids |
| (−4, 4) | 216, 3986, 7670, 12138 | contrasty, dark |

Three ways to change tone: (a) set the `P` fields in RAM; (b) patch the constants in the subtractions
at `0x4032d9e0` / `0x4032d9f0` (`sub r1,r1,#4`); (c) overwrite the 256 u16 after each generator return
(used for the film test below).

## 4. Film looks: the Portra 400 test

Source: the sigma-dp2m-cfw film pack (`film_pack.bin`, format "D2MP v1"). Portra 400 = negative #1 with
default paper 3, recipe 15: a Q10 matrix `cmcm` and a 4096-entry `lut_srgb_raw`.

- `tools/film2kp.py PACK NEG_IDX OUT.json [paper]` converts it. The ROM matrix is `cmcm` with its rows
  normalised to sum 1, so white stays neutral; the 0.697 gain moves into the curve. The curve is
  `dst[k] = lut(0.697 · k · 0.18/32) · 64.25`, anchored so that KP k=32 = scene grey (neutral renders 119;
  Portra with the gain also gives 119). In 8 bits, k 0/16/32/64/128/255 → 7/67/119/169/204/237 (KP Natural:
  0/74/119/166/214/255): lifted black, paper white 237, softer shoulder.
- Test harness `tools/emu/look/`. `ov.py` boots QEMU with a gdbstub and overwrites the curve at every
  generator return (breakpoints `0x4032cfc4`, `0x4032da98`). `drive.sh` steps the dial to Natural by reading
  Exif ImageTone after each shot. `lj92.c` decodes the DNG's 14-bit lossless-JPEG strip (ffmpeg cannot),
  `dng2raw.py` writes the sensor input, and `carve.py` pulls JPEGs off the SD image.
- All 11 ROM matrix slots were set to the Portra rows (Q13: 6482,2444,−734 / 1051,7028,113 / 222,992,6978).
  The B2Y gamma0 read back after the shot equals curve >> 6 exactly: **the override reaches the hardware
  LUT.**
- Result on a real KP DNG (Natural, 60x60 patch means, sRGB, stock → Portra): tile 155,144,102 → 161,148,109;
  white disc 183,175,139 → 185,178,149; grout 117,100,57 → 114,98,57; gravel 89,73,36 → 83,67,35. Lighter,
  less yellow highlights, slightly deeper low mids, no pure white. The effect is subtle on this low-chroma
  scene. The film's hue character (12-sector MCAS table, 3D LUT, grain, halation) is missing by design.

## 5. The multi-axis colour (MC) block: per-hue control

The KP's B2Y has the same 12-sector hue block as the Sigma Merrill's ISP. That is where a film's hue
character would go.

### Layout (from pentax-rom `pipeline_regs.txt`, values from the emulator)
| Offset | Name | Content |
|---|---|---|
| +0x400 | MCYC1-5 | Y/Cb/Cr weights, stock 77,150,29 / −43,−85,128 / 128,−107,−21 (same as the Sigma sim) |
| +0x420 | MCB1AB..MCB4CD | hue sector boundaries |
| +0x440 | MCID1-4 | 20 sector ids |
| +0x460 + s·0x40 | MCK<s> / MCL<s> | sector s (A..L): 3x3 matrix, Q10 (0x400 = 1.0), plus limits |
| +0x750..+0x768 | MCYCB* tail | **the on/off switch** (see below) |

Sigma's model (dp2m-emu `isp.rs`) picks a hue sector from Cb/Cr by quadrant and an L1 ratio against MCB,
gets its id from MCID, then applies that sector's 3x3 RGB matrix.

### Commit path (observation)
The B2Y shadow object's dirty byte +6 triggers **`FUN_4032f160(shadow+0x1C8)`**, which writes the whole
block: +0x8 MCYC, +0xC..+0x48 MCB, +0x4C..+0x5F MCID, per sector s the matrix at +0x60 + s·0x24 and the
limits at +0x210 + s·0x18 (helpers `0x40361250 + s·0x138`), and the tail from +0x330. MCYCBBD1 (0x768) is
also written by the caller at `0x40326910`. It runs on every shot.

### Stock state
All 12 presets have the same values: MCB = 0, MCID = 0, sectors B..L identity, sector A =
`[[420,76,16],[38,458,16],[38,76,398]]` (rows sum 512, a half-gain desaturating matrix), tail
`0x20 / 0x150000 / 0x3E / 0x20001 / 7 / 0x05000280`. **Stock firmware does not use a hue table.** The ROM
has one default MC struct at `0x40B9D34C`.

### The switch (13h: observation, emulator)
Live view with Digital Filter **Extract Colour** uses the block through the same commit:
MCB1AB = 0x131, MCB2AB = 0x05730800, MCID1-4 = 0x12121, sector B = greyscale rows (308, 600, 116),
sector C identity, and **tail 0x750 = 0, 0x758 = 0, 0x75C = 0x400, 0x760 = 0, 0x764 = 0, 0x768 = 0**.
The stock tail bypasses MC; the filter tail applies it fully. CCCTL (`0x20060080`) stays 1 either way, so
it is not the switch (this corrects 13g). The filter data is in `MovieDigitalFilterParamServer`: six groups
of 8 Q10 extraction matrices at `0x40B4D2A8`, per-mode RAM records at `0x41056148` (6 x 0x84) and `0x41056460`.

### Tail switch by RAM poke (emulator)
The tail comes from a 4-word table at MC+0x330, stock **`0x410569F8`** = [0x20, `0x40B9D628` → (0, 21, 62),
`0x40B9D634` → (1, 2, 7), `0x40B9D640` → (640, 1280)]. The three arrays are shared with other objects. The
table itself is used only by the live MC object, so the narrow variant writes only the table:

```
0x410569F8 = [0, 0x40B9D650 (= 0,0,1024), 0x40B9D600 (zeros), 0x40B9D600]   -> filter tail on the next still
0x410569F8 = [0x20, 0x40B9D628, 0x40B9D634, 0x40B9D640]                      -> stock tail on the next still
```

No aborts. The old and new pointers differ only in the low byte, so even a torn byte-wise write still
points into read-only data. `tools/emu/mcregs.py` extracts and diffs the MC state per shot from an
emulator run.

### Recipe for a film hue table (plan)
MCB + MCID + 12 sector matrices + the filter-state tail, written through the shadow (+0x1C8) so that
`FUN_4032f160` commits them, for both B2Y passes of a still. Then bring the per-film MCAS sectors from the
Sigma pack into `film2kp.py`. **Before that:** the camera test, one JPEG with the filter tail and stock
sectors. If the tail is the switch, expect a darker, desaturated image (sector A applied everywhere).

## 6. A 3D LUT stage (plan, not verified)

Sigma applies its 17x9x9 YCbCr residual LUT on the ISP's 8-bit YCbCr 4:2:2 output, before the hardware
JPEG encode. On the KP, B2Y writes YW0 4:2:2 semi-planar to DRAM (YW0A00/A10) and the JPEG codec reads those
planes (`JpegCodecService::EncodeProcess` `0x40508AC4`). A CPU pass on YW0 between B2Y end and encode
would be the KP equivalent, with no need to decode anything first. To check: (1) at EncodeProcess the source
Y/C pointers equal YW0A00/A10; (2) the second B2Y pass (preview/thumbnail) needs the same LUT or the
preview won't match; (3) time: about 24 MP on the Cortex-A5 inside the capture timeouts, unmeasured
(1-2 s is a guess).

## 7. Getting a colour mode onto the camera

| Route | State | Risk |
|---|---|---|
| Patched flat image in the emulator | **works** | none |
| Zero-flash runtime patch: script mode runs `startup.ttl`, which loads sinu0's RAM loader; the loader starts `patcher.kphb`, which applies `patch16`/`patch32` lines from `C:\KPHB\MODS.INI`, writing code/ROM data through the `0xC0000000` RW alias (sinu0 `docs/stage4-stage6.md` §5, `tools/zeroflash_sd.py --mode patcher`) | *reported*: passes their `tests/test_zeroflash.py` on stock 1.31 in QEMU; their loader in dump mode has run on a real KP; **colour patches not tried, in QEMU or on a camera** | low: nothing written to NAND beyond the script-mode flag; remove the card and the camera is stock |
| RAM pokes for MC / curve (`P` fields, table `0x410569F8`) from the same loader | rehearsed in the emulator by gdb | low, same as above; heap addresses must be found at run time |
| Flashing a modified update file | **on hold** | brick risk with no demonstrated recovery; `kpfw.py` output fails the factory envelope. See [RECOVERY.md](RECOVERY.md). |

*Inference on timing:* in script mode the patcher runs after the GUI is up, not before the firmware starts. Code patches may then hit code already in the I-cache or already executed. Data patches such as a ROM matrix are read again on every shot (10b: the RAM slot only points at the matrix), so they should take effect on the next shot. Step 1 below checks this.

Next steps, in order:
1. In the emulator: a `MODS.INI` with the katen `patch16` lines, applied by sinu0's patcher through the
   zero-flash script route. Confirm the CC changes on the next shot, as it did with the static patch.
2. Same card on the camera: one Custom Image shot, Exif ImageTone checked, compared with stock.
3. MC tail poke on the camera (one JPEG) to see whether the block is live in the still path.
4. A tone-curve override from the loader (hook or `P` fields), then the full Portra recipe.

## Tools

| Tool | Purpose |
|---|---|
| `tools/look_ini.py` | ROM matrix or target CC → `patch16` lines for a preset slot |
| `tools/film2kp.py` | Sigma DP2M film pack recipe → ROM matrix + 256 x u16 curve (JSON) |
| `tools/ci_matrix_ini.py` | earlier matrix → INI helper (superseded by `look_ini.py`) |
| `tools/emu/ciregs.py` | per-shot CC matrix and gamma LUTs from an emulator MMIO log |
| `tools/emu/mcregs.py` | per-shot MC block state and diffs |
| `tools/emu/bp_trace.py` | boot with gdbstub, breakpoint log (used for the curve generator) |
| `tools/emu/look/` | Portra test: curve override (`ov.py`), dial driver (`drive.sh`), DNG decode (`lj92.c`, `dng2raw.py`), JPEG carve (`carve.py`) |
