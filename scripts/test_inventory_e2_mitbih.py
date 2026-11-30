"""Synthetic annotation-only regressions; no real dataset/model access."""
import unittest

from inventory_e2_mitbih import case, clip_reference, pure_starts, select, validate_coverage


def episode(start, end, label):
    return {"start_sample": start, "end_sample": end, "label": label}


def record(rid, episodes, group=None):
    return {"record_id": rid, "group_id": group or f"subject_{rid}", "split": "train",
            "episodes": episodes, "samples_per_channel": episodes[-1]["end_sample"],
            "channel": {"index": 0, "name": "MLII", "units": "mV"}, "source_sha256": {}}


class AnnotationInventoryTests(unittest.TestCase):
    def test_crop_recovers_prior_rhythm_and_keeps_initial_unknown(self):
        episodes = [episode(0, 18, None), episode(18, 650000, "(N")]
        self.assertEqual(clip_reference(episodes, 0, 30), [
            {"start_tick": 0, "end_tick": 18, "label": None},
            {"start_tick": 18, "end_tick": 30, "label": "(N"}])
        self.assertEqual(clip_reference(episodes, 3600, 7200), [
            {"start_tick": 3600, "end_tick": 7200, "label": "(N"}])

    def test_origin_zero_cannot_create_pure_window_in_short_202_episode(self):
        self.assertEqual(pure_starts(episode(411338, 416822, "(AFIB")), [])
        self.assertEqual(pure_starts(episode(416822, 423479, "(N")), [417600])
        self.assertEqual(pure_starts(episode(464994, 468678, "(N")), [])

    def test_gap_overlap_and_incomplete_coverage_are_rejected(self):
        for episodes in ([episode(0, 10, "(N"), episode(11, 20, "(AFIB")],
                         [episode(0, 11, "(N"), episode(10, 20, "(AFIB")],
                         [episode(0, 19, "(N")]):
            with self.subTest(episodes=episodes), self.assertRaises(ValueError):
                validate_coverage(episodes, 20)

    def test_mixed_window_retains_nod_and_is_not_binary_evaluable(self):
        r = record("201", [episode(0, 171815, "(N"), episode(171815, 185068, "(AFIB"),
                           episode(185068, 188387, "(NOD"), episode(188387, 650000, "(N")])
        selected = case(r, "C", 450 * 360, 550 * 360)
        self.assertEqual([w["reference"] for w in selected["windows"]],
                         ["(N", "(N", "MIXED", "(AFIB", "(AFIB", "(AFIB", "MIXED", "MIXED", "(N", "(N"])
        mixed = selected["windows"][6]
        self.assertFalse(mixed["binary_evaluable"])
        self.assertEqual([x["label"] for x in mixed["reference_intervals"]], ["(AFIB", "(NOD"])

    def test_partial_tail_is_not_padded_or_sent(self):
        r = record("100", [episode(0, 650000, "(N")])
        selected = case(r, "A", 1130 * 360, 1175 * 360)
        self.assertEqual(selected["complete_windows"], 4)
        self.assertEqual(selected["incomplete_tail_ticks"], 1800)
        self.assertEqual(selected["windows"][-1]["end_tick"], 1170 * 360)

    def test_selection_is_independent_of_input_order_and_uses_distinct_groups(self):
        records = [record("100", [episode(0, 18, None), episode(18, 650000, "(N")]),
                   record("115", [episode(0, 10, None), episode(10, 650000, "(N")]),
                   record("201", [episode(0, 171815, "(N"), episode(171815, 185068, "(AFIB"),
                                  episode(185068, 188387, "(NOD"), episode(188387, 650000, "(N")], "shared_201_202"),
                   record("202", [episode(0, 411338, "(N"), episode(411338, 416822, "(AFIB"),
                                  episode(416822, 650000, "(N")], "shared_201_202"),
                   record("210", [episode(0, 400544, None), episode(400544, 596913, "(AFIB"),
                                  episode(596913, 650000, "(T")])]
        selected = select(records)
        self.assertEqual(selected, select(list(reversed(records))))
        self.assertEqual([c["record_id"] for c in selected["cases"]], ["100", "210", "201"])
        self.assertEqual([c["complete_windows"] for c in selected["cases"]], [4, 4, 10])
        self.assertEqual(selected["expected_member_forwards"], 54)
        self.assertEqual(len({c["group_id"] for c in selected["cases"]}), 3)

    def test_direct_transition_requires_pure_windows_in_all_three_states(self):
        records = [record("100", [episode(0, 650000, "(N")]),
                   record("201", [episode(0, 10000, "(N"), episode(10000, 22000, "(AFIB"),
                                  episode(22000, 650000, "(N")]),
                   record("210", [episode(0, 600000, "(AFIB"), episode(600000, 650000, "(T")])]
        selected = select(records)
        c = selected["cases"][2]
        self.assertEqual([x["label"] for x in c["reference_intervals"]], ["(N", "(AFIB", "(N"])
        self.assertEqual(c["start_tick"], 3600)
        self.assertEqual(c["end_tick"], 28800)
        self.assertTrue(selected["direct_transition_candidates"][0]["eligible"])


if __name__ == "__main__":
    unittest.main()
