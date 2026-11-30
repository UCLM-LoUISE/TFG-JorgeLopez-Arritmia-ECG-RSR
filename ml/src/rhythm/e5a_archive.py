"""E5-A: exact archive joins and descriptive errors; standard library only.

No model loader, signal reader, threshold fitting or new ensemble belongs here.
An identity describes the original physical support, independently of a model's
internal representation. Missing and invalid results retain their denominator.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import math


CLASSES = ("N", "AFIB")
SCORE_KINDS = {"afib_score", "margin", "label_only"}
VALIDATION_RECORDS = frozenset({"108", "116", "118", "203", "209", "212", "217", "233"})
TRAIN_RECORDS = frozenset({"100", "103", "106", "109", "112", "113", "115", "117", "119",
                           "121", "122", "123", "124", "200", "201", "202", "205", "207",
                           "208", "210", "214", "215", "220", "222", "223", "228", "230", "234"})


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


@dataclass(frozen=True, order=True)
class SegmentIdentity:
    dataset: str
    version: str
    record_id: str
    group_id: str
    split: str
    channel: str
    unit: str
    clock_id: str
    start_tick: int
    end_tick: int
    ticks_per_second: int
    reference: str
    eligibility: str = "pure_binary"

    def __post_init__(self):
        require(self.split in {"train", "validation"}, "reserved_or_unknown_split")
        require(all(isinstance(v, str) and v for v in (
            self.dataset, self.version, self.record_id, self.group_id,
            self.channel, self.unit, self.clock_id)), "incomplete_identity")
        require(all(type(v) is int for v in (
            self.start_tick, self.end_tick, self.ticks_per_second)), "ticks_must_be_integers")
        require(0 <= self.start_tick < self.end_tick and self.ticks_per_second > 0,
                "invalid_support")
        require(self.reference in CLASSES and self.eligibility == "pure_binary",
                "not_pure_binary_reference")
        if self.dataset == "mitbih_original":
            if self.split == "validation":
                require(self.record_id in VALIDATION_RECORDS, "unauthorized_validation_record")
            else:
                require(self.record_id in TRAIN_RECORDS, "unauthorized_training_record")
            if self.record_id in {"201", "202"}:
                require(self.group_id == "mitdb_subject_201_202", "shared_participant_201_202")

    def physical_key(self):
        return tuple(v for k, v in asdict(self).items() if k not in {"reference", "eligibility"})


@dataclass(frozen=True)
class CandidateSpec:
    candidate_id: str
    family: str
    task: str
    class_order: tuple[str, ...]
    n_meaning: str
    checkpoint_hashes: tuple[str, ...]
    preparation: str
    score_kind: str
    decision_rule: str | None
    campaign_state: str = "UNKNOWN"

    def eligibility(self, reference=None):
        reasons = []
        if "andreotti" in (self.candidate_id + self.family).lower():
            reasons.append("comparator_excluded_by_scope")
        if self.task != "rhythm_N_AFIB" or self.n_meaning != "annotated_N_rhythm":
            reasons.append("different_task_or_N_semantics")
        if self.class_order != CLASSES:
            reasons.append("class_order_not_accredited_N_AFIB")
        if not self.preparation or not self.checkpoint_hashes:
            reasons.append("incomplete_model_provenance")
        if any(len(h) != 64 or any(c not in "0123456789abcdef" for c in h) for h in self.checkpoint_hashes):
            reasons.append("invalid_checkpoint_hash")
        if len(set(self.checkpoint_hashes)) != len(self.checkpoint_hashes):
            reasons.append("duplicate_checkpoint_inside_candidate")
        if self.score_kind not in SCORE_KINDS:
            reasons.append("unsupported_score_semantics")
        if not self.decision_rule:
            reasons.append("missing_historical_decision_rule")
        shared = sorted(set(self.checkpoint_hashes) & set(reference.checkpoint_hashes)) if reference else []
        admission = []
        if self.campaign_state not in {"COMPLETED", "ISSUE123_COMPLETED_LOCAL"}:
            admission.append("campaign_not_completed")
        if shared:
            admission.append("shared_checkpoint_not_independent_expert")
        return {"comparable_task": not reasons, "reasons": reasons,
                "shared_checkpoints_with_reference": shared,
                "campaign_state": self.campaign_state, "admission_reasons": admission,
                "independent_additional_expert": not reasons and not admission}


@dataclass(frozen=True)
class ArchivedPrediction:
    identity: SegmentIdentity
    label: str | None
    score: float | None
    score_kind: str
    status: str = "available"
    reason: str | None = None

    def usable(self):
        """Return a usable label or an explicit unavailability, never guess N."""
        if self.status != "available":
            return None, self.reason or self.status
        if self.label not in CLASSES:
            return None, "missing_or_invalid_historical_label"
        if self.score_kind == "label_only":
            return (self.label, None) if self.score is None else (None, "unexpected_score")
        if self.score_kind not in SCORE_KINDS:
            return None, "unknown_score_semantics"
        if type(self.score) not in (float, int) or not math.isfinite(self.score):
            return None, "missing_or_nonfinite_score"
        if self.score_kind == "afib_score" and not 0 <= self.score <= 1:
            return None, "score_out_of_range"
        return self.label, None


def expected_index(identities):
    index, physical = {}, {}
    for identity in identities:
        require(isinstance(identity, SegmentIdentity), "identity_required")
        require(identity not in index, "duplicate_expected_support")
        key = identity.physical_key()
        require(key not in physical, "conflicting_expected_reference")
        index[identity] = identity
        physical[key] = identity.reference
    return index


def index_predictions(expected, predictions):
    """The expected support is authoritative; extra/mismatched rows fail closed."""
    expected = expected_index(expected)
    index = {}
    for row in predictions:
        require(row.identity in expected, "prediction_outside_expected_identity")
        require(row.identity not in index, "duplicate_prediction_identity")
        index[row.identity] = row
    return index


def _divide(a, b):
    return a / b if b else None


def metrics(identities, predictions):
    """Fixed N/AFIB order; unavailable is a miss for its true class only."""
    identities = list(identities)
    matrix = [[0, 0, 0], [0, 0, 0]]
    reasons = Counter()
    for identity in identities:
        row = predictions.get(identity)
        label, reason = row.usable() if row else (None, "missing_result")
        matrix[CLASSES.index(identity.reference)][CLASSES.index(label) if label else 2] += 1
        if reason:
            reasons[reason] += 1
    tn, fp, un = matrix[0]
    fn, tp, ua = matrix[1]
    n, a = sum(matrix[0]), sum(matrix[1])
    f1_n = _divide(2 * tn, 2 * tn + fp + fn + un) if n else None
    f1_a = _divide(2 * tp, 2 * tp + fp + fn + ua) if a else None
    return {"n": n + a, "matrix": matrix, "row_order": list(CLASSES),
            "column_order": [*CLASSES, "unavailable"],
            "reference_support": {"N": n, "AFIB": a},
            "answered": n + a - un - ua, "unavailable": un + ua,
            "unavailability_reasons": dict(sorted(reasons.items())),
            "coverage": _divide(n + a - un - ua, n + a),
            "f1_N": f1_n, "f1_AFIB": f1_a,
            "macro_f1": (f1_n + f1_a) / 2 if f1_n is not None and f1_a is not None else None,
            "sensitivity_AFIB": _divide(tp, a), "specificity": _divide(tn, n),
            "precision_AFIB": _divide(tp, tp + fp), "FP": fp, "FN": fn,
            "unavailable_N": un, "unavailable_AFIB": ua}


def _support_counts(identities):
    return {"windows": len(identities),
            "by_class": dict(sorted(Counter(i.reference for i in identities).items())),
            "by_participant": dict(sorted(Counter(i.group_id for i in identities).items()))}


def _complementarity(identities, baseline, candidate):
    counts = Counter({k: 0 for k in (
        "both_correct", "baseline_error_corrected", "new_candidate_error", "both_wrong",
        "disagreement", "baseline_unavailable", "candidate_unavailable", "both_unavailable")})
    for identity in identities:
        b = baseline.get(identity)
        c = candidate.get(identity)
        bl = b.usable()[0] if b else None
        cl = c.usable()[0] if c else None
        if bl is None or cl is None:
            counts["both_unavailable" if bl is None and cl is None else
                   "baseline_unavailable" if bl is None else "candidate_unavailable"] += 1
            continue
        bc, cc = bl == identity.reference, cl == identity.reference
        counts["both_correct" if bc and cc else "baseline_error_corrected" if cc else
               "new_candidate_error" if bc else "both_wrong"] += 1
        counts["disagreement"] += bl != cl
    return dict(counts)


def compare_candidates(baseline_spec, candidate_spec, baseline_expected,
                       candidate_expected, baseline_rows, candidate_rows):
    """Descriptive comparison on exact expected intersection, including failures."""
    require(baseline_spec.eligibility()["comparable_task"], "invalid_baseline_spec")
    eligibility = candidate_spec.eligibility(baseline_spec)
    require(eligibility["comparable_task"], "incompatible_candidate")
    be = expected_index(baseline_expected)
    ce = expected_index(candidate_expected)
    bp = index_predictions(be, baseline_rows)
    cp = index_predictions(ce, candidate_rows)
    require(all(row.score_kind == baseline_spec.score_kind for row in bp.values()), "baseline_score_semantics_mismatch")
    require(all(row.score_kind == candidate_spec.score_kind for row in cp.values()), "candidate_score_semantics_mismatch")
    physical_b = {i.physical_key(): i.reference for i in be}
    for identity in ce:
        if identity.physical_key() in physical_b:
            require(identity.reference == physical_b[identity.physical_key()], "reference_disagreement")
    common = sorted(be.keys() & ce.keys())
    by_group = {}
    for group in sorted({i.group_id for i in common}):
        ids = [i for i in common if i.group_id == group]
        by_group[group] = {"baseline": metrics(ids, bp), "candidate": metrics(ids, cp),
                           "errors": _complementarity(ids, bp, cp)}
    return {"baseline_id": baseline_spec.candidate_id, "candidate_id": candidate_spec.candidate_id,
            "eligibility": eligibility, "expected_baseline": _support_counts(be),
            "expected_candidate": _support_counts(ce), "intersection": _support_counts(common),
            "outside_baseline_only": _support_counts(be.keys() - ce.keys()),
            "outside_candidate_only": _support_counts(ce.keys() - be.keys()),
            "outside_reason": "no_exact_expected_physical_support_in_other_archive",
            "baseline": metrics(common, bp), "candidate": metrics(common, cp),
            "errors": _complementarity(common, bp, cp),
            "by_class": {label: _complementarity([i for i in common if i.reference == label], bp, cp)
                         for label in CLASSES},
            "by_participant": by_group,
            "score_relation": score_relation(common, bp, cp, baseline_spec, candidate_spec),
            "inference": "descriptive_reused_development_only; no new ensemble evaluated"}


def score_relation(identities, baseline, candidate, baseline_spec, candidate_spec):
    if baseline_spec.score_kind != "afib_score" or candidate_spec.score_kind != "afib_score":
        return {"status": "not_comparable", "reason": "margin_or_label_is_not_AFIB_score"}
    pairs = [(baseline[i].score, candidate[i].score) for i in identities
             if i in baseline and i in candidate and baseline[i].usable()[0] and candidate[i].usable()[0]]
    if len(pairs) < 2:
        return {"status": "not_estimable", "n": len(pairs)}
    mx, my = (math.fsum(p[k] for p in pairs) / len(pairs) for k in (0, 1))
    cross = math.fsum((x - mx) * (y - my) for x, y in pairs)
    denom = math.sqrt(math.fsum((x - mx) ** 2 for x, _ in pairs) *
                      math.fsum((y - my) ** 2 for _, y in pairs))
    return {"status": "available" if denom else "not_estimable", "n": len(pairs),
            "pearson": cross / denom if denom else None,
            "meaning": "association of archived uncalibrated AFIB scores; no calibration or causal claim"}
