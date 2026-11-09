"""Artificial E5-A regression data only; no trained checkpoint or ECG access."""
import copy
import math
from pathlib import Path
import tempfile
import unittest

from ml.src.rhythm.e5a_trace import (
    CHECKPOINTS, SEEDS, RULE, TAU, artificial_proportional_weights,
    ENSEMBLE_SHA256, POLICY_SHA256, PREPARATION_SHA256,
    new_destination, reconstruct_v3, select_four, trace_card, validate_card, historical_decision, canonical_hash,
)


def fixture(scores=(.1, .2, .9), truth="AFIB", rid="203", start=3600):
    source = "mitbih_original/1.0.0/" + rid
    score = math.fsum(scores) / 3
    predicted = "AFIB" if score > TAU else "N"
    job = dict(job_id=f"common:{rid}:{start+3600}:10", kind="common", split="validation",
               record_id=rid, group_id="mitdb_subject_"+rid, source_ref=source,
               channel=0, channel_name="MLII", unit="mV", start_tick=start,
               end_tick=start+3600, ticks_per_second=360, length_seconds=10,
               reference={"disposition":"pure_binary", "label":truth})
    receipt = dict(job, status="COMPLETED", member_forwards=3, tensor_shape=[1,3600,1],
                   ensemble_sha256=ENSEMBLE_SHA256, decision_policy_sha256=POLICY_SHA256,
                   tensor_sha256="c"*64, ensemble_score=score, predicted_class=predicted,
                   members=[dict(seed=seed, checkpoint_sha256=digest, scores=[1-s,s])
                            for seed,digest,s in zip(SEEDS,CHECKPOINTS,scores)],
                   decision_certificate=dict(rule=RULE, tau=TAU, tie="N", member_seeds=list(SEEDS),
                                             score=score, predicted_class=predicted),
                   preparation=dict(start_tick=start,end_tick=start+3600,clock_id=source+"/clock/source-index",
                                    tensor_sha256="c"*64,context_seconds=10,stride_seconds=5,
                                    preparation_sha256=PREPARATION_SHA256))
    return receipt, job


class TraceTests(unittest.TestCase):
    def test_original_mean_and_arithmetic_terms(self):
        r,_=fixture()
        c=reconstruct_v3(r)
        self.assertEqual(c["score_afib"], math.fsum([.1,.2,.9])/3)
        self.assertEqual(c["prediction"],"AFIB")
        self.assertEqual(c["arithmetic_contributions"],[.1/3,.2/3,.9/3])
        self.assertIn("no confianza",c["disagreement_meaning"])

    def test_strict_threshold_equality_is_N(self):
        self.assertEqual(historical_decision(TAU),"N")
        self.assertEqual(historical_decision(math.nextafter(TAU,math.inf)),"AFIB")
        self.assertEqual(historical_decision(math.nextafter(TAU,-math.inf)),"N")

    def test_fsum_division_preserves_actual_rounding_at_threshold(self):
        r,_=fixture((TAU,TAU,TAU))
        result=reconstruct_v3(r)
        self.assertEqual(result["score_afib"],math.fsum([TAU]*3)/3)
        self.assertEqual(result["prediction"],historical_decision(math.fsum([TAU]*3)/3))

    def test_missing_or_reordered_member_rejected(self):
        for change in (lambda r:r["members"].pop(),lambda r:r["members"].reverse()):
            r,_=fixture();change(r)
            with self.assertRaises(ValueError):reconstruct_v3(r)

    def test_wrong_checkpoint_rejected(self):
        r,_=fixture();r["members"][0]["checkpoint_sha256"]="0"*64
        with self.assertRaises(ValueError):reconstruct_v3(r)

    def test_absent_nonfinite_or_out_of_range_score_rejected(self):
        for invalid in (None,float("nan"),float("inf"),-.1,1.1,True):
            r,_=fixture();r["members"][0]["scores"][1]=invalid
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):reconstruct_v3(r)

    def test_unknown_threshold_and_changed_rule_rejected(self):
        for key,value in (("tau",None),("tau",.5),("rule","argmax"),("tie","AFIB")):
            r,_=fixture();r["decision_certificate"][key]=value
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):reconstruct_v3(r)

    def test_failed_and_corrupt_combination_rejected(self):
        for key,value in (("status","FAILED"),("ensemble_score",.99),("predicted_class","N")):
            r,_=fixture();r[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):reconstruct_v3(r)

    def test_real_card_only_traces_recorded_calculation(self):
        r,j=fixture();card=trace_card(r,j,source_sha256="e"*64)
        self.assertEqual(card["expert_review"]["status"],"pendiente de revisión experta")
        self.assertEqual(card["ecg_attribution"]["status"],"no calculada")
        self.assertEqual(card["physiological_measurements"]["status"],"no disponible")

    def test_test_reserved_and_unknown_record_rejected(self):
        for record,split in (("221","test"),("221","validation"),("203","test")):
            r,j=fixture(rid=record);r["split"]=j["split"]=split
            with self.subTest(record=record,split=split),self.assertRaises(ValueError):trace_card(r,j,source_sha256="e"*64)

    def test_support_source_and_preparation_mismatch_rejected(self):
        for key,value in (("start_tick",3601),("channel",1),("source_ref","other/1/203"),
                          ("unit","ADC"),("reference",{"label":"N"})):
            r,j=fixture();r[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):trace_card(r,j,source_sha256="e"*64)
        r,j=fixture();r["preparation"]["clock_id"]="different clock"
        with self.assertRaises(ValueError):trace_card(r,j,source_sha256="e"*64)

    def test_explanation_linked_to_other_support_or_model_rejected(self):
        for key in ("start_tick","ensemble_sha256"):
            r,j=fixture();c=trace_card(r,j,source_sha256="e"*64)
            c["explanation_identity"][key]="other"
            with self.subTest(key=key),self.assertRaises(ValueError):validate_card(c)

    def test_resealed_invalid_identity_does_not_become_authorized(self):
        for key,value in (("record_id","221"),("split","test"),("ensemble_sha256","bad-model"),
                          ("start_tick",-3600),("checkpoint_sha256",["bad"]*3),
                          ("group_id","other-person"),("source_ref","other/2/203"),
                          ("clock_id","other-clock"),("channel_name","V1"),("unit","ADC"),
                          ("length_seconds",7),("preparation_sha256","0"*64),("tensor_sha256",None)):
            r,j=fixture();c=trace_card(r,j,source_sha256="e"*64)
            c["identity"][key]=value;c["explanation_identity"]=copy.deepcopy(c["identity"])
            c["identity_sha256"]=canonical_hash(c["identity"])
            with self.subTest(key=key),self.assertRaises(ValueError):validate_card(c)

    def test_no_unmeasured_physiology_or_expert_agreement(self):
        for field,value in (("physiological_measurements",{"status":"no onda P"}),
                            ("expert_review",{"status":"Carlos coincide"}),
                            ("ecg_attribution",{"status":"disponible"})):
            r,j=fixture();c=trace_card(r,j,source_sha256="e"*64);c[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):validate_card(c)

    def test_weights_absent_or_terms_modified_rejected(self):
        for key,value in (("member_weights",None),("arithmetic_contributions",[.1,.1,.1]),("threshold",None)):
            r,j=fixture();c=trace_card(r,j,source_sha256="e"*64);c["calculation"][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):validate_card(c)

    def test_selection_four_outcomes_deterministic_without_row_order(self):
        pairs=[fixture((s,s,s),truth=truth,rid=rid,start=start)
               for truth,s,rid,start in (("N",.1,"108",3600),("AFIB",.9,"203",3600),
                                         ("N",.9,"108",7200),("AFIB",.1,"203",7200),
                                         ("N",.9,"108",10800))]
        jobs={j["job_id"]:j for _,j in pairs}
        result=select_four((r for r,_ in reversed(pairs)),jobs,source_sha256="e"*64)
        self.assertEqual(set(result["cards"]),{"TN","TP","FP","FN"})
        self.assertEqual(result["cards"]["FP"]["identity"]["start_tick"],7200)
        self.assertEqual(result["eligible_receipts"],5)
        self.assertEqual(result["new_trained_forwards"],0)

    def test_duplicate_or_unplanned_receipt_rejected(self):
        r,j=fixture()
        with self.assertRaises(ValueError):select_four([r,r],{j["job_id"]:j},source_sha256="e"*64)
        with self.assertRaises(ValueError):select_four([r],{},source_sha256="e"*64)

    def test_missing_outcome_stays_missing(self):
        r,j=fixture();out=select_four([r],{j["job_id"]:j},source_sha256="e"*64)
        self.assertEqual(out["missing_outcomes"],["TN","FP","FN"])

    def test_artificial_provenance_remains_explicit(self):
        r,j=fixture();c=trace_card(r,j,source_sha256="e"*64);c["provenance"]="artificial"
        self.assertEqual(validate_card(c)["provenance"],"artificial")
        c["provenance"]="unknown"
        with self.assertRaises(ValueError):validate_card(c)


class ProposalFormulaTests(unittest.TestCase):
    def test_artificial_proportional_example(self):
        weights=artificial_proportional_weights([.6,.9],provenance="artificial")
        self.assertEqual(weights,[.6/1.5,.9/1.5]);self.assertAlmostEqual(sum(weights),1)

    def test_real_inputs_forbidden(self):
        with self.assertRaises(ValueError):artificial_proportional_weights([.6,.9],provenance="real")

    def test_unestimable_or_zero_denominator_no_fallback(self):
        for metrics in ([],[None,.5],[0,0],[float("nan"),.5]):
            with self.subTest(metrics=metrics),self.assertRaises(ValueError):artificial_proportional_weights(metrics,provenance="artificial")


class DestinationTests(unittest.TestCase):
    def test_new_destination_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest="private/e5a-auditoria-ensemble/r1/trace"
            self.assertTrue(new_destination(tmp,dest).is_dir())
            with self.assertRaises(ValueError):new_destination(tmp,dest)

    def test_escape_absolute_and_bare_root_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for dest in ("private/e5a-auditoria-ensemble/../../outside",tmp,"private/e5a-auditoria-ensemble"):
                with self.subTest(dest=dest),self.assertRaises(ValueError):new_destination(tmp,dest)
            self.assertFalse((Path(tmp)/"outside").exists())

    def test_symlink_even_before_dotdot_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)/"private/e5a-auditoria-ensemble";base.mkdir(parents=True)
            (base/"link").symlink_to(Path(tmp)/"missing",target_is_directory=True)
            with self.assertRaises(ValueError):new_destination(tmp,"private/e5a-auditoria-ensemble/link/../new")

    def test_legitimate_internal_dotdot(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=new_destination(tmp,"artifacts/tfg/e5a_ensemble_explicabilidad/tmp/../r1")
            self.assertEqual(path.name,"r1")


if __name__ == "__main__":
    unittest.main()
