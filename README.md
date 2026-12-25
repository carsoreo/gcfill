# gcfill

[![tests](https://github.com/carsoreo/gcfill/actions/workflows/tests.yml/badge.svg)](https://github.com/carsoreo/gcfill/actions/workflows/tests.yml)

**Two GameCube controllers, four friends? Fill the empty slots of your GameCube adapter with any controller.**

![A GameCube adapter with GameCube controllers in slots 1 and 3. gcfill puts gamepads into slots 2 and 4, and Dolphin sees four GameCube controllers.](docs/how-it-works.svg)

Dolphin can use a GameCube controller adapter or ordinary gamepads, but which one is set per port, before the game starts. gcfill does it while you play:

- **Your GameCube controllers keep their slots.** What they send reaches Dolphin byte for byte.
- **A gamepad gets the next empty slot,** as soon as it is switched on.
- **Join and leave in the middle of a game.** A pad that falls asleep frees its slot. Plug a GameCube controller into a slot a pad is using, and the pad moves on to the next one.
- **Nothing to map.** To the game, everyone holds a GameCube controller.

It is for [Dolphin](https://dolphin-emu.org) and the programs built from it: [Slippi](https://slippi.gg) for Melee, and the Dolphin that comes with mods such as Project+.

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

### If nothing happens

- The path to `gcfill.so` must not contain a space: `LD_PRELOAD` splits its list there.
- Dolphin has to use your system's libusb. `ldd "$(command -v dolphin-emu)" | grep libusb` prints a line if it does. A build with its own copy inside can't be reached.
- One pad takes two slots? That is Steam Input, which adds a copy of every pad. Close Steam, or turn Steam Input off for it.
- You may need permission to read `/dev/input/event*`. On most desktops you have it for gamepads.

## Buttons

By position, not by label:

| GameCube | Gamepad |
| --- | --- |
| A, B | right, bottom |
| X, Y | top, left |
| Z | right shoulder button |
| L, R | triggers, analog and with the click at the end |
| Start | Start |
| Control stick, C-stick, D-pad | left stick, right stick, D-pad |

Start with `GCFILL_SWAP_AB=1` to have A at the bottom and B at the right.

Start with `GCFILL_QUIT=1` to close the game by holding Z and Start for two seconds, on any of the controllers. A script that wants to know can watch a file: `GCFILL_QUIT_FILE=/path/to/file` writes it 0.2 seconds before.

## Does it add delay?

Not to a GameCube controller: its bytes are passed on in the same call that read them. For a gamepad, the newest state is already waiting when the adapter's report arrives. In the tests, a press shows up in the next report or the one after, also while another controller is being connected.

## Good to know

- Any gamepad with two sticks that Linux knows as one: Xbox, PlayStation, Switch Pro, 8BitDo and so on. Triggers that are only buttons are pulled all the way. Played so far with a GameCube controller and 8BitDo pads together, in Project+; the other pads are tested with virtual ones that have their layout.
- Rumble goes to GameCube controllers only, not to gamepads.
- Which pad gets which slot follows the order in which they connect.
- Online play sees what it always sees: the inputs of a GameCube controller. Tournaments may have their own rules about controllers.
- The Flatpak version of Dolphin needs the file inside its sandbox. I have not tried that yet. If you do, please tell me how it went.

### Windows and macOS

gcfill is for Linux only. On Windows and macOS, Dolphin has libusb built in, so there is no library call to step into. What Dolphin can do there by itself: under **Controllers**, set each port on its own, for example port 1 to **GameCube Adapter for Wii U** and port 2 to **Standard Controller** with a gamepad mapped to it. The ports are then fixed for the game.

## How it works

Dolphin reads the adapter through a system library, libusb, one report of 37 bytes for all four slots at a time. `LD_PRELOAD` puts gcfill between the two. It lets the real call run, looks at which slots are empty, and writes the state of a waiting gamepad there in the adapter's own format. Nothing in Dolphin is changed, and nothing is installed. It is [one C file](gcfill.c).

## Build and test

Any C compiler on Linux will do:

```sh
cc -shared -fPIC -O2 -o gcfill.so gcfill.c -ldl -lpthread -lm
```

```sh
cc -shared -fPIC -O2 -o tests/fakeusb.so tests/fakeusb.c
python3 tests/test_merge.py          # who gets which slot, and every button; needs nothing else
sudo python3 tests/test_devices.py   # with virtual gamepads and a stand-in adapter; needs python-evdev and /dev/uinput
```

## Support

If this saved you some time, you can buy me a coffee. It stays free either way.

[![Buy me a coffee](https://img.shields.io/badge/Buy_me_a_coffee-187542?style=for-the-badge&logo=buymeacoffee&logoColor=white)](https://buymeacoffee.com/carsore)

## License

[MIT](LICENSE). Not connected with Nintendo, the Dolphin project or Slippi.
