"""Who plays in which slot, and what each button becomes. Needs only a built gcfill.so in the folder above."""
import ctypes as C
import os
import unittest

LIB = C.CDLL(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gcfill.so"))
LIB.gcfill_bytes.restype = C.c_uint64
REAL = [0x14, 0x05, 0x02, 200, 31, 90, 77, 12, 250]
EMPTY = [0x04] + [0] * 8
REST = [0x14, 0, 0, 128, 128, 128, 128, 0, 0]


class Seat(C.Structure):
    _fields_ = [("pad", C.c_int), ("joined", C.c_int), ("wait", C.c_int)]


def state(keys=0, axis=(0, 0, 0, 0, -1, -1), hat=(0, 0)):
    return list(LIB.gcfill_bytes(keys, (C.c_double * 6)(*axis), *hat).to_bytes(8, "little"))


class Table:
    """four slots and up to eight pads"""
    def __init__(self): self.seats = (Seat * 4)(*(Seat(-1, 0, 0) for _ in range(4))); self.here = [0] * 8; self.count = 0
    def join(self, pad): self.count += 1; self.here[pad] = self.count
    def leave(self, pad): self.here[pad] = 0

    def play(self, *real, times=9):
        """the four slots after some reports; pad n presses nothing and pulls its left trigger by n + 1"""
        for _ in range(times):
            report = (C.c_ubyte * 37)(0x21, *sum((REAL if s in real else EMPTY for s in range(4)), []))
            now = (C.c_uint64 * 8)(*(int.from_bytes(bytes([0, 0, 128, 128, 128, 128, n + 1, 0]), "little") for n in range(8)))
            LIB.gcfill_merge(report, (C.c_int * 8)(*self.here), now, self.seats)
        slots = [list(report[1 + 9 * s:10 + 9 * s]) for s in range(4)]
        return ["gc" if s == REAL else None if s == EMPTY else s[7] - 1 for s in slots]


class Slots(unittest.TestCase):
    def setUp(self): self.t = Table()

    def test_nobody(self): self.assertEqual(self.t.play(), [None] * 4)
    def test_only_real_ones(self): self.assertEqual(self.t.play(0, 1, 2, 3), ["gc"] * 4)
    def test_pads_fill_the_gaps(self): self.t.join(0); self.t.join(1); self.assertEqual(self.t.play(0, 2), ["gc", 0, "gc", 1])
    def test_more_pads_than_slots(self): [self.t.join(n) for n in range(6)]; self.assertEqual(self.t.play(1), [0, "gc", 1, 2])

    def test_a_new_pad_rests_first(self):
        """the game takes the middle of the sticks from the first reports"""
        self.t.join(0); self.assertEqual(self.t.play(0, times=8)[1], -1); self.assertEqual(self.t.play(0, times=1)[1], 0)

    def test_leaving_frees_the_slot_and_moves_nobody(self):
        for n in range(3): self.t.join(n)
        self.t.play(0); self.t.leave(1); self.assertEqual(self.t.play(0), ["gc", 0, None, 2]); self.t.join(1); self.assertEqual(self.t.play(0), ["gc", 0, 1, 2])

    def test_a_real_controller_takes_its_slot(self):
        self.t.join(0); self.assertEqual(self.t.play(0), ["gc", 0, None, None]); self.assertEqual(self.t.play(0, 1), ["gc", "gc", 0, None]); self.assertEqual(self.t.play(0), ["gc", None, 0, None])

    def test_no_slot_left_and_then_one(self): self.t.join(0); self.assertEqual(self.t.play(0, 1, 2, 3), ["gc"] * 4); self.assertEqual(self.t.play(0, 1, 2), ["gc", "gc", "gc", 0])


class Buttons(unittest.TestCase):
    def test_rest(self): self.assertEqual(state(), REST[1:])

    def test_each(self):
        for bit, want in enumerate(((1, 0), (2, 0), (4, 0), (8, 0), (0, 0), (0, 2), (0, 1), (0, 0))): self.assertEqual(state(1 << bit)[:2], list(want))     # A B X Y, -, Z, Start, -
        for hat, want in (((-1, 0), 16), ((1, 0), 32), ((0, 1), 64), ((0, -1), 128)): self.assertEqual(state(hat=hat)[0], want)

    def test_triggers(self):
        self.assertEqual(state(axis=(0, 0, 0, 0, 1, -1))[1:], [8, 128, 128, 128, 128, 255, 0]); self.assertEqual(state(axis=(0, 0, 0, 0, 0, .7))[1:], [0, 128, 128, 128, 128, 128, 217])

    def test_sticks_are_round_and_rest_in_the_middle(self):
        for x, y, want in ((1, 0, (228, 128)), (-1, 0, (28, 128)), (0, -1, (128, 228)), (0, 1, (128, 28)), (1, 1, (199, 57)), (.04, -.03, (128, 128))):
            self.assertEqual(tuple(state(axis=(x, y, 0, 0, -1, -1))[2:4]), want); self.assertEqual(tuple(state(axis=(0, 0, x, y, -1, -1))[4:6]), want)


if __name__ == "__main__": unittest.main()
