"""Artificial SVG checks for the presentation-only E4-A2 derivative."""
import importlib.util
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


SCRIPT = Path(__file__).resolve().parents[2] / "scripts/presentacion_e4a2_figura02_legible.py"
SPEC = importlib.util.spec_from_file_location("figure02_legible", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def fixture(value="158.7*"):
    return f'''<svg xmlns="http://www.w3.org/2000/svg"
        xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 300 80">
      <g id="PathCollection_1"><defs>
        <path id="square" d="M -9 -9 L 9 -9 L 9 9 L -9 9 z"/>
      </defs><use xlink:href="#square" x="100" y="30" style="fill: #004b76"/></g>
      <text x="100" y="32" style="font-size: 8.5px; fill: #ffffff">{value}</text>
      <text x="10" y="60" xml:space="preserve">  Sin salida · N / AFIB  </text>
      <path id="absent-state" d="M 200 20 L 210 30 M 210 20 L 200 30" style="stroke: red"/>
    </svg>'''.encode()


class Figure02PresentationTests(unittest.TestCase):
    def test_long_white_values_and_asterisks_have_room_without_changing_text(self):
        for label in ("158.7*", "157.9*", "152.7*", "149.7*"):
            with self.subTest(label=label):
                original = fixture(label)
                output, audit = MODULE.widen_numeric_markers(original)
                old, new = ET.fromstring(original), ET.fromstring(output)
                text_tag = f"{{{MODULE.SVG}}}text"
                self.assertEqual(
                    [(n.attrib, list(n.itertext())) for n in old.iter(text_tag)],
                    [(n.attrib, list(n.itertext())) for n in new.iter(text_tag)],
                )
                self.assertIn("  Sin salida · N / AFIB  ", MODULE.texts(new))
                self.assertEqual(audit["numeric_labels"], [label])
                self.assertGreater(audit["backgrounds"][0]["new_width"], 6 * 8.5)
                # All source elements remain identical except the background's
                # horizontal transform; the unrelated missing-state mark stays.
                for before, after in zip(old.iter(), new.iter()):
                    if before.tag == f"{{{MODULE.SVG}}}use":
                        self.assertIn("transform", after.attrib)
                        after.attrib.pop("transform")
                    self.assertEqual(before.attrib, after.attrib)
                    self.assertEqual(before.text, after.text)

    def test_reapplying_to_a_derivative_is_rejected(self):
        derived, _ = MODULE.widen_numeric_markers(fixture())
        with self.assertRaisesRegex(ValueError, "untransformed"):
            MODULE.widen_numeric_markers(derived)

    def test_ambiguous_background_is_rejected(self):
        source = fixture().replace(b'</defs><use', b'</defs><use xlink:href="#square" x="100" y="30"/><use')
        with self.assertRaisesRegex(ValueError, "unambiguous"):
            MODULE.widen_numeric_markers(source)

    def test_missing_numeric_labels_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "No numeric"):
            MODULE.widen_numeric_markers(fixture("PRE"))


if __name__ == "__main__":
    unittest.main()
