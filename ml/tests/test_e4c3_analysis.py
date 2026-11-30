"""Manual synthetic prediction matrices; no trained predictor/data access."""
import copy
import unittest

from ml.src.rhythm.e4c3_analysis import (
    TAU, analyse, cohort_metrics, join_manifest, matrix_metrics,
    participant_weighted, ranking_metrics, comparison_vs_10, pilot_fidelity,
)


def ref(label):
    return {"label":label,"disposition":"pure_binary"if label in("N","AFIB")else"nonbinary",
            "annotation_labels":["("+label]if label else["(NOD"]}


def fixture():
    records=[];jobs=[];results=[]
    for rid,label in(("108","N"),("203","AFIB")):
        records.append({"record_id":rid,"group_id":"subject_"+rid,"split":"validation","start_tick":0,"end_tick":20,"ticks_per_second":1,
                        "rhythm_intervals":[{"start_tick":0,"end_tick":20,"label":"("+label}]})
        for end in(10,15,20):
            for L in(5,7,10):
                job={"job_id":f'{rid}:{end}:{L}',"kind":"common","record_id":rid,"group_id":"subject_"+rid,"split":"validation",
                     "start_tick":end-L,"end_tick":end,"length_seconds":L,"ticks_per_second":1,
                     "instant_id":f'mitbih:{rid}:{end}',"reference":ref(label)}
                jobs.append(job);results.append({"job_id":job["job_id"],"status":"COMPLETED","predicted_class":label,"ensemble_score":.8 if label=="AFIB"else.05,
                                                 "members":[{},{},{}],"inference_seconds":.02,"preparation_seconds":.002,"total_seconds":.03})
        jobs.append({"job_id":f'{rid}:5:5',"kind":"initial5","record_id":rid,"group_id":"subject_"+rid,"split":"validation","start_tick":0,"end_tick":5,
                     "length_seconds":5,"ticks_per_second":1,"instant_id":f'mitbih:{rid}:5',"reference":ref(label)})
        results.append({"job_id":f'{rid}:5:5',"status":"COMPLETED","predicted_class":label,"ensemble_score":.8 if label=="AFIB"else.05})
    return {"records":records,"jobs":jobs},results


def row(label,pred,score=None,group="g",rid="108",instant="x",L=10):
    return {"reference":ref(label),"analysis_prediction":pred,"analysis_score":score,"group_id":group,"record_id":rid,
            "instant_id":instant,"length_seconds":L,"start_tick":0,"end_tick":10}


class TestMetrics(unittest.TestCase):
    def test_manual_operational_absence_is_not_N(self):
        m=matrix_metrics([[3,1,1],[2,4,1]])
        self.assertEqual(m["n"],12);self.assertEqual(m["answered"],10);self.assertEqual(m["unavailable"],2)
        self.assertEqual(m["FN"],2);self.assertEqual(m["unavailable_by_class"],{"N":1,"AFIB":1})
        self.assertAlmostEqual(m["operational"]["by_class"]["N"]["f1"],.6)
        self.assertAlmostEqual(m["operational"]["by_class"]["AFIB"]["f1"],2/3)
        self.assertAlmostEqual(m["operational"]["macro_f1"],(.6+2/3)/2)
        self.assertAlmostEqual(m["operational"]["sensitivity_afib"],4/7)
        self.assertAlmostEqual(m["operational"]["specificity"],3/5)
        self.assertAlmostEqual(m["operational"]["precision_afib"],4/5)

    def test_manual_conditional_denominators(self):
        m=matrix_metrics([[3,1,1],[2,4,1]])["conditional_on_response"]
        self.assertEqual(m["n"],10)
        self.assertAlmostEqual(m["by_class"]["N"]["f1"],2/3)
        self.assertAlmostEqual(m["by_class"]["AFIB"]["f1"],8/11)
        self.assertAlmostEqual(m["sensitivity_afib"],4/6)
        self.assertAlmostEqual(m["specificity"],3/4)

    def test_all_unavailable_operational_zero_conditional_nonestimable(self):
        m=matrix_metrics([[0,0,2],[0,0,3]])
        self.assertEqual(m["operational"]["macro_f1"],0)
        self.assertIsNone(m["conditional_on_response"]["macro_f1"])
        self.assertEqual(m["coverage"],0)

    def test_zero_denominator_is_not_estimated(self):
        m=matrix_metrics([[0,0,0],[0,0,0]])
        self.assertIsNone(m["coverage"]);self.assertIsNone(m["operational"]["macro_f1"])
        self.assertIsNone(m["operational"]["sensitivity_afib"])
        self.assertEqual(m["row_percent"],[[None]*3,[None]*3])

    def test_mono_class_macro_not_discrimination(self):
        for matrix in([[10,0,0],[0,0,0]],[[9,1,0],[0,0,0]]):
            m=matrix_metrics(matrix)["operational"]
            self.assertIsNone(m["macro_f1"]);self.assertEqual(m["missing_reference_classes"],["AFIB"])

    def test_negative_matrix_rejected(self):
        with self.assertRaises(ValueError):matrix_metrics([[1,-1,0],[0,2,0]])

    def test_tie_correct_auc_average_precision_manual(self):
        rows=[row("AFIB","AFIB",.8),row("AFIB","AFIB",.5),row("N","AFIB",.5),row("N","N",.2)]
        m=ranking_metrics(rows)
        self.assertEqual(m["roc_auc"],.875);self.assertAlmostEqual(m["average_precision"],5/6)

    def test_all_ties_auc_half_ap_prevalence(self):
        m=ranking_metrics([row("N","AFIB",.5),row("N","AFIB",.5),row("AFIB","AFIB",.5)])
        self.assertEqual(m["roc_auc"],.5);self.assertEqual(m["average_precision"],1/3)

    def test_ranking_missing_answers_not_silent_denominator(self):
        m=ranking_metrics([row("N","N",.1),row("AFIB",None,None),row("AFIB","AFIB",.8)])
        self.assertEqual(m["n"],2);self.assertEqual(m["excluded_without_score_or_answer"],1)
        self.assertEqual(m["roc_auc"],1)

    def test_ranking_requires_two_classes(self):
        m=ranking_metrics([row("N","N",.1)])
        self.assertIsNone(m["roc_auc"]);self.assertIsNone(m["average_precision"])

    def test_equal_participant_weighted_matrix_not_mean_F1(self):
        rows=[row("N","N",.05,"a")for _ in range(99)]+[row("AFIB","N",.05,"b")]
        m=participant_weighted(rows,["a","b","empty"])
        self.assertAlmostEqual(m["matrix"][0][0],.5);self.assertEqual(m["matrix"][1][0],.5)
        self.assertAlmostEqual(m["operational"]["macro_f1"],1/3)
        self.assertEqual(m["participant_weights"]["b"]["participant_weight"],.5)
        self.assertEqual(m["groups_without_eligible_support"],["empty"])

    def test_fixed_class_matrix(self):
        m=cohort_metrics([row("N","AFIB",.8),row("AFIB",None,None)])
        self.assertEqual(m["matrix"],[[0,1,0],[0,0,1]])


class TestPlannedCohorts(unittest.TestCase):
    def test_complete_perfect_cohort(self):
        plan,results=fixture();out=analyse(plan,results)
        for L in("5","7","10"):
            m=out["partitions"]["validation"]["cohorts"]["paired_common"][L]
            self.assertEqual(m["n"],6);self.assertEqual(m["matrix"],[[3,0,0],[0,3,0]])
            self.assertEqual(m["operational"]["macro_f1"],1)

    def test_initial5_excluded_paired_but_operational_separate(self):
        plan,results=fixture();out=analyse(plan,results)
        val=out["partitions"]["validation"]
        self.assertEqual(val["paired_instants"],6)
        self.assertEqual(val["initial5_separate"]["planned_n"],2)
        self.assertEqual(val["operational_pure_with_initial5"]["5"]["n"],8)
        temporal=out["temporal_validation"]["profiles"]
        self.assertEqual(temporal["5/5"]["by_record"][0]["trace"]["first_decision_tick"],5)
        self.assertEqual(temporal["7/5"]["by_record"][0]["trace"]["first_decision_tick"],10)

    def test_failure_does_not_remove_reference_cohort(self):
        plan,results=fixture();results[0]={"job_id":results[0]["job_id"],"status":"FAILED"}
        out=analyse(plan,results)["partitions"]["validation"]["cohorts"]["paired_common"]
        self.assertEqual([out[str(L)]["n"]for L in(5,7,10)],[6,6,6])
        self.assertEqual(out["5"]["matrix"],[[2,0,1],[0,3,0]])

    def test_all_pending_still_has_complete_cohorts(self):
        plan,_=fixture();out=analyse(plan,[])
        self.assertEqual(out["accounting"]["missing_results"],20)
        self.assertEqual(out["partitions"]["validation"]["cohorts"]["paired_common"]["5"]["matrix"],[[0,0,3],[0,0,3]])

    def test_mixed_reference_excludes_same_instant_all_lengths(self):
        plan,results=fixture();plan["jobs"][1]["reference"]={"label":None,"disposition":"mixed","annotation_labels":["(N","(AFIB"]}
        out=analyse(plan,results)["partitions"]["validation"]
        self.assertEqual(out["paired_instants"],5)
        self.assertEqual(out["cohorts"]["pure_per_length"]["5"]["n"],6)
        self.assertEqual(out["cohorts"]["pure_per_length"]["7"]["n"],5)
        self.assertIn("mixed:(N|(AFIB",out["other_rhythm_predictions"]["7"])

    def test_nonbinary_never_N(self):
        plan,results=fixture()
        for job in plan["jobs"]:
            if job["record_id"]=="108":job["reference"]=ref(None)
        val=analyse(plan,results)["partitions"]["validation"]
        self.assertEqual(val["cohorts"]["paired_common"]["5"]["reference_support"],{"N":0,"AFIB":3})
        self.assertEqual(val["other_rhythm_predictions"]["5"]["nonbinary:(NOD"]["N"],3)

    def test_drop_one_influence_is_no_retraining(self):
        plan,results=fixture();influence=analyse(plan,results)["partitions"]["validation"]["influence_remove_one_participant"]
        self.assertEqual(set(influence),{"subject_108","subject_203"})
        self.assertIsNone(influence["subject_203"]["lengths"]["5"]["operational"]["macro_f1"])
        self.assertIn("NOT LOPO",influence["subject_203"]["definition"])

    def test_train_validation_remain_separate(self):
        plan,results=fixture();train=copy.deepcopy(plan["records"][0]);train.update(record_id="100",group_id="subject_100",split="train")
        plan["records"].append(train)
        for old in list(plan["jobs"]):
            if old["record_id"]!="108":continue
            job=copy.deepcopy(old);job.update(record_id="100",group_id="subject_100",split="train",job_id="train:"+old["job_id"],instant_id="train:"+old["instant_id"])
            plan["jobs"].append(job)
        out=analyse(plan,results)
        self.assertEqual(out["partitions"]["validation"]["paired_instants"],6)
        self.assertEqual(out["partitions"]["train"]["paired_instants"],3)
        self.assertIsNone(out["partitions"]["train"]["cohorts"]["paired_common"]["5"]["operational"]["macro_f1"])

    def test_201_202_shared_participant(self):
        plan,results=fixture()
        for r in plan["records"]:r.update(record_id="201"if r["record_id"]=="108"else"202",group_id="shared201202",split="train")
        for j in plan["jobs"]:j.update(record_id="201"if j["record_id"]=="108"else"202",group_id="shared201202",split="train")
        out=analyse(plan,results)["partitions"]["train"]
        self.assertEqual(out["participants"],1)
        self.assertEqual(set(out["cohorts"]["paired_common"]["5"]["by_record"]),{"201","202"})
        self.assertEqual(out["cohorts"]["paired_common"]["5"]["by_participant"]["shared201202"]["n"],6)


class TestIntegrityAndComparison(unittest.TestCase):
    def test_reserved_or_wrong_split_rejected(self):
        plan,results=fixture();plan["records"][0]["record_id"]="101"
        with self.assertRaises(ValueError):join_manifest(plan,results)

    def test_shared_participant_across_split_rejected(self):
        plan,results=fixture();plan["records"].append({**plan["records"][0],"record_id":"100","split":"train"})
        with self.assertRaises(ValueError):join_manifest(plan,results)

    def test_201_202_wrong_group_rejected(self):
        plan,results=fixture()
        plan["records"]=[{**plan["records"][0],"record_id":"201","split":"train"},{**plan["records"][1],"record_id":"202","split":"train"}]
        with self.assertRaises(ValueError):join_manifest(plan,results)

    def test_duplicate_result_rejected(self):
        plan,results=fixture();results.append(results[0])
        with self.assertRaises(ValueError):join_manifest(plan,results)

    def test_unplanned_result_rejected(self):
        plan,results=fixture();results[0]["job_id"]="stranger"
        with self.assertRaises(ValueError):join_manifest(plan,results)

    def test_completed_invalid_member_count_becomes_unavailable(self):
        plan,results=fixture();results[0]["members"]=[{},{}]
        rows,_=join_manifest(plan,results)
        self.assertIsNone(rows[0]["analysis_prediction"])
        self.assertEqual(rows[0]["analysis_unavailable_reason"],"invalid_completed_output")

    def test_wrong_threshold_class_rejected(self):
        plan,results=fixture();results[0]["ensemble_score"]=.9
        with self.assertRaises(ValueError):join_manifest(plan,results)

    def test_tie_is_N(self):
        plan,results=fixture();results[0]["ensemble_score"]=TAU
        rows,_=join_manifest(plan,results);self.assertEqual(rows[0]["analysis_prediction"],"N")

    def test_nan_output_unavailable(self):
        plan,results=fixture();results[0]["ensemble_score"]=float("nan")
        rows,_=join_manifest(plan,results);self.assertIsNone(rows[0]["analysis_prediction"])

    def test_wrong_source_support_rejected(self):
        plan,results=fixture();results[0]["end_tick"]=999
        with self.assertRaises(ValueError):join_manifest(plan,results)

    def test_reference_in_results_cannot_change_frozen_reference(self):
        plan,results=fixture();results[0]["reference"]=ref("AFIB")
        rows,_=join_manifest(plan,results);self.assertEqual(rows[0]["reference"]["label"],"N")

    def test_corrections_new_errors_include_unavailability(self):
        base=[row("AFIB","N",.1,instant="a"),row("N","N",.1,instant="b"),row("AFIB",None,None,instant="c")]
        alt=[row("AFIB","AFIB",.8,instant="a",L=5),row("N",None,None,instant="b",L=5),row("AFIB","N",.1,instant="c",L=5)]
        c=comparison_vs_10({10:base,5:alt,7:base})["5"]["counts"]
        self.assertEqual(c,{"both_correct":0,"corrected_error":1,"new_error":1,"both_incorrect":1})

    def test_pilot_no_nearest_time_matching(self):
        plan,results=fixture();rows,_=join_manifest(plan,results)
        old={**rows[0],"start_tick":6,"end_tick":11,"status":"COMPLETED","predicted_class":"N","ensemble_score":.05}
        out=pilot_fidelity(rows,[old]);self.assertEqual(out["exact_matches"],0)

    def test_parity_excluded_from_all_scientific_denominators(self):
        plan,results=fixture();plan["jobs"].append({"job_id":"parity","kind":"parity"})
        results.append({"job_id":"parity","status":"COMPLETED"})
        out=analyse(plan,results)
        self.assertEqual(out["accounting"]["planned_all"],21)
        self.assertEqual(out["partitions"]["validation"]["paired_instants"],6)

    def test_reused_timers_excluded_from_current_benchmark(self):
        plan,results=fixture();results[0]["reused"]=True
        out=analyse(plan,results)["cost"]["validation"]["5"]
        self.assertEqual(out["reused_n"],1);self.assertEqual(out["times"]["inference_seconds"]["n"],5)


if __name__=="__main__":unittest.main()
