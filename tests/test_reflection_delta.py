import tempfile
import unittest
from pathlib import Path

from PIL import Image

from storage_core.experimental import (
    apply_reflection_delta,
    detect_reflection_delta,
)


class ReflectionDeltaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = self.root / "base.png"
        self.target = self.root / "target.png"
        self.out = self.root / "out.png"
        self.pixels = [(i, i * 2, i * 3, 255 - i) for i in range(6)]
        self.write(self.base, self.pixels)

    def write(self, path, pixels, size=(3, 2)):
        image = Image.new("RGBA", size)
        image.putdata(pixels)
        image.save(path)

    def test_exact_reflections(self):
        for name, order in (
            ("horizontal", [2, 1, 0, 5, 4, 3]),
            ("vertical", [3, 4, 5, 0, 1, 2]),
            ("both", [5, 4, 3, 2, 1, 0]),
        ):
            with self.subTest(name=name):
                self.write(self.target, [self.pixels[i] for i in order])
                result = detect_reflection_delta(self.base, self.target)
                self.assertTrue(result.ok)
                self.assertEqual(result.reflection, name)
                self.assertEqual(result.matches, (name,))
                self.assertFalse(result.ambiguous)
                apply_reflection_delta(self.base, self.out, name)
                with Image.open(self.target) as expected, Image.open(self.out) as actual:
                    self.assertEqual(actual.tobytes(), expected.tobytes())

    def test_reject_changed_alpha(self):
        pixels = [self.pixels[i] for i in [2, 1, 0, 5, 4, 3]]
        pixels[0] = (*pixels[0][:3], 0)
        self.write(self.target, pixels)
        self.assertFalse(detect_reflection_delta(self.base, self.target).ok)

    def test_reject_size_mismatch(self):
        self.write(self.target, self.pixels, size=(2, 3))
        self.assertFalse(detect_reflection_delta(self.base, self.target).ok)

    def test_ambiguous_symmetric_image(self):
        self.write(self.base, [self.pixels[0]] * 6)
        self.write(self.target, [self.pixels[0]] * 6)
        result = detect_reflection_delta(self.base, self.target)
        self.assertTrue(result.ok)
        self.assertTrue(result.ambiguous)
        self.assertEqual(set(result.matches), {"horizontal", "vertical", "both"})

    def test_invalid_operation(self):
        with self.assertRaises(ValueError):
            apply_reflection_delta(self.base, self.out, "invalid")
        self.assertFalse(self.out.exists())

    def test_reject_lossy_output(self):
        with self.assertRaises(ValueError):
            apply_reflection_delta(self.base, self.root / "out.jpg", "horizontal")


if __name__ == "__main__":
    unittest.main()
