"""Prospective E4-C3 statistics from planned jobs and archived results only.

No predictor, torch, checkpoint, WFDB reader or application import. The manifest
fixes the cohorts before any prediction is observed. Missing jobs remain rows.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

from .e4c3_temporal import analyse_validation

LENGTHS = (5, 7, 10)
CLASS_ORDER = ("N", "AFIB")
PREDICTION_ORDER = ("N", "AFIB", "unavailable")
TAU = 0.21533401574318606
VALIDATION_IDS = frozenset("108 116 118 203 209 212 217 233".split())
TRAIN_IDS = frozenset("100 103 106 109 112 113 115 117 119 121 122 123 124 200 201 202 205 207 208 210 214 215 220 222 223 228 230 234".split())


def ratio(numerator: float, denominator: float) -> float | None:
    return numerator/denominator if denominator else None


def quantiles(values: Iterable[float]) -> dict:
    values = sorted(float(v) for v in values if v is not None and math.isfinite(v))
    if not values:
        return {"n": 0, "median": None, "p95": None, "minimum": None, "maximum": None, "sum": 0.0}
    def at(p):
        index = (len(values)-1)*p
        left, right = math.floor(index), math.ceil(index)
        return values[left] if left == right else values[left]*(right-index)+values[right]*(index-left)
    return {"n": len(values), "median": at(.5), "p95": at(.95),
            "minimum": values[0], "maximum": values[-1], "sum": math.fsum(values)}


def matrix_metrics(matrix: list[list[float]]) -> dict:
    """Fixed N/AFIB reference, N/AFIB/unavailable prediction matrix.

    Absence adds a miss to the true class, never a false prediction of N.
    The operative specificity is correctly answered N / ALL annotated N;
    with abstentions it is explicitly an operational correct-N rate.
    """
    if len(matrix) != 2 or any(len(row) != 3 for row in matrix):
        raise ValueError("Expected 2 by 3 matrix")
    if any(v < 0 or not math.isfinite(v) for row in matrix for v in row):
        raise ValueError("Invalid matrix count")
    tn, fp, u_n = matrix[0]
    fn, tp, u_a = matrix[1]
    support = {"N": tn+fp+u_n, "AFIB": fn+tp+u_a}
    n = sum(support.values())
    answer_n = tn+fp+fn+tp
    def convention(conditional):
        absent_n, absent_a = (0, 0) if conditional else (u_n, u_a)
        stats = {}
        for label, hits, wrong_positive, missed, absent in (
            ("N",tn,fn,fp,absent_n), ("AFIB",tp,fp,fn,absent_a)
        ):
            total = hits+missed+absent
            stats[label] = {"support": total, "tp": hits, "fp": wrong_positive,
                            "fn": missed+absent, "wrong_class_fn": missed,
                            "unavailable_as_miss": absent,
                            "precision": ratio(hits,hits+wrong_positive),
                            "recall": ratio(hits,total),
                            "f1": ratio(2*hits,2*hits+wrong_positive+missed+absent)}
        missing_classes = [c for c in CLASS_ORDER if stats[c]["support"] == 0]
        f1 = [stats[c]["f1"] for c in CLASS_ORDER]
        # Do not advertise a two-class discrimination Macro-F1 for a mono-class record.
        macro = sum(f1)/2 if not missing_classes and all(v is not None for v in f1) else None
        return {"n": answer_n if conditional else n, "by_class": stats,
                "macro_f1": macro, "macro_f1_estimable": not missing_classes and macro is not None,
                "missing_reference_classes": missing_classes,
                "sensitivity_afib": stats["AFIB"]["recall"],
                "precision_afib": stats["AFIB"]["precision"],
                "specificity": stats["N"]["recall"],
                "specificity_definition": "N correct / N with answer" if conditional else "N correct / ALL N (operational correct-N rate with abstentions)",
                "interpretation": "conditional_on_available_binary_answer" if conditional else "operational_absence_counts_as_miss_not_binary_confusion"}
    return {"n": n, "answered": answer_n, "unavailable": u_n+u_a,
            "unavailable_by_class": {"N":u_n,"AFIB":u_a}, "coverage":ratio(answer_n,n),
            "class_order":list(CLASS_ORDER), "prediction_order":list(PREDICTION_ORDER),
            "matrix":matrix, "row_percent":[[ratio(v*100,support[c]) for v in matrix[i]] for i,c in enumerate(CLASS_ORDER)],
            "reference_support":support, "TP":tp,"TN":tn,"FP":fp,"FN":fn,
            "operational":convention(False), "conditional_on_response":convention(True)}


def ranking_metrics(rows: Iterable[dict]) -> dict:
    """Tie-correct ROC-AUC (Mann–Whitney) and step average precision.

    Both are secondary on AVAILABLE scores; AP is not trapezoidal PR area.
    No threshold is selected, optimized or changed here.
    """
    rows = list(rows)
    included = [r for r in rows if r.get("analysis_prediction") in CLASS_ORDER and
                r.get("analysis_score") is not None and r["reference"]["label"] in CLASS_ORDER]
    positives = sum(r["reference"]["label"] == "AFIB" for r in included)
    negatives = len(included)-positives
    base = {"n":len(included),"positive_n":positives,"negative_n":negatives,
            "excluded_without_score_or_answer":len(rows)-len(included),
            "score_population":"available_binary_answers_only",
            "average_precision_definition":"step AP grouped by identical score; not trapezoidal PR area"}
    if not positives or not negatives:
        return {**base,"roc_auc":None,"average_precision":None,"reason":"both_reference_classes_required"}
    groups: dict[float,list[int]] = {}
    for r in included:
        tally=groups.setdefault(float(r["analysis_score"]),[0,0])
        tally[1 if r["reference"]["label"] == "AFIB" else 0] += 1
    neg_before=0;credit=0.0
    for score in sorted(groups):
        n_neg,n_pos=groups[score]
        credit += n_pos*(neg_before+.5*n_neg)
        neg_before += n_neg
    cumulative_tp=cumulative_fp=0;ap=0.0
    for score in sorted(groups,reverse=True):
        n_neg,n_pos=groups[score]
        cumulative_tp+=n_pos;cumulative_fp+=n_neg
        ap+=(n_pos/positives)*(cumulative_tp/(cumulative_tp+cumulative_fp))
    return {**base,"roc_auc":credit/(positives*negatives),"average_precision":ap,"reason":None}


def cohort_metrics(rows: Iterable[dict]) -> dict:
    rows=list(rows)
    matrix=[[0,0,0],[0,0,0]]
    for row in rows:
        label=row["reference"]["label"]
        if label not in CLASS_ORDER or row["reference"]["disposition"] != "pure_binary":
            raise ValueError("Nonbinary reference in a binary cohort")
        pred=row.get("analysis_prediction") or "unavailable"
        matrix[CLASS_ORDER.index(label)][PREDICTION_ORDER.index(pred)] += 1
    return {**matrix_metrics(matrix), "records":sorted({r["record_id"]for r in rows}),
            "groups":sorted({r["group_id"]for r in rows}),
            "participants":len({r["group_id"]for r in rows}),
            "ranking":ranking_metrics(rows)}


def participant_weighted(rows: Iterable[dict], all_groups: Iterable[str] = ()) -> dict:
    by_group=defaultdict(list)
    for row in rows:by_group[row["group_id"]].append(row)
    count=len(by_group);matrix=[[0.0]*3 for _ in range(2)]
    weights={}
    for group,items in sorted(by_group.items()):
        weight=1/(count*len(items));weights[group]={"n":len(items),"participant_weight":1/count,"weight_per_support":weight}
        for row in items:
            matrix[CLASS_ORDER.index(row["reference"]["label"])][PREDICTION_ORDER.index(row.get("analysis_prediction")or"unavailable")]+=weight
    return {"definition":"Each represented participant has total weight 1/G; each of its n_g supports has weight 1/(G*n_g). Metrics derive from the weighted matrix; not an average of participant F1.",
            "participant_weights":weights,"groups_without_eligible_support":sorted(set(all_groups)-set(by_group)),
            "weighted_matrix_units":"probability_mass_summing_to_one_if_nonempty",
            **matrix_metrics(matrix)}


def _per_key(rows: list[dict], key: str, all_ids: Iterable[str]) -> dict:
    grouped=defaultdict(list)
    for row in rows:grouped[row[key]].append(row)
    return {value:cohort_metrics(grouped[value])for value in sorted(set(all_ids)|set(grouped))}


def comparison_vs_10(rows_by_length: dict[int,list[dict]]) -> dict:
    reference={r["instant_id"]:r for r in rows_by_length[10]}
    output={}
    for length in (5,7):
        alternative={r["instant_id"]:r for r in rows_by_length[length]}
        if set(reference)!=set(alternative):raise ValueError("Paired comparison must use identical instant IDs")
        counts=Counter();events=[]
        for instant_id,base in reference.items():
            alt=alternative[instant_id];label=base["reference"]["label"]
            base_ok=base.get("analysis_prediction")==label;alt_ok=alt.get("analysis_prediction")==label
            state="both_correct"if base_ok and alt_ok else"corrected_error"if alt_ok else"new_error"if base_ok else"both_incorrect"
            counts[state]+=1
            if base.get("analysis_prediction")!=alt.get("analysis_prediction"):
                events.append({"instant_id":instant_id,"record_id":base["record_id"],"group_id":base["group_id"],
                               "end_tick":base["end_tick"],"reference":label,
                               "prediction_10":base.get("analysis_prediction"),"prediction_alternative":alt.get("analysis_prediction"),
                               "classification":state})
        base_metrics=cohort_metrics(rows_by_length[10]);alt_metrics=cohort_metrics(rows_by_length[length])
        differences={}
        for metric in ("macro_f1","sensitivity_afib","precision_afib","specificity"):
            a=alt_metrics["operational"][metric];b=base_metrics["operational"][metric]
            differences[metric+"_percentage_points"]=(a-b)*100 if a is not None and b is not None else None
        differences["coverage_percentage_points"]=(alt_metrics["coverage"]-base_metrics["coverage"])*100 if base_metrics["coverage"] is not None else None
        output[str(length)]={"reference_length":10,"alternative_length":length,"n":len(reference),
                             "counts":{k:counts[k]for k in("both_correct","corrected_error","new_error","both_incorrect")},
                             "differences":differences,"discordances":events}
    return output


def join_manifest(manifest: dict, results: Iterable[dict]) -> tuple[list[dict],dict]:
    records=manifest["records"]
    recs={str(r["record_id"]):r for r in records}
    if len(recs)!=len(records):raise ValueError("Duplicate record metadata")
    groups={}
    for record_id,record in recs.items():
        split=record["split"]
        if record_id not in (VALIDATION_IDS if split=="validation"else TRAIN_IDS if split=="train"else set()):
            raise ValueError("Record outside authorized development split")
        group=record["group_id"]
        if group in groups and groups[group]!=split:raise ValueError("Participant shared across splits")
        groups[group]=split
    if "201"in recs and"202"in recs and recs["201"]["group_id"]!=recs["202"]["group_id"]:
        raise ValueError("201 and 202 must identify one participant")
    jobs=manifest["jobs"]
    planned={j["job_id"]:j for j in jobs}
    if len(planned)!=len(jobs):raise ValueError("Duplicate planned job ID")
    keyed={};result_status=Counter()
    for result in results:
        job_id=result["job_id"]
        if job_id not in planned:raise ValueError("Unplanned result")
        if job_id in keyed:raise ValueError("Duplicate result; recovery must not append repeated completion")
        keyed[job_id]=result;result_status[result.get("status","UNKNOWN")]+=1
    rows=[];kind_counts=Counter();seen_supports=set()
    for job in jobs:
        kind=job["kind"]
        if kind=="parity":continue
        if kind not in("common","initial5"):raise ValueError("Unknown planned scientific job kind")
        record_id=str(job["record_id"]);record=recs[record_id]
        if job["split"]!=record["split"]or job["group_id"]!=record["group_id"]:
            raise ValueError("Job provenance disagrees with record inventory")
        fs=int(job.get("ticks_per_second",job.get("fs",0)))
        length=int(job["length_seconds"]);end=int(job["end_tick"]);start=int(job["start_tick"])
        if length not in LENGTHS or fs<=0 or end-start!=length*fs or start<0 or end>int(record["end_tick"]):
            raise ValueError("Invalid support")
        if kind=="common"and(end<10*fs or end%(5*fs)):
            raise ValueError("Common end outside fixed original grid")
        if kind=="initial5"and(length!=5 or start!=0 or end!=5*fs):
            raise ValueError("Invalid separate initial support")
        key=(record_id,length,start,end)
        if key in seen_supports:raise ValueError("Duplicate scientific support")
        seen_supports.add(key)
        row=dict(job);row["record_id"]=record_id;row["ticks_per_second"]=fs
        row.setdefault("instant_id",f"mitbih:{record_id}:{end}")
        result=keyed.get(job["job_id"])
        for field in("record_id","group_id","split","start_tick","end_tick","length_seconds","source_sha256"):
            if result and field in result and result[field]!=job.get(field):
                raise ValueError(f"Result identity mismatch: {field}")
        pred=score=None;reason="missing_result"
        row["status"]=result.get("status","UNKNOWN")if result else"PENDING"
        row["reused"]=bool(result and(result.get("reused")or result.get("status")=="REUSED"))
        if result:
            reason=result.get("error_code",result.get("status","unavailable"))
            candidate=result.get("predicted_class",result.get("class"))
            candidate_score=result.get("ensemble_score",result.get("score"))
            member_ok="members"not in result or len(result["members"])==3
            if row["status"]in("COMPLETED","REUSED")and result.get("available_prediction")is not False:
                if candidate in CLASS_ORDER and isinstance(candidate_score,(int,float))and not isinstance(candidate_score,bool)and math.isfinite(candidate_score)and 0<=candidate_score<=1 and member_ok:
                    expected="AFIB"if candidate_score>TAU else"N"
                    if candidate!=expected:raise ValueError("Archived class contradicts fixed threshold")
                    pred=candidate;score=float(candidate_score);reason=None
                else:reason="invalid_completed_output"
            for field in("preparation_seconds","inference_seconds","total_seconds","tensor_sha256","preparation","decision_certificate","member_scores"):
                if field in result:row[field]=result[field]
        row["analysis_prediction"]=pred;row["analysis_score"]=score;row["analysis_unavailable_reason"]=reason
        rows.append(row);kind_counts[kind]+=1
    accounting={"planned_all":len(jobs),"result_rows":len(keyed),"missing_results":len(planned)-len(keyed),
                "result_status_counts":dict(result_status),"scientific_kind_counts":dict(kind_counts),
                "scientific_status_counts":dict(Counter(r["status"]for r in rows)),
                "scientific_available":sum(r["analysis_prediction"]is not None for r in rows),
                "scientific_unavailable":sum(r["analysis_prediction"]is None for r in rows),
                "scientific_reused":sum(r["reused"]for r in rows)}
    return rows,accounting


def _reference_category(row: dict) -> str:
    ref=row["reference"]
    if ref["disposition"]=="pure_binary"and ref["label"]in CLASS_ORDER:return ref["label"]
    return ref["disposition"]+":"+"|".join(str(x)for x in ref.get("annotation_labels",[]))


def partition_analysis(rows: list[dict], records: list[dict], split: str) -> dict:
    records=[r for r in records if r["split"]==split]
    common=[r for r in rows if r["split"]==split and r["kind"]=="common"]
    instants=defaultdict(dict)
    for row in common:
        index=row["instant_id"];length=row["length_seconds"]
        if length in instants[index]:raise ValueError("Duplicate length in instant")
        instants[index][length]=row
    if any(set(group)!=set(LENGTHS)for group in instants.values()):
        raise ValueError("Manifest common cohort lacks a planned length")
    paired_ids=sorted(index for index,group in instants.items()if
                      all(group[L]["reference"]["disposition"]=="pure_binary"and group[L]["reference"]["label"]in CLASS_ORDER for L in LENGTHS)
                      and len({group[L]["reference"]["label"]for L in LENGTHS})==1)
    paired_set=set(paired_ids)
    paired_by={L:[r for r in common if r["length_seconds"]==L and r["instant_id"]in paired_set]for L in LENGTHS}
    own_by={L:[r for r in common if r["length_seconds"]==L and r["reference"]["disposition"]=="pure_binary"and r["reference"]["label"]in CLASS_ORDER]for L in LENGTHS}
    record_ids=[str(r["record_id"])for r in records];groups=sorted({r["group_id"]for r in records})
    output={"split":split,"records":record_ids,"participants":len(groups),"groups":groups,
            "planned_common_instants":len(instants),"paired_instants":len(paired_ids),"paired_instant_ids":paired_ids,
            "main":"paired_common"if split=="validation"else"training_diagnostic_separate_not_generalization",
            "cohorts":{},"composition_common_grid":{},"other_rhythm_predictions":{},"influence_remove_one_participant":{},
            "comparisons_vs_10":comparison_vs_10(paired_by)}
    for name,by_length in(("paired_common",paired_by),("pure_per_length",own_by)):
        output["cohorts"][name]={}
        for L,items in by_length.items():
            output["cohorts"][name][str(L)]={**cohort_metrics(items),
                "by_record":_per_key(items,"record_id",record_ids),"by_participant":_per_key(items,"group_id",groups),
                "participant_weighted":participant_weighted(items,groups)}
    for L in LENGTHS:
        items=[r for r in common if r["length_seconds"]==L]
        output["composition_common_grid"][str(L)]=dict(Counter(_reference_category(r)for r in items))
        excluded=[r for r in items if not(r["reference"]["disposition"]=="pure_binary"and r["reference"]["label"]in CLASS_ORDER)]
        other=defaultdict(list)
        for row in excluded:other[_reference_category(row)].append(row)
        output["other_rhythm_predictions"][str(L)]={}
        for category,group in sorted(other.items()):
            answered=sum(r["analysis_prediction"]is not None for r in group);afib=sum(r["analysis_prediction"]=="AFIB"for r in group)
            output["other_rhythm_predictions"][str(L)][category]={"n":len(group),"N":sum(r["analysis_prediction"]=="N"for r in group),
                "AFIB":afib,"unavailable":len(group)-answered,"AFIB_fraction_all_planned":ratio(afib,len(group)),
                "AFIB_fraction_answered":ratio(afib,answered),"coverage":ratio(answered,len(group)),
                "not_binary_normal_reference":True}
    for group in groups:
        subset={L:[r for r in items if r["group_id"]!=group]for L,items in paired_by.items()}
        output["influence_remove_one_participant"][group]={
            "definition":"Remove participant from archived summary only; no retraining; NOT LOPO cross-validation",
            "lengths":{str(L):cohort_metrics(items)for L,items in subset.items()},
            "comparisons_vs_10":comparison_vs_10(subset)}
    initial=[r for r in rows if r["split"]==split and r["kind"]=="initial5"]
    output["initial5_separate"]={"planned_n":len(initial),"composition":dict(Counter(_reference_category(r)for r in initial)),
                                 "binary_pure":cohort_metrics(r for r in initial if r["reference"]["disposition"]=="pure_binary"and r["reference"]["label"]in CLASS_ORDER)}
    output["operational_pure_with_initial5"]={str(L):cohort_metrics(own_by[L]+([r for r in initial if r["reference"]["disposition"]=="pure_binary"and r["reference"]["label"]in CLASS_ORDER]if L==5 else[]))for L in LENGTHS}
    return output


def cost_summary(rows: list[dict]) -> dict:
    output={}
    for split in("validation","train"):
        output[split]={}
        for L in LENGTHS:
            selected=[r for r in rows if r["split"]==split and r["kind"]=="common"and r["length_seconds"]==L]
            current=[r for r in selected if not r["reused"]]
            output[split][str(L)]={"planned_n":len(selected),"reused_n":len(selected)-len(current),
                "timing_scope":"CURRENT campaign only, common grid, including recorded failed-operation times; no historical reused timers",
                "by_status":dict(Counter(r["status"]for r in current)),
                "times":{field:{**quantiles(r.get(field)for r in current),"missing_n":sum(r.get(field)is None for r in current)}
                         for field in("preparation_seconds","inference_seconds","total_seconds")}}
    return output


def pilot_fidelity(rows: list[dict], pilot_rows: Iterable[dict]) -> dict:
    """Exact support identity comparison, never nearest-end matching or pooling.

    The fixed experimental route is compared. Source and tensor certificates
    remain explicit; missing identity fields are NOT inferred to match.
    """
    current={(r["record_id"],r["length_seconds"],r["start_tick"],r["end_tick"]):r for r in rows if r["split"]=="validation"and r["kind"]=="common"}
    checks=[];compatible=[];old_compatible=[]
    for old in pilot_rows:
        if old.get("job_kind")not in(None,"pilot_mitbih")or old.get("source_kind","mitbih")!="mitbih":continue
        key=(str(old["record_id"]),old["length_seconds"],old["start_tick"],old["end_tick"])
        new=current.get(key)
        entry={"record_id":key[0],"length_seconds":key[1],"start_tick":key[2],"end_tick":key[3],"found_exact_support":new is not None}
        if new is None:checks.append(entry);continue
        checks_by_field={}
        for field in("group_id","split","channel_name","unit","source_sha256","tensor_sha256"):
            a=old.get(field);b=new.get(field)
            checks_by_field[field]="not_verified"if a is None or b is None else"match"if a==b else"mismatch"
        old_p=old.get("preparation",{});new_p=new.get("preparation",{})
        for field in("output_shape","tensor_sha256","normalization_mean","normalization_std"):
            a=old_p.get(field);b=new_p.get(field)
            checks_by_field["preparation."+field]="not_verified"if a is None or b is None else"match"if a==b else"mismatch"
        oldscore=old.get("ensemble_score");newscore=new.get("analysis_score")
        difference=abs(oldscore-newscore)if oldscore is not None and newscore is not None else None
        entry.update({"identity_checks":checks_by_field,"score_absolute_difference":difference,
                      "score_equal_1e_7":difference is not None and difference<=1e-7,
                      "predicted_class_same":old.get("predicted_class")==new.get("analysis_prediction")})
        verified=all(value=="match"for value in checks_by_field.values())
        entry["source_and_tensor_identity_verified"]=verified
        if verified:
            compatible.append(new)
            historical=dict(old);historical["kind"]="common";historical["analysis_prediction"]=old.get("predicted_class")if old.get("status")=="COMPLETED"else None
            historical["analysis_score"]=oldscore if historical["analysis_prediction"]else None
            old_compatible.append(historical)
        checks.append(entry)
    # Same paired sample on BOTH sides, derived by reference for all 3 lengths.
    ids=defaultdict(set)
    for row in compatible:
        if row["reference"]["disposition"]=="pure_binary"and row["reference"]["label"]in CLASS_ORDER:ids[row["instant_id"]].add(row["length_seconds"])
    paired={i for i,L in ids.items()if L==set(LENGTHS)and len({r["reference"]["label"]for r in compatible if r["instant_id"]==i})==1}
    return {"comparison":"exact historical support identities, independently of whether prediction improved",
            "checks":checks,"exact_matches":sum(c["found_exact_support"]for c in checks),
            "identity_verified":sum(c.get("source_and_tensor_identity_verified",False)for c in checks),
            "paired_instants_with_verified_identity":len(paired),
            "historical_paired":{str(L):cohort_metrics(r for r in old_compatible if r["length_seconds"]==L and r["instant_id"]in paired)for L in LENGTHS},
            "current_same_paired":{str(L):cohort_metrics(r for r in compatible if r["length_seconds"]==L and r["instant_id"]in paired)for L in LENGTHS},
            "unexplained_class_changes":[c for c in checks if c.get("source_and_tensor_identity_verified")and not c.get("predicted_class_same")],
            "note":"Preparation source version identities differ between E4-C1 and E4-C2; exact derived tensor equality is checked, not assumed. Global checkpoint/decision certificates require the frozen provenance audit."}


def analyse(manifest: dict, results: Iterable[dict], *, pilot_rows: Iterable[dict] | None = None) -> dict:
    rows,accounting=join_manifest(manifest,results)
    partitions={split:partition_analysis(rows,manifest["records"],split)for split in("validation","train")}
    comparison={}
    for L in LENGTHS:
        v=partitions["validation"]["cohorts"]["paired_common"][str(L)]
        t=partitions["train"]["cohorts"]["paired_common"][str(L)]
        deltas={}
        for metric in("macro_f1","sensitivity_afib","precision_afib","specificity"):
            a=t["operational"][metric];b=v["operational"][metric]
            deltas[metric+"_train_minus_validation_pp"]=(a-b)*100 if a is not None and b is not None else None
        deltas["FP_train_minus_validation_count"]=t["FP"]-v["FP"]
        deltas["coverage_train_minus_validation_pp"]=(t["coverage"]-v["coverage"])*100 if t["coverage"]is not None and v["coverage"]is not None else None
        comparison[str(L)]={"train_composition":t["reference_support"],"validation_composition":v["reference_support"],
                            "train_participants":t["participants"],"validation_participants":v["participants"],"differences":deltas}
    return {"schema":"e4c3_analysis/1.0.0","threshold_unchanged":TAU,
            "cohort_definition":"planned pure references independent of success; initial5 and parity excluded from paired/pure comparative metrics",
            "macro_convention":"operative abstentions are misses; macro is non-estimable when either reference class is absent; never average mono-class group F1",
            "accounting":accounting,"partitions":partitions,
            "train_validation_diagnostic":{"comparisons":comparison,"interpretation":"Different populations/compositions; gap alone neither proves nor rules out overfitting; validation reused for development"},
            "cost":cost_summary(rows),"temporal_validation":analyse_validation(manifest["records"],rows),
            "pilot_fidelity":pilot_fidelity(rows,pilot_rows)if pilot_rows is not None else None,
            "rows":rows}


def _load_rows(path: Path) -> list[dict]:
    if path.suffix==".jsonl":return [json.loads(line)for line in path.read_text().splitlines()if line.strip()]
    value=json.loads(path.read_text())
    return value if isinstance(value,list)else value["rows"]


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--results",type=Path,required=True)
    destination=parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--output",type=Path)
    destination.add_argument("--output-dir",type=Path)
    parser.add_argument("--pilot-results",type=Path)
    args=parser.parse_args()
    destination=args.output or args.output_dir
    if destination.exists():raise FileExistsError("Choose new output; do not overwrite previous analyses")
    result=analyse(json.loads(args.manifest.read_text()),_load_rows(args.results),
                   pilot_rows=_load_rows(args.pilot_results)if args.pilot_results else None)
    if args.output_dir:
        args.output_dir.mkdir(parents=True)
        temporal=result.pop("temporal_validation")
        rows=result.pop("rows")
        for name,value in(("summary.json",result),("temporal.json",temporal)):
            with(args.output_dir/name).open("x")as stream:json.dump(value,stream,indent=2,ensure_ascii=False,allow_nan=False);stream.write("\n")
        with(args.output_dir/"rows.jsonl").open("x")as stream:
            for row in rows:stream.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n")
    else:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with args.output.open("x")as stream:json.dump(result,stream,indent=2,ensure_ascii=False,allow_nan=False);stream.write("\n")
    print(json.dumps({"status":"ANALYSIS_COMPLETE","accounting":result["accounting"],"new_forwards":0}))

if __name__=="__main__":main()
