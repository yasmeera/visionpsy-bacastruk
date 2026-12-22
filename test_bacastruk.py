"""Unit tests for parsing/verification (no model needed): python3 -m unittest -v"""
import unittest
from bacastruk import extract_json, to_number, verify_receipt

class TestParse(unittest.TestCase):
    def test_plain_json(self):
        self.assertEqual(extract_json('{"total": 155500}'), {"total": 155500})
    def test_fenced_with_prose(self):
        t = 'Here is the result:\n```json\n{"items": [{"name": "Beras", "price": 68000}]}\n```'
        self.assertEqual(extract_json(t)["items"][0]["price"], 68000)
    def test_missing_opening_brace_repaired(self):
        t = '"medicine": "PARACETAMOL", "expiry": "08-2027"}'
        self.assertEqual(extract_json(t)["medicine"], "PARACETAMOL")
    def test_no_json(self):
        self.assertIsNone(extract_json("I cannot read this"))
    def test_indonesian_numbers(self):
        self.assertEqual(to_number("155.500"), 155500)
        self.assertEqual(to_number("Rp 68.000"), 68000)
        self.assertIsNone(to_number(None))

class TestVerify(unittest.TestCase):
    GOOD = {"items": [{"name": "a", "price": 68000}, {"name": "b", "price": 42000}],
            "total": 110000, "cash": 200000, "change": 90000}
    def test_good_receipt_passes(self):
        self.assertTrue(all(ok for ok, _ in verify_receipt(self.GOOD)))
    def test_misread_digit_caught(self):
        bad = dict(self.GOOD, total=110500)
        self.assertFalse(all(ok for ok, _ in verify_receipt(bad)))
    def test_unreadable_price_flagged(self):
        d = {"items": [{"name": "a", "price": None}], "total": 68000}
        self.assertFalse(verify_receipt(d)[0][0])

if __name__ == "__main__":
    unittest.main()
