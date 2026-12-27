"""Virtual gamepads and a stand-in adapter. Run as root, with python-evdev and /dev/uinput, after building ../gcfill.so and
fakeusb.so here. It starts itself again with both libraries loaded. What the pads press also reaches the desktop."""
import ctypes as C, os, sys, time, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
if "gcfill.so" not in os.environ.get("LD_PRELOAD", ""):
    os.execvpe(sys.executable, [sys.executable, *sys.argv], {**os.environ, "LD_PRELOAD": os.path.dirname(HERE) + "/gcfill.so " + HERE + "/fakeusb.so"})
from evdev import AbsInfo, UInput, ecodes as e

LIB = C.CDLL(None); REPORT = (C.c_ubyte * 37).in_dll(LIB, "fake_report"); CODE = C.c_int.in_dll(LIB, "fake_code")
REST = [0, 0, 128, 128, 128, 128, 0, 0]; REAL = [0x14, 0x05, 0x02, 200, 31, 90, 77, 12, 250]


def adapter(*slots):
    """slots with a real controller"""
    REPORT[0] = 0x21
    for s in range(4): REPORT[1 + 9 * s:10 + 9 * s] = REAL if s in slots else [0x04] + [0] * 8


def read(times=1):
    """one comes every ms; a pad that joins rests for 100"""
    data, done = (C.c_ubyte * 37)(), C.c_int()
    for _ in range(times): code = LIB.libusb_interrupt_transfer(None, 0x81, data, 37, C.byref(done), 16)
    return code, [list(data[1 + 9 * s:10 + 9 * s]) for s in range(4)]


def pad(name="A gamepad", sticks=True, axes=None, keys=(), vendor=0x2dc8):
    s, t, h = AbsInfo(0, -32768, 32767, 16, 128, 0), AbsInfo(0, 0, 255, 0, 0, 0), AbsInfo(0, -1, 1, 0, 0, 0)
    axes = axes or [(e.ABS_X, s), (e.ABS_Y, s), (e.ABS_Z, t), (e.ABS_RZ, t), (e.ABS_HAT0X, h), (e.ABS_HAT0Y, h)] + ([(e.ABS_RX, s), (e.ABS_RY, s)] if sticks else [])
    ui = UInput({e.EV_KEY: [e.BTN_SOUTH, e.BTN_EAST, e.BTN_NORTH, e.BTN_WEST, e.BTN_TL, e.BTN_TR, e.BTN_START, e.BTN_SELECT, e.BTN_MODE, *keys], e.EV_ABS: axes}, name=name, vendor=vendor); time.sleep(1.2); return ui


def press(ui, *events):
    for kind, code, value in events: ui.write(kind, code, value)
    ui.syn(); time.sleep(.03)


class Tests(unittest.TestCase):
    def setUp(self): adapter(); CODE.value = 0; self.pads = []; read(3); time.sleep(.3)
    def tearDown(self):
        for ui in self.pads: ui.close()
        time.sleep(.3); read(3)
    def pad(self, *a, **k): self.pads.append(pad(*a, **k)); return self.pads[-1]
    def gone(self, ui): self.pads.remove(ui); ui.close(); time.sleep(.3)

    def test_a_real_controller_goes_through_untouched(self):
        adapter(0, 2); self.pad(); _, s = read(130); self.assertEqual((s[0], s[2]), (REAL, REAL)); self.assertEqual(s[1], [0x14] + REST); self.assertEqual(s[3][0], 0x04)

    def test_player_1_and_3_real_2_and_4_pads(self):
        adapter(0, 2); a, b = self.pad(), self.pad(); read(130); press(a, (e.EV_KEY, e.BTN_EAST, 1)); press(b, (e.EV_KEY, e.BTN_SOUTH, 1)); _, s = read(2)
        self.assertEqual((s[1][1], s[3][1]), (1, 2)); self.assertEqual((s[0], s[2]), (REAL, REAL))

    def test_join_and_leave_in_the_middle(self):
        adapter(0); _, s = read(5); self.assertEqual([x[0] for x in s], [0x14, 4, 4, 4]); a = self.pad(); press(a, (e.EV_ABS, e.ABS_X, 32767))
        _, s = read(); self.assertEqual(s[1], [0x14] + REST, "at rest first"); _, s = read(130); self.assertEqual(s[1][3], 228); b = self.pad(); _, s = read(130); self.assertEqual([x[0] for x in s], [0x14, 0x14, 0x14, 4])
        self.gone(a); _, s = read(2); self.assertEqual([x[0] for x in s], [0x14, 4, 0x14, 4]); self.pad(); _, s = read(2); self.assertEqual([x[0] for x in s], [0x14, 0x14, 0x14, 4])

    def test_a_controller_takes_its_slot_from_a_pad(self):
        adapter(0); a = self.pad(); read(130); press(a, (e.EV_KEY, e.BTN_EAST, 1)); self.assertEqual(read(2)[1][1][1], 1)
        adapter(0, 1); _, s = read(130); self.assertEqual(s[1], REAL); self.assertEqual(s[2][:2], [0x14, 1]); adapter(0); _, s = read(2); self.assertEqual((s[1][0], s[2][0]), (4, 0x14), "the pad stays where it is")

    def test_all_buttons(self):
        a = self.pad(); read(130)
        for code, at, bit in ((e.BTN_EAST, 1, 1), (e.BTN_SOUTH, 1, 2), (e.BTN_WEST, 1, 4), (e.BTN_NORTH, 1, 8), (e.BTN_START, 2, 1), (e.BTN_TR, 2, 2), (e.BTN_TL, 2, 0), (e.BTN_SELECT, 2, 0)):
            press(a, (e.EV_KEY, code, 1)); s = read(2)[1][0]; self.assertEqual((s[at], s[3 - at]), (bit, 0), code); press(a, (e.EV_KEY, code, 0))
        for code, value, bit in ((e.ABS_HAT0X, -1, 16), (e.ABS_HAT0X, 1, 32), (e.ABS_HAT0Y, 1, 64), (e.ABS_HAT0Y, -1, 128)): press(a, (e.EV_ABS, code, value)); self.assertEqual(read(2)[1][0][1], bit); press(a, (e.EV_ABS, code, 0))
        press(a, (e.EV_ABS, e.ABS_Z, 255)); s = read(2)[1][0]; self.assertEqual((s[2], s[7], s[8]), (8, 255, 0)); press(a, (e.EV_ABS, e.ABS_Z, 100), (e.EV_ABS, e.ABS_RZ, 255)); s = read(2)[1][0]; self.assertEqual((s[2], s[7], s[8]), (4, 100, 255))

    def test_sticks(self):
        a = self.pad(); read(130)
        for x, y, want in ((32767, 0, (228, 128)), (-32768, 0, (28, 128)), (0, -32768, (128, 228)), (0, 32767, (128, 28)), (1200, -900, (128, 128)), (23170, -23170, (199, 199)), (32767, 32767, (199, 57))):
            press(a, (e.EV_ABS, e.ABS_X, x), (e.EV_ABS, e.ABS_Y, y), (e.EV_ABS, e.ABS_RX, y), (e.EV_ABS, e.ABS_RY, x)); s = read(2)[1][0]
            for got, w in zip(s[3:5], want): self.assertLessEqual(abs(got - w), 1, (x, y, s))

    def test_a_pad_whose_triggers_are_buttons(self):
        """as a Switch Pro controller has them; Nintendo and Sony also name the top button as it lies"""
        s, h = AbsInfo(0, -32767, 32767, 250, 500, 0), AbsInfo(0, -1, 1, 0, 0, 0)
        a = self.pad(axes=[(e.ABS_X, s), (e.ABS_Y, s), (e.ABS_RX, s), (e.ABS_RY, s), (e.ABS_HAT0X, h), (e.ABS_HAT0Y, h)], keys=(e.BTN_TL2, e.BTN_TR2), vendor=0x057e); self.assertEqual(read(130)[1][0], [0x14] + REST)
        press(a, (e.EV_KEY, e.BTN_TL2, 1), (e.EV_KEY, e.BTN_NORTH, 1)); self.assertEqual(read(2)[1][0], [0x14, 4, 8, 128, 128, 128, 128, 255, 0])

    def test_a_pad_with_its_right_stick_elsewhere(self):
        """as some drivers have it over Bluetooth: the stick on Z and RZ, the triggers on BRAKE and GAS"""
        s, t = AbsInfo(32768, 0, 65535, 0, 0, 0), AbsInfo(0, 0, 1023, 0, 0, 0)
        a = self.pad(axes=[(e.ABS_X, s), (e.ABS_Y, s), (e.ABS_Z, s), (e.ABS_RZ, s), (e.ABS_BRAKE, t), (e.ABS_GAS, t)], vendor=0x045e); self.assertEqual(read(130)[1][0], [0x14] + REST)
        press(a, (e.EV_ABS, e.ABS_Z, 65535), (e.EV_ABS, e.ABS_GAS, 1023)); self.assertEqual(read(2)[1][0], [0x14, 0, 4, 128, 128, 228, 128, 0, 255])

    def test_a_d_pad_of_buttons(self):
        a = self.pad(keys=(e.BTN_DPAD_UP, e.BTN_DPAD_DOWN, e.BTN_DPAD_LEFT, e.BTN_DPAD_RIGHT)); read(130); press(a, (e.EV_KEY, e.BTN_DPAD_UP, 1), (e.EV_KEY, e.BTN_DPAD_LEFT, 1)); self.assertEqual(read(2)[1][0][1], 128 + 16)

    def test_not_a_guitar_nor_the_adapter_itself(self):
        self.pad("RedOctane Guitar Hero X-plorer"); self.pad("Wii U GameCube Adapter Port 1"); s = AbsInfo(0, -32768, 32767, 16, 128, 0); self.pad("one stick", axes=[(e.ABS_X, s), (e.ABS_Y, s)]); self.assertEqual([x[0] for x in read(130)[1]], [4] * 4)

    def test_more_pads_than_slots(self):
        adapter(0); [self.pad() for _ in range(5)]; _, s = read(130); self.assertEqual([x[0] for x in s], [0x14] * 4); self.assertEqual(s[0], REAL)

    def test_errors_and_other_transfers_are_left_alone(self):
        self.pad(); read(130); CODE.value = -7; code, s = read(); self.assertEqual((code, s), (-7, [[4] + [0] * 8] * 4)); CODE.value = 0
        out, done = (C.c_ubyte * 5)(0x11, 1, 0, 0, 0), C.c_int(); self.assertEqual((LIB.libusb_interrupt_transfer(None, 2, out, 5, C.byref(done), 16), done.value, list(out)), (0, 5, [0x11, 1, 0, 0, 0]))

    def test_the_others_play_on_while_one_joins(self):
        """finding a new device takes long; a pad that is there must not stand still meanwhile"""
        a = self.pad(); read(130); worst = 0; s, t, h = AbsInfo(0, -32768, 32767, 16, 128, 0), AbsInfo(0, 0, 255, 0, 0, 0), AbsInfo(0, -1, 1, 0, 0, 0)
        new = [UInput({e.EV_KEY: [e.KEY_A]}, name="a keyboard %d" % i) for i in range(4)]; self.pads += new; until = time.monotonic() + 1.5; down = 0
        while time.monotonic() < until:
            down ^= 1; a.write(e.EV_KEY, e.BTN_EAST, down); a.syn(); t0 = time.monotonic()
            while read()[1][0][1] != down and time.monotonic() - t0 < 1: pass
            worst = max(worst, time.monotonic() - t0)
        print("  longest wait for a press while others connect: %.1f ms" % (worst * 1000)); self.assertLess(worst, .03)

    def test_it_costs_no_time(self):
        [self.pad() for _ in range(3)]; read(130); t = time.perf_counter(); read(400); with_it = time.perf_counter() - t; fake = C.CDLL(HERE + "/fakeusb.so"); data, done = (C.c_ubyte * 37)(), C.c_int()
        t = time.perf_counter(); [fake.libusb_interrupt_transfer(None, 0x81, data, 37, C.byref(done), 16) for _ in range(400)]; plain = time.perf_counter() - t
        print("  %.1f us more for a report" % ((with_it - plain) / 400 * 1e6)); self.assertLess((with_it - plain) / 400, 50e-6)


if __name__ == "__main__": unittest.main(verbosity=1)
