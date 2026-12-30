#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Check that the particle script, its picture and the code that starts it agree.

The engine only warns about a bad effect, and then draws nothing.
"""
import re
import unittest
from pathlib import Path

import effects

HERE = Path(__file__).resolve().parent


class Effects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        script = re.sub(r"//.*", "", effects.SCRIPT.read_text())
        cls.layers = [(name, dict(line.split(None, 1) for line in body.strip().splitlines()))
                      for name, body in re.findall(r"r_part\s+(\S+)\s*\{(.*?)\}", script, re.S)]
        cls.picture = effects.picture()

    def test_code_starts_only_effects_in_the_script(self):
        started = re.findall(r'particleeffectnum\("bv\.(\w+)"\)', (HERE/"src/effects.qc").read_text())
        self.assertEqual(sorted(started), sorted(name for name, _ in self.layers if name[0] != "+"))
        self.assertTrue({name[1:] for name, _ in self.layers if name[0] == "+"} <= set(started))

    def test_layers_use_painted_cells(self):
        for name, layer in self.layers:
            with self.subTest(name):
                self.assertEqual(layer["texture"].strip('" '), f"particles/{effects.PICTURE}")
                across, first, last = map(int, layer["atlas"].split())
                self.assertEqual(across, effects.COLUMNS)
                for cell in range(first, last+1):
                    self.assertGreater(max(self.alpha(cell)), 100)

    def test_sprites_stay_inside_their_cells(self):
        for cell in range(effects.COLUMNS**2):
            alpha, side = self.alpha(cell), effects.CELL
            rim = alpha[:side]+alpha[-side:]+alpha[::side]+alpha[side-1::side]
            self.assertEqual(max(rim), 0)

    def test_sand_falls_and_does_not_hang(self):
        for name, layer in self.layers:
            with self.subTest(name):
                self.assertEqual(float(layer["gravity"]), 314)
                self.assertLessEqual(float(layer["die"].split()[1]), .4)

    def alpha(self, cell):
        left, top, size = cell % effects.COLUMNS*effects.CELL, cell//effects.COLUMNS*effects.CELL, effects.CELL
        return [self.picture[4*((top+j)*effects.SIZE+left+i)+3] for j in range(size) for i in range(size)]


if __name__ == "__main__":
    unittest.main()
