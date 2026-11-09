"""Isolated E4-C1 metadata pilot and durable attempt accounting.

Inventory and deterministic selection import neither torch nor model code. Only
the eight manifest validation records are opened. References remain evaluation
metadata: ``predictor_input`` removes them before a preparation/model callback.
The ledger is a NEW experiment database, never an operational V3 journal.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import time

from . import mitbih_library as library


LENGTHS = (5, 7, 10)
STRIDE_SECONDS = 5
VALIDATION = ("108", "116", "118", "203", "209", "212", "217", "233")
SPLIT_PATH = "ml/data/splits/mitbih_original/rhythm_protocol_v1.json"
MAX_ENSEMBLES = 300
MAX_MEMBERS = 900


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def object_sha256(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def file_sha256(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "e4c1_regular_file_required")
    before = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    after = path.stat()
    require((before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "e4c1_file_changed_during_hash")
    return digest.hexdigest()


def common_ends(start_tick, end_tick, *, ticks_per_second=360, grid_origin_tick=0):
    """All lengths end at the SAME original-clock five-second-grid decision."""
    require(all(type(v) is int for v in (start_tick, end_tick, ticks_per_second, grid_origin_tick)),
            "e4c1_integer_clock_required")
    require(0 <= grid_origin_tick <= start_tick < end_tick and ticks_per_second > 0,
            "e4c1_invalid_scope")
    step = STRIDE_SECONDS * ticks_per_second
    first = grid_origin_tick + ((start_tick + max(LENGTHS) * ticks_per_second - grid_origin_tick + step - 1) // step) * step
    return list(range(first, end_tick + 1, step))


def support_reference(episodes, start_tick, end_tick):
    """Exact half-open overlap, without converting AFL/NOD/unknown into N."""
    require(type(start_tick) is int and type(end_tick) is int and start_tick < end_tick,
            "e4c1_invalid_support")
    pieces, labels, cursor = [], Counter(), start_tick
    for episode in episodes:
        left = max(start_tick, episode["start_tick"])
        right = min(end_tick, episode["end_tick"])
        if left >= right:
            continue
        require(left >= cursor, "e4c1_annotation_overlap_or_unsorted")
        if left > cursor:
            pieces.append({"start_tick": cursor, "end_tick": left, "label": None})
        label = episode["label"]
        labels[str(label)] += right - left
        pieces.append({"start_tick": left, "end_tick": right, "label": label})
        cursor = right
    if cursor < end_tick:
        pieces.append({"start_tick": cursor, "end_tick": end_tick, "label": None})
    covered = sum(labels.values())
    pure = next(iter(labels)) if covered == end_tick - start_tick and len(labels) == 1 else None
    binary = {"(N": "N", "(AFIB": "AFIB"}.get(pure)
    disposition = ("uncovered" if covered != end_tick - start_tick else
                   "pure_binary" if binary is not None else "nonbinary" if pure else "mixed")
    return {"label": binary, "disposition": disposition,
            "annotation_labels": list(labels), "label_ticks": dict(labels),
            "covered_ticks": covered, "duration_ticks": end_tick - start_tick,
            "pieces": pieces}


def _spread(values, limit):
    """Deterministic midpoint quantiles; no model output enters the choice."""
    values = sorted(set(values))
    if len(values) <= limit:
        return values
    return [values[((2 * index + 1) * len(values)) // (2 * limit)] for index in range(limit)]


def select_pilot(inventory, *, per_record=10):
    require(type(per_record) is int and 1 <= per_record <= 10, "e4c1_record_pilot_limit")
    require(tuple(row["record_id"] for row in inventory["selection"]) == VALIDATION,
            "e4c1_validation_inventory_changed")
    instants, jobs = [], []
    for selected in inventory["selection"]:
        require(selected["split"] == "validation" and selected["ticks_per_second"] == 360
                and selected["channel"] == 0 and selected["channel_name"] == "MLII"
                and selected["unit"] == "mV", "e4c1_pilot_source_scope")
        rid = selected["record_id"]
        candidates, bins = {}, {"N": [], "AFIB": [], "transition": [], "other": []}
        for end in common_ends(selected["start_tick"], selected["end_tick"]):
            supports = [{"length_seconds": length, "start_tick": end - length * 360, "end_tick": end,
                         "reference": support_reference(inventory["annotations"][rid], end - length * 360, end)}
                        for length in LENGTHS]
            pure_labels = [row["reference"]["label"] for row in supports]
            common = pure_labels[0] if len(set(pure_labels)) == 1 and pure_labels[0] is not None else None
            category = common or ("transition" if any(row["reference"]["disposition"] == "mixed" for row in supports) else "other")
            candidates[end] = {"supports": supports, "common_reference": common, "category": category}
            bins[category].append(end)
        chosen = {}
        # Up to 4 N + 4 AFIB + 2 transitions, then fill unused quota by
        # midpoint quantiles over remaining original-clock instants. This is an
        # annotation-enriched convenience sample, never prevalence sampling.
        for category, quota in (("N", 4), ("AFIB", 4), ("transition", 2)):
            for end in _spread(bins[category], min(quota, per_record - len(chosen))):
                chosen[end] = "annotation_stratum_" + category + "_midpoint_quantile"
            if len(chosen) == per_record:
                break
        if len(chosen) < per_record:
            remaining = sorted(set(candidates) - set(chosen))
            for end in _spread(remaining, per_record - len(chosen)):
                chosen[end] = "remaining_grid_midpoint_quantile"
        for end in sorted(chosen):
            candidate = candidates[end]
            instant_id = "mitbih:" + rid + ":" + str(end)
            instant = {"instant_id": instant_id, "record_id": rid, "group_id": selected["group_id"],
                       "end_tick": end, "common_reference": candidate["common_reference"],
                       "selection_reason": chosen[end], "category": candidate["category"],
                       "supports": candidate["supports"]}
            instants.append(instant)
            for support in candidate["supports"]:
                job = {**selected, **support, "instant_id": instant_id,
                       "selection_reason": chosen[end], "common_reference": candidate["common_reference"],
                       "source_range_start_tick": selected["start_tick"],
                       "source_range_end_tick": selected["end_tick"],
                       "job_kind": "pilot_mitbih", "route": "experimental"}
                job["job_id"] = "pilot:" + rid + ":" + str(end) + ":" + str(support["length_seconds"])
                jobs.append(job)
    require(len(instants) <= 80 and len(jobs) == 3 * len(instants), "e4c1_pilot_total_limit")
    return {"schema": "e4c1_paired_pilot/1.0.0", "lengths_seconds": list(LENGTHS),
            "stride_seconds": STRIDE_SECONDS, "grid_origin_rule": "original_zero_common_ends",
            "selection_rule": "up_to_4_N_4_AFIB_2_transition_midpoint_quantiles_then_remaining_grid",
            "selected_before_prediction": True, "sample_enriched_by_annotations": True,
            "independent_test": False, "maximum_per_record": per_record,
            "instants": instants, "jobs": jobs,
            "counts": {"instants": len(instants), "ensemble_combinations": len(jobs),
                       "member_invocations": 3 * len(jobs),
                       "common_reference": dict(Counter(row["common_reference"] or "not_common_binary" for row in instants))}}


def audit_sources(root):
    """Read only authorized validation annotations/headers; hash, do not decode DAT."""
    root = Path(root).resolve()
    split = json.loads((root / SPLIT_PATH).read_text())
    require(tuple(split["partitions"]["validation"]["records"]) == VALIDATION,
            "e4c1_validation_partition_changed")
    context, grant, authority_sha256 = library.read_authority(root)
    catalog = context["catalog"]
    records = {row["record_id"]: row for row in catalog["records"]}
    require(records["201"]["group_id"] == records["202"]["group_id"] == "mitdb_subject_201_202",
            "e4c1_shared_participant_changed")
    forbidden = set(split["partitions"]["test"]["records"]) | {r["record_id"] for r in split["excluded_records"]}
    selection = []
    for rid in VALIDATION:
        row = records[rid]
        require(rid not in forbidden and row["split"] == "validation" and row["fs_hz"] == 360,
                "e4c1_forbidden_record")
        channel = next((ch for ch in row["channels"] if ch["name"] == "MLII"), None)
        require(channel is not None and channel["index"] == 0 and channel["unit"] == "mV",
                "e4c1_channel_changed")
        for start in (0, row["samples_per_channel"] - 1):
            library.validate_request({"record_id": rid, "channel": 0, "start_tick": start,
                                      "count": 1, "annotations": True}, grant, catalog)
        source = "mitbih_original/1.0.0/" + rid
        selection.append({"record_id": rid, "group_id": row["group_id"], "split": "validation",
                          "source_kind": "mitbih", "channel": 0, "channel_name": "MLII", "unit": "mV",
                          "start_tick": 0, "end_tick": row["samples_per_channel"],
                          "ticks_per_second": 360, "grid_origin_tick": 0,
                          "source_ref": source, "signal_epoch_id": source + "/epoch/0",
                          "clock_id": source + "/clock/source-index",
                          "source_sha256": row["source_sha256"], "raw_sha256": row["source_sha256"]["dat"]})
    # Imports happen only after EVERY requested record has passed the scope guard.
    import wfdb
    from data.audit_mitbih_original import rhythm_episodes
    files = {relative: file_sha256(root / relative) for relative in
             (SPLIT_PATH, library.CATALOG_PATH, "ml/data/manifests/mitbih_original.json")}
    annotations = {}
    for selected in selection:
        rid = selected["record_id"]
        base = root / catalog["raw_relative_path"] / rid
        for ext, expected in selected["source_sha256"].items():
            path = base.with_suffix("." + ext)
            actual = file_sha256(path)
            require(actual == expected, "e4c1_source_changed")
            files[str(path.relative_to(root))] = actual
        header = wfdb.rdheader(str(base))
        require(header.fs == 360 and header.sig_len == selected["end_tick"] and header.n_sig == 2
                and header.sig_name[0] == "MLII" and header.units[0] == "mV",
                "e4c1_source_header_changed")
        ann = wfdb.rdann(str(base), "atr")
        episodes, _ = rhythm_episodes(ann.sample, ann.symbol, ann.aux_note, header.sig_len)
        rows, cursor = [], 0
        for episode in episodes:
            require(episode["start_sample"] == cursor < episode["end_sample"] <= header.sig_len,
                    "e4c1_annotation_discontinuity")
            rows.append({"start_tick": episode["start_sample"], "end_tick": episode["end_sample"],
                         "label": episode["label"]})
            cursor = episode["end_sample"]
        require(cursor == header.sig_len, "e4c1_annotation_incomplete")
        annotations[rid] = rows
    require(all(file_sha256(root / path) == expected for path, expected in files.items()),
            "e4c1_source_changed_during_inventory")
    require(library.read_authority(root)[2] == authority_sha256, "e4c1_authority_changed")
    afib_groups = sorted({row["group_id"] for row in selection
                          if any(ann["label"] == "(AFIB" for ann in annotations[row["record_id"]])})
    return {"schema": "e4c1_sources/1.0.0", "selection": selection,
            "annotations": annotations, "files": files, "authority_sha256": authority_sha256,
            "afib_validation_groups": afib_groups, "validation_participants": len({r["group_id"] for r in selection}),
            "train_signals_opened": False, "held_out_signals_or_annotations_opened": False,
            "raw_amplitudes_decoded": False, "forbidden_record_ids_not_opened": sorted(forbidden),
            "group_201_202": "mitdb_subject_201_202", "record_clocks_concatenated": False,
            "wfdb_version": wfdb.__version__}


def predictor_input(job):
    """An explicit allowlist, so annotation fields can never enter prediction."""
    keys = ("job_id", "job_kind", "route", "source_kind", "record_id", "group_id", "split",
            "channel", "channel_name", "unit", "ticks_per_second", "grid_origin_tick", "source_ref",
            "signal_epoch_id", "clock_id", "source_sha256", "raw_sha256", "start_tick", "end_tick",
            "length_seconds", "source_range_start_tick", "source_range_end_tick")
    output = {key: job[key] for key in keys if key in job}
    require(output.get("length_seconds") in LENGTHS and type(output.get("length_seconds")) is int,
            "e4c1_unsupported_length")
    require(output.get("source_kind") in ("mitbih", "adc"), "e4c1_source_kind")
    require(output.get("route") in ("experimental", "original"), "e4c1_route")
    tps = output.get("ticks_per_second")
    require(type(tps) is int and tps > 0
            and all(type(output.get(key)) is int for key in
                    ("start_tick", "end_tick", "source_range_start_tick", "source_range_end_tick", "grid_origin_tick"))
            and output["end_tick"] - output["start_tick"] == output["length_seconds"] * tps,
            "e4c1_support_duration")
    require(output["source_range_start_tick"] <= output["start_tick"] < output["end_tick"] <= output["source_range_end_tick"],
            "e4c1_support_outside_scope")
    origin = output["grid_origin_tick"]
    require((output["end_tick"] - origin) % (STRIDE_SECONDS * tps) == 0,
            "e4c1_decision_not_common_grid")
    require(output["route"] != "original" or output["length_seconds"] == 10,
            "e4c1_original_route_only_10s")
    return output


def read_mitbih_support(root, inventory, job):
    """Decode exactly one support; reader receives annotations=False."""
    job = predictor_input(job)
    require(job["source_kind"] == "mitbih" and job["split"] == "validation", "e4c1_read_scope")
    selected = next((row for row in inventory["selection"] if row["record_id"] == job["record_id"]), None)
    require(selected is not None, "e4c1_source_not_frozen")
    for key in ("group_id", "source_sha256", "raw_sha256", "source_ref", "signal_epoch_id", "clock_id",
                "channel", "channel_name", "unit", "ticks_per_second", "grid_origin_tick"):
        require(job[key] == selected[key], "e4c1_source_identity_changed:" + key)
    context, grant, actual = library.read_authority(root)
    require(actual == inventory["authority_sha256"], "e4c1_read_authority_changed")
    request = {"record_id": job["record_id"], "channel": job["channel"],
               "start_tick": job["start_tick"], "count": job["end_tick"] - job["start_tick"], "annotations": False}
    page = library.read_page(root, request, context["catalog"], grant)
    signal = page["signal"]
    samples = signal["samples"]
    expected_ticks = list(range(job["start_tick"], job["end_tick"]))
    require(page["start_tick"] == job["start_tick"] and page["end_tick"] == job["end_tick"]
            and page.get("annotations") is None and signal["representation"] == "raw"
            and signal.get("processing_ref") is None
            and signal["identity"]["source_id"] == job["source_ref"]
            and signal["identity"]["record_id"] == job["record_id"]
            and signal["identity"]["group_id"] == job["group_id"]
            and signal["signal_epoch_id"] == job["signal_epoch_id"]
            and signal["split"] == job["split"]
            and signal["channel"]["index"] == job["channel"]
            and signal["channel"]["name"] == signal["channel"]["lead"] == job["channel_name"]
            and signal["channel"]["unit"] == job["unit"]
            and signal["timebase"]["clock_id"] == job["clock_id"]
            and signal["timebase"]["ticks_per_second"] == 360
            and signal["timebase"]["grid_origin_tick"] == 0
            and signal["timebase"]["uniform_period_ticks"] == 1
            and signal["raw_ref"] == "sha256:" + job["raw_sha256"]
            and signal["provenance"]["source_sha256"] == job["source_sha256"]
            and signal["samples"]["source_indices"] == expected_ticks
            and signal["samples"]["time_ticks"] == expected_ticks
            and len(samples["values"]) == len(expected_ticks), "e4c1_reader_support_changed")
    return list(samples["values"])


class PilotLedger:
    """Every ensemble attempt and member attempt is reserved durably BEFORE use.

    A failed or interrupted reservation is retained and cannot rerun by default.
    An explicit retry consumes a new attempt and budget. Completed exact keys
    return their persisted result; changed source/tensor/model/code/conditions
    yield a different key. No budget is refunded, including process interruption.
    """

    def __init__(self, path, protocol_sha256, *, ensemble_limit=MAX_ENSEMBLES, member_limit=MAX_MEMBERS):
        require(type(ensemble_limit) is int and 1 <= ensemble_limit <= MAX_ENSEMBLES
                and type(member_limit) is int and 1 <= member_limit <= MAX_MEMBERS,
                "e4c1_budget_limit")
        path = Path(path)
        require(not path.is_symlink(), "e4c1_ledger_symlink")
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path, self.protocol_sha256 = path, protocol_sha256
        self.connection = sqlite3.connect(path, timeout=30, isolation_level=None)
        # Inspect before CREATE/PRAGMA: passing a production or historical
        # database by mistake must never add our tables to it.
        existing = {row[0] for row in self.connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if existing and existing != {"campaign", "operations", "members", "events"}:
            self.connection.close()
            raise ValueError("e4c1_foreign_ledger_rejected")
        self.connection.execute("PRAGMA journal_mode=DELETE")
        self.connection.execute("PRAGMA synchronous=FULL")
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS campaign(protocol_sha256 TEXT PRIMARY KEY, ensemble_limit INTEGER, member_limit INTEGER);
            CREATE TABLE IF NOT EXISTS operations(id INTEGER PRIMARY KEY AUTOINCREMENT, identity_key TEXT NOT NULL,
              identity_json TEXT NOT NULL, status TEXT NOT NULL, result_json TEXT, started_utc TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS members(id INTEGER PRIMARY KEY AUTOINCREMENT, operation_id INTEGER NOT NULL,
              member_index INTEGER NOT NULL, status TEXT NOT NULL, result_json TEXT,
              UNIQUE(operation_id,member_index));
            CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, details TEXT NOT NULL);
        """)
        old = self.connection.execute("SELECT protocol_sha256,ensemble_limit,member_limit FROM campaign").fetchall()
        if old:
            if old != [(protocol_sha256, ensemble_limit, member_limit)]:
                self.connection.close()
                raise ValueError("e4c1_ledger_campaign_changed")
        else:
            self.connection.execute("INSERT INTO campaign VALUES(?,?,?)", (protocol_sha256, ensemble_limit, member_limit))
        self.ensemble_limit, self.member_limit = ensemble_limit, member_limit

    def _event(self, kind, details):
        self.connection.execute("INSERT INTO events(kind,details) VALUES(?,?)", (kind, canonical(details)))

    def reserve(self, identity, *, explicit_retry=False):
        require(identity.get("protocol_sha256") == self.protocol_sha256, "e4c1_identity_protocol")
        identity_key = object_sha256(identity)
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            previous = self.connection.execute("SELECT id,status,result_json FROM operations WHERE identity_key=? ORDER BY id DESC LIMIT 1", (identity_key,)).fetchone()
            if previous and previous[1] == "COMPLETED":
                self._event("result_reused", {"operation_id": previous[0], "identity_key": identity_key})
                self.connection.execute("COMMIT")
                return {"reused": True, "operation_id": previous[0], "result": json.loads(previous[2])}
            require(not previous or explicit_retry, "e4c1_incomplete_attempt_requires_explicit_retry")
            ensembles = self.connection.execute("SELECT COUNT(*) FROM operations").fetchone()[0]
            members = self.connection.execute("SELECT COUNT(*) FROM members").fetchone()[0]
            # Reserve capacity for all THREE members; failed ensembles do not
            # permit starting one whose complete member budget is unavailable.
            require(ensembles < self.ensemble_limit and members + 3 <= self.member_limit,
                    "e4c1_budget_exhausted")
            cursor = self.connection.execute("INSERT INTO operations(identity_key,identity_json,status,started_utc) VALUES(?,?,?,?)",
                                             (identity_key, canonical(identity), "RESERVED", datetime.now(timezone.utc).isoformat()))
            operation_id = cursor.lastrowid
            self._event("ensemble_reserved", {"operation_id": operation_id, "identity_key": identity_key, "retry": bool(previous)})
            self.connection.execute("COMMIT")
            return {"reused": False, "operation_id": operation_id}
        except BaseException:
            self.connection.execute("ROLLBACK")
            raise

    def reserve_member(self, operation_id, member_index):
        require(type(member_index) is int and member_index in (0, 1, 2), "e4c1_member_index")
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            state = self.connection.execute("SELECT status FROM operations WHERE id=?", (operation_id,)).fetchone()
            require(state == ("RESERVED",), "e4c1_operation_not_reserved")
            require(self.connection.execute("SELECT COUNT(*) FROM members").fetchone()[0] < self.member_limit,
                    "e4c1_member_budget_exhausted")
            cursor = self.connection.execute("INSERT INTO members(operation_id,member_index,status) VALUES(?,?,?)",
                                             (operation_id, member_index, "RESERVED"))
            self._event("member_reserved", {"operation_id": operation_id, "member_index": member_index, "member_id": cursor.lastrowid})
            self.connection.execute("COMMIT")
            return cursor.lastrowid
        except BaseException:
            self.connection.execute("ROLLBACK")
            raise

    def finish_member(self, member_id, result=None, *, failed=False):
        cursor = self.connection.execute("UPDATE members SET status=?,result_json=? WHERE id=? AND status='RESERVED'",
                                         ("FAILED" if failed else "COMPLETED", canonical(result), member_id))
        require(cursor.rowcount == 1, "e4c1_member_not_reserved")

    def finish(self, operation_id, result, *, failed=False):
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            members = self.connection.execute("SELECT member_index,status FROM members WHERE operation_id=? ORDER BY member_index", (operation_id,)).fetchall()
            require(failed or members == [(0, "COMPLETED"), (1, "COMPLETED"), (2, "COMPLETED")],
                    "e4c1_incomplete_ensemble")
            cursor = self.connection.execute("UPDATE operations SET status=?,result_json=? WHERE id=? AND status='RESERVED'",
                                             ("FAILED" if failed else "COMPLETED", canonical(result), operation_id))
            require(cursor.rowcount == 1, "e4c1_operation_not_reserved")
            self._event("ensemble_finished", {"operation_id": operation_id, "failed": failed})
            self.connection.execute("COMMIT")
        except BaseException:
            self.connection.execute("ROLLBACK")
            raise

    def summary(self):
        return {"ensembles_reserved": self.connection.execute("SELECT COUNT(*) FROM operations").fetchone()[0],
                "members_reserved": self.connection.execute("SELECT COUNT(*) FROM members").fetchone()[0],
                "ensemble_statuses": dict(self.connection.execute("SELECT status,COUNT(*) FROM operations GROUP BY status")),
                "member_statuses": dict(self.connection.execute("SELECT status,COUNT(*) FROM members GROUP BY status")),
                "reused": self.connection.execute("SELECT COUNT(*) FROM events WHERE kind='result_reused'").fetchone()[0],
                "ensemble_limit": self.ensemble_limit, "member_limit": self.member_limit}

    def close(self):
        self.connection.close()


def operation_identity(protocol_sha256, job, prepared, runtime_identity):
    """Full computational identity; no annotation or score-dependent key."""
    required = {"code_sha256", "checkpoints", "decision_policy_sha256", "tau_hex",
                "preparation_sha256", "hardware", "dtype", "threads"}
    require(isinstance(runtime_identity, dict) and required <= set(runtime_identity),
            "e4c1_incomplete_runtime_identity")
    require(len(runtime_identity["checkpoints"]) == 3, "e4c1_member_identities")
    metadata = prepared.metadata
    return {"protocol_sha256": protocol_sha256, "support": predictor_input(job),
            "tensor_sha256": prepared.tensor_sha256, "preparation_metadata": metadata,
            "runtime": runtime_identity}


def execute_prepared(ledger, job, prepared, runtime_identity, member_predictor, *, tau, explicit_retry=False):
    """Execute three callbacks with durable prior reservations (fixture-friendly).

    member_predictor(index, prepared) must return scores/logits; trained callers
    supply eval/no_grad CPU/FP32 models. It receives no job/reference metadata.
    """
    require(type(tau) in (int, float) and math.isfinite(tau) and 0 <= tau <= 1,
            "e4c1_invalid_fixed_threshold")
    require(float(tau).hex() == runtime_identity.get("tau_hex"), "e4c1_threshold_identity")
    identity = operation_identity(ledger.protocol_sha256, job, prepared, runtime_identity)
    reservation = ledger.reserve(identity, explicit_retry=explicit_retry)
    if reservation["reused"]:
        return {**reservation["result"], "reused": True}
    operation_id = reservation["operation_id"]
    members, started = [], time.perf_counter()
    try:
        for index in range(3):
            member_id = ledger.reserve_member(operation_id, index)
            began = time.perf_counter()
            try:
                member = dict(member_predictor(index, prepared))
                for name in ("scores", "logits"):
                    require(isinstance(member.get(name), (list, tuple)) and len(member[name]) == 2
                            and all(type(v) in (int, float) and math.isfinite(v) for v in member[name]),
                            "e4c1_invalid_member_" + name)
                require(all(0 <= v <= 1 for v in member["scores"]), "e4c1_score_range")
                require(abs(math.fsum(member["scores"]) - 1.0) <= 1e-6, "e4c1_score_sum")
                if "forward_seconds" in member:
                    require(type(member["forward_seconds"]) in (int, float)
                            and math.isfinite(member["forward_seconds"]) and member["forward_seconds"] >= 0,
                            "e4c1_forward_timing")
                member.update(member_index=index, callback_wall_seconds=time.perf_counter() - began,
                              tensor_sha256=prepared.tensor_sha256)
                ledger.finish_member(member_id, member)
            except Exception as error:
                ledger.finish_member(member_id, {"reason": type(error).__name__ + ":" + str(error)}, failed=True)
                raise
            members.append(member)
        score = math.fsum(float(member["scores"][1]) for member in members) / 3.0
        result = {**job, "status": "COMPLETED", "operation_id": operation_id, "reused": False,
                  "tensor_sha256": prepared.tensor_sha256, "preparation": prepared.metadata,
                  "members": members, "member_scores": [float(m["scores"][1]) for m in members],
                  "ensemble_score": score, "predicted_class": "AFIB" if score > tau else "N",
                  "inference_seconds": (math.fsum(m["forward_seconds"] for m in members)
                                        if all("forward_seconds" in m for m in members) else None),
                  "operation_wall_seconds": time.perf_counter() - started,
                  "protocol_sha256": ledger.protocol_sha256, "identity_sha256": object_sha256(identity)}
        ledger.finish(operation_id, result)
        return result
    except Exception as error:
        result = {**job, "status": "UNAVAILABLE", "operation_id": operation_id, "reused": False,
                  "reason": type(error).__name__ + ":" + str(error),
                  "tensor_sha256": prepared.tensor_sha256, "preparation": prepared.metadata,
                  "members": members, "member_scores": None, "ensemble_score": None, "predicted_class": None,
                  "inference_seconds": (math.fsum(m["forward_seconds"] for m in members)
                                        if members and all("forward_seconds" in m for m in members) else None),
                  "operation_wall_seconds": time.perf_counter() - started,
                  "protocol_sha256": ledger.protocol_sha256}
        ledger.finish(operation_id, result, failed=True)
        return result
