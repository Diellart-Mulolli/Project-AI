"""Checks for the guest seating SAT model.  Run: python3 -m unittest discover tests -v"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from problems.guest_seating import guest_seating as gs     # noqa: E402


class GuestSeatingTest(unittest.TestCase):
    def test_hundred_guests_are_seated_correctly(self):
        inst = gs.Instance.generate(seed=1)
        cnf, res, seating = gs.solve(inst)
        self.assertTrue(res.sat)
        self.assertTrue(cnf.satisfied_by(res.model))
        self.assertEqual(gs.violations(inst, seating), [])
        self.assertEqual(inst.men_range, (4, 6))

    def test_chain_of_eleven_together_is_unsat(self):
        inst = gs.Instance.generate(seed=1).make_unsatisfiable()
        _, res, seating = gs.solve(inst)
        self.assertFalse(res.sat)
        self.assertIsNone(seating)

    def test_gender_limit_is_enforced(self):
        # 2 tables of 4, difference 0: exactly 2 men per table
        inst = gs.Instance(8, 2, 4, men={0, 1, 2, 3}, difference=0, together=[(0, 1)])
        _, res, seating = gs.solve(inst)
        self.assertTrue(res.sat)
        self.assertEqual(gs.violations(inst, seating), [])
        self.assertEqual(inst.men_range, (2, 2))
        three_men_together = gs.Instance(8, 2, 4, men={0, 1, 2, 3}, difference=0,
                                         together=[(0, 1), (1, 2)])
        self.assertFalse(gs.solve(three_men_together)[1].sat)

    def test_violations_finds_broken_seatings(self):
        inst = gs.Instance(4, 2, 2, men={0, 1}, apart=[(0, 2)], together=[(1, 3)], difference=2)
        self.assertEqual(gs.violations(inst, [0, 0, 1, 1]), ["M2 and M4 are apart"])
        self.assertIn("M1 and M3 sit together", gs.violations(inst, [0, 1, 0, 1]))

    def test_text_format_round_trip(self):
        inst = gs.Instance.generate(guests=20, tables=4, seats=5, apart=10, together=4, seed=5)
        again = gs.Instance.from_text(inst.to_text())
        self.assertEqual((again.men, again.apart, again.together), (inst.men, inst.apart, inst.together))
        self.assertEqual(gs.violations(again, gs.solve(again)[2]), [])

    def test_local_search_models_are_valid(self):
        inst = gs.Instance.generate(guests=20, tables=4, seats=5, apart=20, together=4, seed=1)
        out = gs.local_search(inst, flips=8000)
        self.assertEqual(set(out), {"GSAT", "WalkSAT"})
        for name, (res, seating) in out.items():
            if res.sat:
                self.assertEqual(gs.violations(inst, seating), [], name)
        self.assertTrue(out["WalkSAT"][0].sat)

    def test_why_unsat_and_the_recorded_search(self):
        inst = gs.Instance.generate(seed=1).make_unsatisfiable()
        frames = []
        _, res, _ = gs.solve(inst, frames=frames)
        self.assertFalse(res.sat)
        kinds = [r["kind"] for r in gs.why_unsat(inst)]
        self.assertIn("group", kinds)                          # the chain cannot fit one table
        conflicts = [f for f in frames if f["kind"] == "conflict"]
        self.assertEqual(len({f["seats"][0] for f in conflicts}), inst.tables)   # M1 tried at every table
        self.assertTrue(all(f["clause"]["family"].startswith("(") for f in conflicts))
        self.assertTrue(conflicts[0]["why"]["guest"] == 0)    # the heuristic chose M1 first
        self.assertEqual(gs.why_unsat(gs.Instance.generate(seed=1)), [])          # a satisfiable party has no reason


if __name__ == "__main__":
    unittest.main()
