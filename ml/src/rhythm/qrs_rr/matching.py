"""#121: pure, bounded matching of already detected events in one window.

This proposed evaluation addendum does not detect QRS, use WFDB, read signals,
or repair inputs. Its ambiguity policy can differ from WFDB's heuristic even
when the latter produces a valid one-to-one matching.
"""
from __future__ import annotations

from array import array
from numbers import Integral


MATCHER_ID = "issue121_ordered_event_matching"
MATCHER_VERSION = "1.0.0"
WINDOW_SAMPLES = 3600
MATCH_WIDTH = 36
MAX_DP_CELLS = 1_000_000


def matcher_contract() -> dict:
    """Return a fresh, explicit description of the executable policy/limits."""
    count_bytes = array("H").itemsize
    error_bytes = array("L").itemsize
    return {
        "id": MATCHER_ID,
        "version": MATCHER_VERSION,
        "implementation": "qrs_event_matching.match_events",
        "scope": "already_detected_events_in_one_window; no_detector_no_io",
        "input": {
            "indices": "integral_non_boolean",
            "order": "strictly_increasing_unique",
            "domain": "0<=peak<3600",
            "window_samples": WINDOW_SAMPLES,
            "normalization": "none; reject_without_sort_crop_shift_or_deduplication",
        },
        "tolerance": {"absolute_difference_samples": MATCH_WIDTH,
                      "operator": "strict_less_than"},
        "one_to_one_required": True,
        "order_required": True,
        "objectives_in_order": [
            "maximize_pair_count",
            "minimize_total_absolute_error_samples",
            "lexicographically_smallest_list_of_reference_detection_index_pairs",
        ],
        "output": "list_of_[reference_index,detected_index]_in_original_sequences",
        "empty_input": "empty_pair_list; metric_NA_policy_belongs_to_evaluator",
        "algorithm": "suffix_dynamic_programming_then_lexicographic_reconstruction",
        "resources": {
            "maximum_dp_cells_including_boundaries": MAX_DP_CELLS,
            "cell_count": "(reference_count+1)*(detected_count+1)",
            "count_storage": "array_unsigned_short",
            "total_error_storage": "array_unsigned_long",
            "score_bytes_per_cell": count_bytes + error_bytes,
            "maximum_score_array_bytes": MAX_DP_CELLS * (count_bytes + error_bytes),
            "complexity": "O(n*m+n+m)_time; O((n+1)*(m+1)+n+m)_space",
            "overflow_policy": "ValueError_before_DP_allocation; no_fallback_no_dropped_events",
            "rationale": (
                "One million cells bounds both Python DP work and two compact score arrays. "
                "It admits 999 peaks per side without a physiological sparsity assumption; "
                "larger products are technical errors requiring review, never exclusions. "
                "At most 3600 pairs and 35 samples per pair fit the unsigned score types."
            ),
        },
    }


def _validated_peaks(peaks, name: str) -> list[int]:
    """Copy integral coordinates, rejecting malformed inputs without coercion."""
    if (isinstance(peaks, (str, bytes, bytearray, dict, set, frozenset))
            or getattr(peaks, "ndim", 1) != 1):
        raise ValueError(f"{name}: expected a one-dimensional ordered integer sequence.")
    try:
        iterator = iter(peaks)
    except TypeError as error:
        raise ValueError(f"{name}: expected a one-dimensional ordered integer sequence.") from error
    result = []
    for value in iterator:
        # numpy integers implement Integral; numpy booleans do not. No numpy
        # dependency or float/string/bool-to-integer coercion is needed here.
        if not isinstance(value, Integral) or isinstance(value, bool):
            raise ValueError(f"{name}: peaks must be non-boolean integers.")
        integer = int(value)
        if not 0 <= integer < WINDOW_SAMPLES:
            raise ValueError(f"{name}: peak outside [0, 3600).")
        if result and integer <= result[-1]:
            raise ValueError(f"{name}: peaks must be unique and strictly increasing.")
        result.append(integer)
    return result


def match_events(reference_peaks, detected_peaks) -> list[list[int]]:
    """Maximize ordered one-to-one matches, then minimize error and pair list.

    A suffix DP stores only the first two objectives. Every matching either
    skips a reference, skips a detection, or pairs both current events and
    continues strictly after them, so those three alternatives are exhaustive.

    Reconstruction scans candidate first pairs in (reference, detection)
    lexicographic order and takes the first that can attain the DP optimum.
    Repeating on its suffix proves the final full-list tie break. Each scanned
    reference row is consumed once, so reconstruction also costs O(n*m).

    Resource overflow is a technical ValueError before DP allocation. Inputs
    are validated even when the other side is empty. Neither side is mutated.
    """
    reference = _validated_peaks(reference_peaks, "reference_peaks")
    detected = _validated_peaks(detected_peaks, "detected_peaks")
    n, m = len(reference), len(detected)
    stride = m + 1
    cells = (n + 1) * stride
    if cells > MAX_DP_CELLS:
        raise ValueError(
            f"MATCHER_RESOURCE_LIMIT: {cells} DP cells exceed {MAX_DP_CELLS}; "
            "events have not been dropped or repaired.")
    if not n or not m:
        return []

    # H has at least 16 bits and L at least 32 bits. Domain/tolerance bound
    # counts by 3600 and total absolute error by 3600*35=126000.
    counts = array("H", [0]) * cells
    errors = array("L", [0]) * cells
    for ri in range(n - 1, -1, -1):
        row = ri * stride
        next_row = row + stride
        for di in range(m - 1, -1, -1):
            position = row + di
            down, right = next_row + di, position + 1
            best_count, best_error = counts[down], errors[down]
            if (counts[right] > best_count
                    or (counts[right] == best_count and errors[right] < best_error)):
                best_count, best_error = counts[right], errors[right]
            distance = abs(reference[ri] - detected[di])
            if distance < MATCH_WIDTH:
                diagonal = next_row + di + 1
                pair_count = 1 + counts[diagonal]
                pair_error = distance + errors[diagonal]
                if (pair_count > best_count
                        or (pair_count == best_count and pair_error < best_error)):
                    best_count, best_error = pair_count, pair_error
            counts[position], errors[position] = best_count, best_error

    pairs = []
    remaining_count, remaining_error = counts[0], errors[0]
    start_ref = start_det = 0
    while remaining_count:
        chosen = None
        for ri in range(start_ref, n):
            for di in range(start_det, m):
                distance = abs(reference[ri] - detected[di])
                suffix = (ri + 1) * stride + di + 1
                if (distance < MATCH_WIDTH
                        and 1 + counts[suffix] == remaining_count
                        and distance + errors[suffix] == remaining_error):
                    chosen = [ri, di]
                    break
            if chosen is not None:
                break
        if chosen is None:  # Internal invariant, not a recoverable data case.
            raise RuntimeError("No reconstruction attains the event matching DP optimum.")
        ri, di = chosen
        pairs.append(chosen)
        remaining_count -= 1
        remaining_error -= abs(reference[ri] - detected[di])
        start_ref, start_det = ri + 1, di + 1
    return pairs
