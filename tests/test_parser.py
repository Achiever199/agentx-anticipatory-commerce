"""Run:  python -m unittest discover -s tests -v   (from the repo root)

Parser regression tests: hand-written phrasings that are NOT in dev.jsonl, plus the stability flags
the commit policy relies on.
"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from incparse import parse

CASES = [
    ("black Pacevo running shoes size 9 under 4000", dict(category="running shoes", colour="black", brand="Pacevo", size="9", max_price=4000)),
    ("get me white shirt, no no, blue shirt Loomsy medium under 900", dict(category="shirts", colour="blue", brand="Loomsy", size="M", max_price=900)),
    ("Urbanyx jeans waist 32 navy under 2500", dict(category="jeans", colour="navy", brand="Urbanyx", size="32", max_price=2500)),
    ("Tanaro kurta XXL maroon upto 1800", dict(category="kurtas", colour="maroon", brand="Tanaro", size="XXL", max_price=1800)),
    ("sandals size 7 beige Kudova under 1k sorry size 8", dict(category="sandals", colour="beige", brand="Kudova", size="8", max_price=1000)),
    ("mujhe Strydo ka blue hoodie chahiye size L, 2 hazaar tak", dict(category="hoodies", colour="blue", brand="Strydo", size="L", max_price=2000)),
    ("mujhe Tanaro ka laal kurta chahiye size XL, 1500 tak", dict(category="kurtas", colour="red", brand="Tanaro", size="XL", max_price=1500)),
    ("Pacevo joggers medium in navy under one thousand five hundred", dict(category="track pants", colour="navy", brand="Pacevo", size="M", max_price=1500)),
    ("Mehrin dress XL red upto Rs.2,000", dict(category="dresses", colour="red", brand="Mehrin", size="XL", max_price=2000)),
    ("I want an extra small dress by Mehrin in pink, max seven hundred", dict(category="dresses", colour="pink", brand="Mehrin", size="XS", max_price=700)),
    ("show me Kesar Loom kurta in maroon size S under 2k", dict(category="kurtas", colour="maroon", brand="Kesar Loom", size="S", max_price=2000)),
    ("blue jeans Northweft waist thirty two up to 3k", dict(category="jeans", colour="blue", brand="Northweft", size="32", max_price=3000)),
    ("looking for Tanaro kurta in maroon, size L, budget around 1800 max", dict(category="kurtas", colour="maroon", brand="Tanaro", size="L", max_price=1800)),
    ("Strydo ki black sandals dikhao, 9 number, ek hazaar ke andar", dict(category="sandals", colour="black", brand="Strydo", size="9", max_price=1000)),
    ("get me upto eight-hundred large kurta Horavo no wait, by Kesar Loom white", dict(category="kurtas", colour="white", brand="Kesar Loom", size="L", max_price=800)),
    ("Northweft's twenty-five-hundred max extra-large navy-blue tee", dict(category="t-shirts", colour="navy", brand="Northweft", size="XL", max_price=2500)),
    ("do you have Kudova's black slides hmm, size-10 under 1800/-", dict(category="sandals", colour="black", brand="Kudova", size="10", max_price=1800)),
    ("not black, white Pacevo hoodie M under 2000", dict(category="hoodies", colour="white", brand="Pacevo", size="M", max_price=2000)),
]


class ParserTests(unittest.TestCase):
    def test_final_readings(self):
        for text, want in CASES:
            got = parse(text.split())["slots"]
            for k, v in want.items():
                self.assertEqual(str(got[k]).lower(), str(v).lower(), f"{text!r}: {k}")

    def test_correction_cue_blocks_until_value_arrives(self):
        self.assertTrue(parse("black Pacevo hoodie oops".split())["cue_open"])
        self.assertFalse(parse("black Pacevo hoodie oops grey".split())["cue_open"])

    def test_unfinished_phrases_are_pending(self):
        self.assertTrue(parse("Pacevo hoodie extra".split())["pending"])
        self.assertTrue(parse("Pacevo hoodie under two".split())["pending"])
        self.assertFalse(parse("Pacevo hoodie under two thousand please".split())["pending"])

    def test_negation_is_not_a_value(self):
        st = parse("blue hoodie not black".split())
        self.assertEqual(st["slots"]["colour"], "blue")
        self.assertEqual(st["excluded"]["colour"], {"black"})
        self.assertTrue(parse("hoodie not black".split())["neg_open"])

    def test_filler_does_not_split_a_number(self):
        self.assertEqual(parse("under eighteen hmm hundred".split())["slots"]["max_price"], 1800)

    def test_trailing_cue_takes_back_the_last_value(self):
        text = "Actually, red is the colour I want for the Strydo running shoes, size 11, max spend under 8000. beige, sorry"
        self.assertEqual(parse(text.split())["slots"]["colour"], "red")

    def test_cue_before_a_new_value_is_an_ordinary_correction(self):
        self.assertEqual(parse("red hoodie, black, no wait, white".split())["slots"]["colour"], "white")

    def test_negated_colour_then_real_colour(self):
        st = parse("shirt not navy, blue size medium".split())
        self.assertEqual(st["slots"]["colour"], "blue")

    def test_if_possible_does_not_split_a_phrase(self):
        self.assertEqual(parse("size extra if possible, large kurta".split())["slots"]["size"], "XL")

    def test_last_mention_wins(self):
        self.assertEqual(parse("black hoodie, no wait, white".split())["slots"]["colour"], "white")


if __name__ == "__main__":
    unittest.main()
