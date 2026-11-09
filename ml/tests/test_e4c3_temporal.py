"""Manual artificial clocks/references. No model, waveform or trained weights."""
import unittest

from ml.src.rhythm.e4c3_temporal import (
    analyse_record, analyse_validation, canonical_rhythm, reference_intervals,
    scheduled_ends, state_trace,
)


def record(intervals, end=30, record_id="203", group="subject", split="validation"):
    return {"record_id":record_id,"group_id":group,"split":split,"start_tick":0,
            "end_tick":end,"ticks_per_second":1,
            "rhythm_intervals":[{"start_tick":a,"end_tick":b,"label":label}for a,b,label in intervals]}


def decisions(values, length=10):
    return [{"job_id":str(t),"length_seconds":length,"start_tick":t-length,"end_tick":t,
             "analysis_prediction":p,"analysis_unavailable_reason":"FAILED"if p is None else None}for t,p in values]


class TestReferencesAndSchedules(unittest.TestCase):
    def test_beat_N_is_not_rhythm_N(self):
        self.assertIsNone(canonical_rhythm("N"));self.assertEqual(canonical_rhythm("(N"),"N")
        self.assertEqual(canonical_rhythm("(AFIB"),"AFIB");self.assertIsNone(canonical_rhythm("(NOD"))

    def test_reference_unknown_gaps_explicit(self):
        x=reference_intervals(record([(3,8,"(AFIB"),(12,20,"(N")],25))
        self.assertEqual([(r["start_tick"],r["end_tick"],r["label"])for r in x],[(0,3,None),(3,8,"(AFIB"),(8,12,None),(12,20,"(N"),(20,25,None)])

    def test_adjacent_same_rhythm_merges(self):
        self.assertEqual(len(reference_intervals(record([(0,10,"(AFIB"),(10,30,"(AFIB")]))),1)

    def test_overlap_rejected(self):
        with self.assertRaises(ValueError):reference_intervals(record([(0,20,"(N"),(19,30,"(AFIB")]))

    def test_outside_reference_rejected(self):
        with self.assertRaises(ValueError):reference_intervals(record([(0,31,"(N")]))

    def test_four_schedules_and_incomplete_tail(self):
        r=record([(0,27,"(N")],27)
        self.assertEqual(scheduled_ends(r,5,5),[5,10,15,20,25])
        self.assertEqual(scheduled_ends(r,7,5),[10,15,20,25])
        self.assertEqual(scheduled_ends(r,10,5),[10,15,20,25])
        self.assertEqual(scheduled_ends(r,10,10),[10,20])

    def test_no_seven_second_phase(self):
        with self.assertRaises(ValueError):state_trace(record([(0,30,"(N")]),decisions([(7,"AFIB")],7),7)

    def test_no_complete_support_all_warmup(self):
        x=state_trace(record([(0,4,"(N")],4),[],5)
        self.assertEqual(x["warmup_seconds"],4);self.assertEqual(x["scheduled_decisions"],0)
        self.assertIsNone(x["intervals"][0]["state"])

    def test_missing_decision_does_not_extend_prior_AFIB(self):
        x=state_trace(record([(0,30,"(N")]),decisions([(10,"AFIB"),(20,"N")]),10)
        by_start={r["start_tick"]:r for r in x["intervals"]}
        self.assertEqual(by_start[10]["end_tick"],15)
        self.assertIsNone(by_start[15]["state"]);self.assertEqual(by_start[20]["state"],"N")

    def test_explicit_failure_forces_unavailable(self):
        x=state_trace(record([(0,30,"(N")]),decisions([(10,"AFIB"),(15,None),(20,"AFIB")]),10)
        self.assertTrue(x["events"][2]["new_afib_activation"])
        self.assertIsNone(x["events"][1]["state"])

    def test_last_close_eof_has_zero_held_duration(self):
        x=state_trace(record([(0,20,"(N")],20),decisions([(10,"N"),(15,"N"),(20,"AFIB")]),10)
        self.assertEqual(x["last_decision_tick"],20)
        self.assertFalse(any(r["state"]=="AFIB"for r in x["intervals"]))

    def test_10_10_uses_cached_matching_ends_only(self):
        x=state_trace(record([(0,27,"(N")],27),decisions([(10,"N"),(15,"AFIB"),(20,"N"),(25,"AFIB")]),10,10)
        self.assertEqual([e["tick"]for e in x["events"]],[10,20])
        self.assertEqual(x["intervals"][-1]["end_tick"],27)
        self.assertEqual(x["tail_after_last_close_seconds"],7)
        self.assertIn("no_new_forward",x["derivation"])

    def test_duplicate_decision_rejected(self):
        with self.assertRaises(ValueError):state_trace(record([(0,30,"(N")]),decisions([(10,"N"),(10,"AFIB")]),10)

    def test_wrong_support_duration_rejected(self):
        d=decisions([(10,"N")]);d[0]["start_tick"]=1
        with self.assertRaises(ValueError):state_trace(record([(0,30,"(N")]),d,10)


class TestEpisodes(unittest.TestCase):
    def test_short_episode_without_decision_and_reply_after_end(self):
        x=analyse_record(record([(0,11,"(N"),(11,13,"(AFIB"),(13,30,"(N")]),decisions([(10,"N"),(15,"AFIB"),(20,"N"),(25,"N"),(30,"N")]),10)
        e=x["afib_episodes"][0]
        self.assertTrue(e["without_afib_response_during"])
        self.assertIsNone(e["first_response_delay_seconds"])
        self.assertTrue(e["response_only_after_episode_in_fixed_horizon"])
        self.assertEqual(e["first_post_episode_response_after_end_seconds"],2)
        self.assertEqual(x["episode_summary"]["without_response_during"],1)

    def test_decision_at_onset_counts_and_prior_is_strict_left_limit(self):
        x=analyse_record(record([(0,10,"(N"),(10,20,"(AFIB"),(20,30,"(N")]),decisions([(10,"AFIB"),(15,"AFIB"),(20,"N")]),10)
        e=x["afib_episodes"][0]
        self.assertFalse(e["already_afib_before_onset"])
        self.assertEqual(e["first_response_delay_seconds"],0)
        self.assertEqual(e["first_new_activation_delay_seconds"],0)
        self.assertEqual(e["afib_responses_during"],2)

    def test_decision_at_episode_end_is_only_post_response(self):
        x=analyse_record(record([(0,10,"(N"),(10,15,"(AFIB"),(15,30,"(N")]),decisions([(10,"N"),(15,"AFIB"),(20,"N")]),10)
        e=x["afib_episodes"][0]
        self.assertTrue(e["without_afib_response_during"])
        self.assertEqual(e["first_post_episode_afib_response_tick"],15)
        self.assertEqual(e["first_post_episode_response_after_end_seconds"],0)

    def test_preexisting_AFIB_is_not_new_activation(self):
        x=analyse_record(record([(0,12,"(N"),(12,23,"(AFIB"),(23,30,"(N")]),decisions([(10,"AFIB"),(15,"AFIB"),(20,"AFIB"),(25,"N")]),10)
        e=x["afib_episodes"][0]
        self.assertTrue(e["already_afib_before_onset"]);self.assertTrue(e["any_afib_response_during"])
        self.assertFalse(e["any_new_activation_during"]);self.assertEqual(e["first_response_delay_seconds"],3)

    def test_carried_state_without_reply_remains_missed_reply(self):
        x=analyse_record(record([(0,11,"(N"),(11,13,"(AFIB"),(13,30,"(N")]),decisions([(10,"AFIB"),(15,"N")]),10)
        e=x["afib_episodes"][0]
        self.assertTrue(e["any_published_afib_state_during"])
        self.assertTrue(e["already_afib_before_onset"]);self.assertTrue(e["without_afib_response_during"])

    def test_record_censoring_and_unknown_onset(self):
        x=analyse_record(record([(0,8,"(AFIB"),(8,15,None),(15,30,"(AFIB")]),decisions([(10,"N"),(15,"AFIB"),(20,"AFIB"),(25,"AFIB"),(30,"AFIB")]),10)
        a,b=x["afib_episodes"]
        self.assertTrue(a["left_censored_by_record"])
        self.assertTrue(b["right_censored_by_record"])
        self.assertTrue(b["onset_preceded_by_unknown_reference"])
        self.assertFalse(b["onset_observed"])
        self.assertEqual(b["post_episode_observation_end_tick"],30)

    def test_post_horizon_does_not_attribute_distant_response(self):
        x=analyse_record(record([(0,10,"(N"),(10,12,"(AFIB"),(12,30,"(N")]),decisions([(10,"N"),(15,"N"),(20,"N"),(25,"AFIB")]),10)
        e=x["afib_episodes"][0]
        self.assertEqual(e["post_episode_observation_end_tick"],22)
        self.assertIsNone(e["first_post_episode_afib_response_tick"])

    def test_next_episode_onset_cuts_previous_post_horizon(self):
        x=analyse_record(record([(0,10,"(N"),(10,12,"(AFIB"),(12,15,"(N"),(15,23,"(AFIB"),(23,30,"(N")]),decisions([(10,"N"),(15,"AFIB"),(20,"N")]),10)
        a,b=x["afib_episodes"]
        self.assertEqual(a["post_episode_observation_end_tick"],15)
        self.assertIsNone(a["first_post_episode_afib_response_tick"])
        self.assertEqual(b["first_afib_response_tick"],15)


class TestNormalTime(unittest.TestCase):
    def test_persistent_false_state_is_one_run_not_one_per_window(self):
        x=analyse_record(record([(0,30,"(N")]),decisions([(10,"AFIB"),(15,"AFIB"),(20,"AFIB"),(25,"N"),(30,"N")]),10)["normal_reference"]
        self.assertEqual(x["published_AFIB_seconds"],15)
        self.assertEqual(x["new_false_activations"],1);self.assertEqual(x["false_run_count"],1)
        self.assertEqual(x["N_hours"],30/3600);self.assertEqual(x["new_false_activations_per_N_hour"],120)
        self.assertEqual(x["unavailable_seconds"],10)

    def test_carried_AFIB_at_N_entry_not_new_false_activation(self):
        x=analyse_record(record([(0,18,"(AFIB"),(18,30,"(N")]),decisions([(10,"AFIB"),(15,"AFIB"),(20,"AFIB"),(25,"N")]),10)["normal_reference"]
        self.assertEqual(x["new_false_activations"],0);self.assertEqual(x["false_run_count"],1)
        self.assertEqual(x["published_AFIB_seconds"],7)
        self.assertTrue(x["false_runs"][0]["carried_at_N_entry"])
        self.assertEqual(x["carried_AFIB_entries"][0]["previous_reference"],"(AFIB")

    def test_new_activation_at_N_entry_keeps_other_rhythm_origin(self):
        x=analyse_record(record([(0,15,"(AFL"),(15,30,"(N")]),decisions([(10,"N"),(15,"AFIB"),(20,"N"),(25,"N")]),10)["normal_reference"]
        self.assertEqual(x["activations_by_reference_entry"],{"entry_from_other_rhythm":1})
        self.assertEqual(x["activations_by_previous_state"],{"N":1})
        self.assertFalse(x["false_runs"][0]["carried_at_N_entry"])

    def test_missing_breaks_false_run_then_new_activation(self):
        x=analyse_record(record([(0,30,"(N")]),decisions([(10,"AFIB"),(20,"AFIB"),(25,"N")]),10)["normal_reference"]
        self.assertEqual(x["new_false_activations"],2);self.assertEqual(x["false_run_count"],2)
        self.assertEqual(x["published_AFIB_seconds"],10);self.assertEqual(x["unavailable_seconds"],15)

    def test_other_rhythms_and_unknown_not_N_denominator(self):
        x=analyse_record(record([(0,10,"(NOD"),(10,20,None),(20,30,"(N")]),decisions([(10,"AFIB"),(15,"AFIB"),(20,"AFIB"),(25,"AFIB")]),10)["normal_reference"]
        self.assertEqual(x["N_seconds"],10);self.assertEqual(x["published_AFIB_seconds"],10)
        self.assertEqual(x["new_false_activations"],0)

    def test_no_N_nonestimable_rates(self):
        x=analyse_record(record([(0,30,"(AFIB")]),decisions([(10,"AFIB")]),10)["normal_reference"]
        self.assertEqual(x["N_seconds"],0);self.assertIsNone(x["new_false_activations_per_N_hour"])

    def test_two_records_same_subject_keep_separate_clocks(self):
        records=[record([(0,30,"(AFIB")],record_id="201",group="same"),record([(0,30,"(N")],record_id="202",group="same")]
        result=analyse_validation(records,[])["profiles"]["10/5"]
        self.assertEqual(result["pooled"]["participants"],1)
        self.assertEqual(len(result["by_record"]),2)
        self.assertEqual(result["pooled"]["episodes_without_response"],1)
        self.assertEqual(result["pooled"]["N_hours"],30/3600)


if __name__=="__main__":unittest.main()
