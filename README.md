# gcfill

[![tests](https://github.com/carsoreo/gcfill/actions/workflows/tests.yml/badge.svg)](https://github.com/carsoreo/gcfill/actions/workflows/tests.yml)

**Two GameCube controllers, four friends? Fill the empty slots of your GameCube adapter with any controller.**

![A GameCube adapter with GameCube controllers in slots 1 and 3. gcfill puts gamepads into slots 2 and 4, and Dolphin sees four GameCube controllers.](docs/how-it-works.svg)

[Dolphin](https://dolphin-emu.org) can use a GameCube controller adapter or ordinary gamepads, but which one is set per port, before the game starts. gcfill does it while you play:

- **Your GameCube controllers keep their slots.** What they send reaches Dolphin byte for byte.
- **Any other gamepad gets the next empty slot,** as soon as it is switched on.
- **Join and leave in the middle of a game.** A pad that falls asleep frees its slot. Plug a GameCube controller into a slot a pad is using, and the pad moves on to the next one.
- **Nothing to map.** To the game, everyone holds a GameCube controller.

It works with everything that reads the adapter the way Dolphin does: Dolphin itself, [Slippi](https://slippi.gg) for Melee, and Dolphin builds for mods such as Project+.

## Quick start

You need Linux on a 64-bit PC, a GameCube adapter that already works in Dolphin (the switch on third-party adapters set to **Wii U**), and permission to read gamepads, which desktop systems give you.

1. Download `gcfill.so` from the [latest release](https://github.com/carsoreo/gcfill/releases/latest).
2. In Dolphin, open **Controllers** and set all four ports to **GameCube Adapter for Wii U**.
3. Start Dolphin with it:

```sh
LD_PRELOAD="$PWD/gcfill.so" dolphin-emu
```

For Slippi or another AppImage, put its file name in the place of `dolphin-emu`:

```sh
LD_PRELOAD="$PWD/gcfill.so" ./Slippi_Online-x86_64.AppImage
```

The adapter has to be plugged in, even when only gamepads play. Without it Dolphin has nothing to read.

## Buttons

By position, not by label, so your thumbs find what a GameCube controller has there:

| GameCube | Gamepad |
| --- | --- |
| A, B | right, bottom |
| X, Y | top, left |
| Z | right shoulder button |
| L, R | triggers, analog and with the click at the end |
| Start | Start |
| Control stick, C-stick, D-pad | left stick, right stick, D-pad |

Start with `GCFILL_SWAP_AB=1` to have A at the bottom and B at the right.

## Does it add delay?

Not to a GameCube controller: its bytes are passed on in the same call that read them. For a gamepad, the newest state is already waiting when the adapter's report arrives. In the tests, a press shows up in the next report or the one after, also while another controller is being connected.

## Good to know

- Gamepads with two sticks count. Keyboards, mice and guitars do not.
- Rumble goes to GameCube controllers only, not to gamepads.
- Which pad gets which slot follows the order in which they connect.
- Online play sees what it always sees: the inputs of a GameCube controller. Tournaments may have their own rules about controllers.
- The Flatpak version of Dolphin needs the file inside its sandbox. I have not tried that yet. If you do, please tell me how it went.

## How it works

Dolphin reads the adapter through a system library, libusb, one report of 37 bytes for all four slots at a time. `LD_PRELOAD` puts gcfill between the two. It lets the real call run, looks at which slots are empty, and writes the state of a waiting gamepad there in the adapter's own format. Nothing in Dolphin is changed, and nothing is installed. It is [one C file](gcfill.c).

## Build and test

Any C compiler on Linux will do:

```sh
cc -shared -fPIC -O2 -o gcfill.so gcfill.c -ldl -lpthread -lm
```

```sh
python3 tests/test_merge.py          # who gets which slot, and every button; needs nothing else
sudo python3 tests/test_devices.py   # with virtual gamepads and a stand-in adapter; needs python-evdev and /dev/uinput
```

## License

[MIT](LICENSE). Not connected with Nintendo, the Dolphin project or Slippi.
