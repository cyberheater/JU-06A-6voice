# JU-06A: six voices in JUNO-60 mode

Firmware patch toolchain that turns the Roland Boutique **JU-06A** (System Program 1.02) into a **6-voice**
instrument in JUNO-60 mode. JUNO-106 mode stays exactly as Roland made it (4 voices).

**Status (27 Nov 2026): working on the unit.** All six voices sound in JUNO-60 mode; JUNO-106 unchanged.
Still to do: stability over long sessions, mix balance, and removing a diagnostic shortcut (see *Open items*).

**Built on the work of [enorrmann/roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng).**
That repository's reverse engineering of Roland's DSP made this project possible - see [Credits](#credits).

> No Roland firmware or code is included in this repository. `build.py` builds the patched update from **your own
> copy** of Roland's `BQ_UPD.BIN` (System Program 1.02, MD5 `04e16be0759ce69f77e5d29981c3edd5`).
> Flashing modified firmware is at your own risk. The loader and the Updater are never touched, so update mode
> (hold **ARPEGGIO ON/OFF** at power-on) always lets you go back to Roland's file - but no guarantee is given.

## How it works

| part | what was done |
|---|---|
| DSP time | Roland's JUNO-60 DCO (257 instructions) rebuilt at 2x oversampling: 147 instructions (`dsp/make_dco2x.py`). The freed time pays for a third voice per DSP core. Measured budget: ~1,560 instructions/sample/core. |
| DSP code | Voice 5 (core 0) and voice 6 (core 1) are Roland's voice B + DCO B, relocated operand by operand (`dsp/make_vc.py`), merged into one program each and loaded into the JUNO-60 mode's empty helper slots (core 0 `0x6700`, core 1 `0x6000`). The core-0 output stage gets 4 extra instructions to mix them in (`dsp/make_post.py`). |
| ARM code space | A small C blob is appended to the Appli image, copied to `0x60340000` at boot; the RTOS heap start moves up (`arm/fwpatch.py`). |
| voice control | Roland's synth object drives voices 1-4 through 5 per-voice sub-objects. A shadow copy drives voices 5-6 with Roland's own handlers (`arm/blob/six_ctl.c`). |
| allocator | Roland's `key_asgn.cpp` ported to C for N voices (`arm/blob/ka6.c`): poly, poly+portamento, solo, unison. At N = 4 it reproduces Roland's output exactly (26,448 random steps, 0 differences). Used in JUNO-60 with chain off; JUNO-106 and chain mode use Roland's allocator. Unison stacks all 6. |
| loading | The model loader is hooked to queue the new programs in JUNO-60 mode (queues raised 8 -> 12) (`arm/blob/six_load.c`). |

Lessons that cost a flash each (details in `docs/STAGE3_ARM_plan.txt`): code at a new DSP address does not run -
only the slots the model loads do; every DSP program has exactly one `ff71` / `ff70` marker pair; bank-0 data must
stay below `0x400` and bank-1 within `0x2000-0x203F`.

## Build

Requirements: Python 3 with numpy, `arm-none-eabi-gcc`, and a clone of
[enorrmann/roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng) (its DSP assembler/disassembler).

```sh
git clone https://github.com/enorrmann/roland-plugout-reveng ~/roland-plugout-reveng
python3 build.py /path/to/Roland/BQ_UPD.BIN            # -> out/BQ_UPD.BIN
```

The script checks the input is Roland 1.02 and prints the MD5 of the result; `ccf834ef839eca14bc3e5cdc4459df99` is
the build tested on the unit.

Emulator tests (unicorn; `pip install unicorn capstone`): `sh run_tests.sh`

## Flash

1. Hold **ARPEGGIO ON/OFF** while switching on: the JU-06A appears as a USB drive.
2. Copy `out/BQ_UPD.BIN` to it, eject, press **ARPEGGIO ON/OFF**, wait for "OK", switch off.
3. To go back: the same with Roland's original `BQ_UPD.BIN`. Never use the names `BQ_ROM.BIN` / `PX11_ROM.BIN`.

## Layout

```
build.py          end-to-end build from Roland's BQ_UPD.BIN
container/        BQ_UPD.BIN container: LZSS (byte-exact with Roland's), safe rebuild (loader/Updater/SUB-CPU kept)
dsp/              2x DCO, voice 5/6 relocation, 6-voice output stage, offline lift harness
arm/              image extension, C blob (hooks, shadow synth, allocator, loader), unicorn emulator, tests
probes/           the hardware probes used to find the DSP rules
docs/             the full notes of every stage, including the dead ends
```

## Open items

- `ka6.c` also hands voice 5-6 notes straight to the synth (a diagnostic shortcut from a test build); check whether
  the parameter store delivers them by itself, then remove it.
- Core 1 runs ~1,554 instructions/sample, close to the measured limit; test heavy patches and long sessions.
- The output stage now mixes 3 voices on each of its two paths (Roland: 2); check the level balance.

## Credits

This project stands on **[enorrmann/roland-plugout-reveng](https://github.com/enorrmann/roland-plugout-reveng)**,
a reverse engineering of Roland's PLUG-OUT / Boutique DSP (SYSTEM-8, SYSTEM-1, TB-03 and first-generation
Boutique firmware) with measurements on real hardware. Without it, the JU-06A's DSP code would have been opaque
words. What this project used from it:

- **The DSP instruction set and its documentation** (`docs/vol2_dsp_core_isa`): variable-length instructions,
  the length rule, the operation forms - the basis of every instruction count and budget figure here.
- **The assembler / disassembler** (`asm/disasm.py`, `asm/asm.py`) with an exact round trip: the 2x DCO and the
  6-voice output stage are edited as assembler text with it (`dsp/asmtext.py` wraps it; `build.py` needs a clone).
- **`dsplift.py --bq2`**: lifting Boutique DSP programs to C, used for the offline DCO comparison and to read the
  output stage.
- **The execution model**: each program runs once per sample and returns to a scheduler, `0001` is a one-word
  no-op (the basis of the budget probes), the `ff71` / `ff70` program markers, bank-0 / bank-1 ring memory.
- **The Boutique port** (`sdk/s1cc/examples/boutique_ported`): how the Boutique ARM code writes the DSP parameter
  windows and the indirect program port, and the approach of running Roland's own ARM code in unicorn
  (`tools/bq_fw.py`), which this project's emulator (`arm/emu.py`) follows.
- **The 2x-oscillator idea** from its JP-08 port, which made room for two more voices.
- **Measured DSP budgets** on the SYSTEM-8 / SYSTEM-1, which framed the JU-06A budget measurement.

Thank you to its author.

## License

MIT - see [LICENSE](LICENSE). It covers this repository's own code and notes only; Roland's firmware is not part
of it and is not distributed here.

JUNO-60, JUNO-106, JU-06A and Boutique are trademarks of Roland Corporation. This project is not affiliated with
Roland.
