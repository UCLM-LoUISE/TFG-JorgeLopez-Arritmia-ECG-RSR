"""Exploratory, unweighted comparisons of saved E4-A2 evaluation results.

No model, signal, network or file access. Missing episode responses are retained
as unresolved ordering components, never assigned a fabricated delay in seconds.
"""
from __future__ import annotations

from .e4_evaluation import compare_policies, distribution

STRIDES = (10, 8, 7, 5, 2, 1)
DIRECTIONS = {
    "macro_f1": "max", "afib_recall": "max",
    "effective_eligible_coverage": "max", "temporal_coverage": "max",
    "positive_burden_n": "min", "false_alert_runs_per_hour_n": "min",
    "afib_negative_or_unavailable_fraction": "min",
    "episodes_without_any_valid_afib": "min", "logical_opportunities": "min",
}


def _ratio(a, b):
    return a / b if b else None


def metric_values(policy):
    w, t, r = policy["windows"], policy["temporal"], policy["runtime"]
    episodes = policy["episode_descriptive_rows"]
    return {
        "macro_f1": w["macro_f1"], "afib_recall": w["afib_recall"],
        "afib_precision": w["afib_precision"], "specificity": w["specificity"],
        "effective_eligible_coverage": w["effective_eligible_coverage"],
        "temporal_coverage": t["coverage"], "positive_burden_n": t["positive_burden_n"],
        "false_alert_runs_per_hour_n": t["false_alert_runs_per_hour_n"],
        "afib_negative_or_unavailable_fraction": _ratio(
            t["afib_uncovered_or_negative_samples"], t["afib_samples"]),
        "logical_opportunities": w["planned_full"],
        "service_sum_seconds_reused": r["service_seconds_measured"]["sum"],
        "service_p95_seconds_reused": r["service_seconds_measured"]["p95"],
        "episodes_without_any_valid_afib": sum(
            e["first_valid_afib_delay_seconds_simulated"] is None for e in episodes),
        "prior_positive_episodes": sum(e["preexisting_positive"] for e in episodes),
        "oscillations": t["class_oscillations"],
    }


def difference(value, reference):
    """Absolute native-unit difference and relative %, no division by zero."""
    return {
        "value": value, "reference": reference,
        "absolute_difference": value - reference if value is not None and reference is not None else None,
        "relative_change_percent": 100 * (value - reference) / abs(reference)
            if value is not None and reference not in (None, 0) else None,
        "relative_change_note": "undefined: zero or unavailable reference"
            if reference in (None, 0) else None,
    }


def dominates(left, right, left_delays, right_delays, directions=DIRECTIONS):
    """No worse in every component, strictly better in at least one.

    None delays mean no timely valid AFIB response and sort after every finite
    delay. This only defines an order: no numerical infinity enters summaries.
    Undefined scalar metrics cannot support a dominance claim.
    """
    if len(left_delays) != len(right_delays):
        raise ValueError("Delay components must describe the identical episode cohort")
    strict = False
    for name, direction in directions.items():
        a, b = left[name], right[name]
        if a is None or b is None:
            return False
        if (direction == "min" and a > b) or (direction == "max" and a < b):
            return False
        strict |= a != b
    for a, b in zip(left_delays, right_delays):
        if a is None:
            if b is not None:
                return False
        elif b is None:
            strict = True
        elif a > b:
            return False
        else:
            strict |= a < b
    return strict


def build_tradeoffs(validation):
    policies = validation["policies"]
    names = [str(s) for s in STRIDES]
    if set(policies) != set(names):
        raise ValueError("Primary tradeoff analysis requires exactly the six frozen policies")
    rows = {s: {e["episode_id"]: e for e in policies[s]["episode_descriptive_rows"]} for s in names}
    all_ids = set(rows["10"])
    if any(set(r) != all_ids for r in rows.values()):
        raise ValueError("Policies must retain identical episode inventories")
    cohort = sorted(eid for eid in all_ids if all(
        rows[s][eid]["onset_observed"] and not rows[s][eid]["preexisting_positive"] for s in names))
    excluded = {eid: {
        "onset_not_observed": [s for s in names if not rows[s][eid]["onset_observed"]],
        "prior_positive_policies": [s for s in names if rows[s][eid]["preexisting_positive"]],
    } for eid in sorted(all_ids - set(cohort))}
    values = {s: metric_values(policies[s]) for s in names}
    delays = {s: [rows[s][eid]["first_valid_afib_delay_seconds_simulated"] for eid in cohort] for s in names}
    output = {}
    for s in names:
        output[s] = {
            "metrics": {k: difference(v, values["10"][k]) for k, v in values[s].items()},
            "historical_matched": compare_policies(policies["10"], policies[s]),
            "cohort_delays": {
                "episode_ids": cohort, "delays_seconds_simulated": delays[s],
                "without_timely_response": sum(v is None for v in delays[s]),
                "resolved_only_distribution": distribution(v for v in delays[s] if v is not None),
                "warning": "Conditional distribution; unresolved episodes stay in the cohort and dominance order.",
            },
        }
    dominated_by = {s: [other for other in names if other != s and dominates(
        values[other], values[s], delays[other], delays[s])] for s in names}
    return {
        "reference_stride": 10, "policies": output,
        "pareto": {
            "non_dominated": [s for s in names if not dominated_by[s]],
            "dominated_by": dominated_by, "directions": DIRECTIONS,
            "common_no_prior_onset_episode_ids": cohort,
            "excluded_episode_ids": sorted(excluded), "excluded_episode_reasons": excluded,
            "delay_comparison_identifiable": bool(cohort),
            "rule": "Unweighted componentwise order over fixed scalar metrics and every delay in the same observed-onset/no-prior-positive cohort across all six policies. Unresolved response orders after any finite delay; no fabricated delay value. Other episodes remain in all-episode descriptors and temporal metrics.",
            "scope": "Exploratory reused validation, phase 0 only; no clinical margin or automatic selection.",
        },
    }
