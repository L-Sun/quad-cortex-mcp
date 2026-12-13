"""Protocol-level state verification for Quad Cortex presets.

Reads back the live BinaryPreset over USB-HID and diffs it against the intended
preset spec (chains, routing, splitters, blocks, parameters, bypass, CPU load).
No GUI / screen scraping involved.
"""
from __future__ import annotations

import time
from typing import Any

from . import catalog


def _model_name(h: int) -> str:
    m = catalog.lookup(h)
    return m["name"] if m else f"#{h}"


def _param_name(h: int, pidx: int) -> str:
    m = catalog.lookup(h)
    if m and 0 <= pidx < len(m["params"]):
        return m["params"][pidx]["name"]
    return f"param[{pidx}]"


def _active_scene(qc) -> int:
    try:
        sc = qc.read_state("Scene", timeout_ms=1500)
        if sc is not None and hasattr(sc, "scene_index"):
            val = int(sc.scene_index)
            if 0 <= val < 8:
                return val
    except Exception:
        pass
    return 0


def _read_param_value(param_msg, scene: int):
    """Extract (kind, value) from a protobuf Parameter message for the given scene."""
    vals = list(getattr(param_msg, "param_values", []))
    if not vals:
        return None, None
    idx = scene if getattr(param_msg, "scene_mode", False) and scene < len(vals) else 0
    pv = vals[idx]
    w = pv.WhichOneof("value")
    if w == "float_value":
        return "float", float(pv.float_value)
    if w == "int_value":
        return "int", int(pv.int_value)
    if w == "string_value":
        return "string", str(pv.string_value)
    return None, None


def _bypass_at(bp, row: int, col: int, scene: int) -> bool | None:
    if row >= len(bp.bypass):
        return None
    brow = bp.bypass[row]
    if col >= len(brow.colBypass):
        return None
    cb = brow.colBypass[col]
    sbs = list(cb.sceneBypass)
    if not sbs:
        return None
    idx = scene if getattr(cb, "sceneMode", False) and scene < len(sbs) else 0
    return bool(sbs[idx].bypass)


def verify_preset_state(
    qc,
    spec: dict[str, Any],
    norm_tol: float = 0.025,
    strict_extra_blocks: bool = False,
) -> dict[str, Any]:
    """Read back the live preset from the Quad Cortex and compare against `spec`.

    Returns a structured verification report:
      {
        "passed": bool,
        "checks_total": int,
        "checks_passed": int,
        "mismatch_count": int,
        "active_scene": int,
        "diffs": [...],
        "cpu": {...} | None,
      }
    """
    bp = qc.get_current_preset()
    if not bp:
        return {
            "passed": False,
            "checks_total": 1,
            "checks_passed": 0,
            "mismatch_count": 1,
            "diffs": [{"kind": "read_failed", "detail": "Could not read live preset over USB-HID"}],
            "cpu": None,
        }

    scene = _active_scene(qc)
    diffs: list[dict[str, Any]] = []
    checks_total = 0
    checks_passed = 0

    expected_positions: set[tuple[int, int]] = set()

    for ch_spec in spec.get("chains", []):
        row = int(ch_spec.get("row", 0))
        if row >= len(bp.chains):
            checks_total += 1
            diffs.append({"kind": "missing_row", "row": row})
            continue

        ch = bp.chains[row]

        # 1. Routing checks
        if ch_spec.get("in_port") is not None:
            checks_total += 1
            exp_in = int(ch_spec["in_port"])
            act_in = int(getattr(ch, "in_portid", 0))
            if act_in == exp_in:
                checks_passed += 1
            else:
                diffs.append({
                    "kind": "routing_in", "row": row,
                    "expected": exp_in, "actual": act_in,
                })

        if ch_spec.get("out_port") is not None:
            checks_total += 1
            exp_out = int(ch_spec["out_port"])
            act_out = int(getattr(ch, "out_portid", 0))
            if act_out == exp_out:
                checks_passed += 1
            else:
                diffs.append({
                    "kind": "routing_out", "row": row,
                    "expected": exp_out, "actual": act_out,
                })

        # 2. Splitter checks
        sp = ch_spec.get("splitter")
        if sp is not None:
            checks_total += 1
            exp_pair = [int(sp.get("split_col", -1)), int(sp.get("mix_col", -1))]
            act_pairs = [[int(s.split), int(s.mix)] for s in ch.split_control_points]
            if act_pairs and act_pairs[0] == exp_pair:
                checks_passed += 1
            else:
                diffs.append({
                    "kind": "splitter", "row": row,
                    "expected": exp_pair, "actual": act_pairs,
                })

        # 3. Block + parameter + bypass checks
        for blk in ch_spec.get("blocks", []):
            col = int(blk["col"])
            exp_hash = int(blk["hash"])
            expected_positions.add((row, col))

            checks_total += 1
            act_model = ch.models[col] if col < len(ch.models) else None
            act_hash = int(getattr(act_model, "hash", 0)) if act_model is not None else 0

            if act_hash != exp_hash:
                diffs.append({
                    "kind": "block_mismatch",
                    "row": row, "col": col,
                    "expected_hash": exp_hash,
                    "expected_name": _model_name(exp_hash),
                    "actual_hash": act_hash,
                    "actual_name": _model_name(act_hash) if act_hash else "<empty>",
                })
                continue
            checks_passed += 1

            # Parameters
            for pidx_raw, exp_disp in (blk.get("params") or {}).items():
                pidx = int(pidx_raw)
                checks_total += 1
                if pidx >= len(act_model.params):
                    diffs.append({
                        "kind": "param_missing",
                        "row": row, "col": col, "hash": exp_hash,
                        "model": _model_name(exp_hash),
                        "param_index": pidx,
                        "expected_display": exp_disp,
                    })
                    continue

                p_msg = act_model.params[pidx]
                pkind, act_val = _read_param_value(p_msg, scene)
                pname = _param_name(exp_hash, pidx)

                if isinstance(exp_disp, str):
                    if str(act_val) == exp_disp:
                        checks_passed += 1
                    else:
                        diffs.append({
                            "kind": "param_mismatch",
                            "row": row, "col": col, "hash": exp_hash,
                            "model": _model_name(exp_hash),
                            "param_index": pidx, "param_name": pname,
                            "expected": exp_disp, "actual": act_val,
                        })
                else:
                    exp_norm = float(catalog.to_norm(exp_hash, pidx, float(exp_disp)))
                    if act_val is None or pkind == "string":
                        diffs.append({
                            "kind": "param_type_mismatch",
                            "row": row, "col": col, "hash": exp_hash,
                            "model": _model_name(exp_hash),
                            "param_index": pidx, "param_name": pname,
                            "expected_display": exp_disp, "actual": act_val,
                        })
                    else:
                        act_norm = float(act_val)
                        delta = abs(act_norm - exp_norm)
                        if delta <= norm_tol:
                            checks_passed += 1
                        else:
                            act_disp = catalog.to_display(exp_hash, pidx, act_norm)
                            diffs.append({
                                "kind": "param_mismatch",
                                "row": row, "col": col, "hash": exp_hash,
                                "model": _model_name(exp_hash),
                                "param_index": pidx, "param_name": pname,
                                "expected_display": float(exp_disp),
                                "actual_display": round(act_disp, 3) if isinstance(act_disp, float) else act_disp,
                                "expected_norm": round(exp_norm, 4),
                                "actual_norm": round(act_norm, 4),
                                "delta_norm": round(delta, 4),
                            })

            # Optional bypass check
            if "bypassed" in blk:
                checks_total += 1
                exp_byp = bool(blk["bypassed"])
                act_byp = _bypass_at(bp, row, col, scene)
                if act_byp == exp_byp:
                    checks_passed += 1
                else:
                    diffs.append({
                        "kind": "bypass_mismatch",
                        "row": row, "col": col, "hash": exp_hash,
                        "model": _model_name(exp_hash),
                        "expected_bypassed": exp_byp,
                        "actual_bypassed": act_byp,
                    })

    # 4. Optional strict check for unexpected ghost blocks
    if strict_extra_blocks:
        for r_idx, ch in enumerate(bp.chains):
            for c_idx, m in enumerate(ch.models):
                if m.hash and (r_idx, c_idx) not in expected_positions:
                    checks_total += 1
                    diffs.append({
                        "kind": "unexpected_block",
                        "row": r_idx, "col": c_idx,
                        "actual_hash": int(m.hash),
                        "actual_name": _model_name(int(m.hash)),
                    })

    # 5. CPU sanity check (non-blocking warning unless overloaded)
    cpu_info = None
    try:
        cpu = qc.latest_broadcast("CPULoad", hold_s=0.6, settle_s=0.15)
        if cpu is not None:
            tot = round(float(getattr(cpu, "total_load", getattr(cpu, "total", 0.0))), 1)
            cpu_info = {
                "total_pct": tot,
                "overloaded": bool(getattr(cpu, "overloaded", False)),
                "warning": tot > 85.0,
            }
    except Exception:
        pass

    return {
        "passed": len(diffs) == 0,
        "checks_total": checks_total,
        "checks_passed": checks_passed,
        "mismatch_count": len(diffs),
        "active_scene": scene,
        "diffs": diffs,
        "cpu": cpu_info,
    }


def _apply_spec(qc, spec: dict[str, Any], clear: bool = True) -> None:
    if clear:
        qc.clear_grid()
        time.sleep(0.35)

    for ch in spec.get("chains", []):
        row = int(ch.get("row", 0))
        if ch.get("in_port") is not None or ch.get("out_port") is not None:
            qc.set_routing(row, ch.get("in_port"), ch.get("out_port"))
            time.sleep(0.06)
        sp = ch.get("splitter")
        if sp:
            qc.set_split_points(row, int(sp.get("split_col", -1)), int(sp.get("mix_col", -1)))
            time.sleep(0.06)
        for blk in ch.get("blocks", []):
            col = int(blk["col"])
            h = int(blk["hash"])
            qc.add_block(h, row=row, column=col)
            time.sleep(0.07)
            for pidx_raw, disp in (blk.get("params") or {}).items():
                pidx = int(pidx_raw)
                if isinstance(disp, str):
                    qc.set_param_typed(row, col, pidx, [[None, None, disp]])
                else:
                    nv = catalog.to_norm(h, pidx, float(disp))
                    qc.set_param(row, col, pidx, nv)
                time.sleep(0.035)
            if "bypassed" in blk:
                qc.set_block_bypass(row, col, bypassed=bool(blk["bypassed"]))
                time.sleep(0.035)

    if spec.get("tempo"):
        try:
            qc.set_preset_meta(tempo=int(spec["tempo"]))
            time.sleep(0.04)
        except Exception:
            pass

    time.sleep(0.45)


def _retry_diffs(qc, spec: dict[str, Any], diffs: list[dict[str, Any]]) -> int:
    """Retry only the items that failed read-back verification. Returns retry count."""
    retried = 0
    for d in diffs:
        kind = d.get("kind")
        if kind == "routing_in":
            qc.set_routing(d["row"], in_portid=d["expected"])
            retried += 1
        elif kind == "routing_out":
            qc.set_routing(d["row"], out_portid=d["expected"])
            retried += 1
        elif kind == "splitter":
            qc.set_split_points(d["row"], d["expected"][0], d["expected"][1])
            retried += 1
        elif kind == "block_mismatch":
            if d.get("actual_hash"):
                qc.delete_block(row=d["row"], column=d["col"])
                time.sleep(0.06)
            qc.add_block(d["expected_hash"], row=d["row"], column=d["col"])
            time.sleep(0.08)
            # Re-apply params for that block from spec
            for ch in spec.get("chains", []):
                if int(ch.get("row", 0)) == d["row"]:
                    for blk in ch.get("blocks", []):
                        if int(blk["col"]) == d["col"] and int(blk["hash"]) == d["expected_hash"]:
                            for pidx_raw, disp in (blk.get("params") or {}).items():
                                pidx = int(pidx_raw)
                                nv = catalog.to_norm(d["expected_hash"], pidx, float(disp))
                                qc.set_param(d["row"], d["col"], pidx, nv)
                                time.sleep(0.04)
            retried += 1
        elif kind == "param_mismatch":
            h = d["hash"]
            pidx = d["param_index"]
            if "expected_display" in d:
                nv = catalog.to_norm(h, pidx, float(d["expected_display"]))
                qc.set_param(d["row"], d["col"], pidx, nv)
            elif "expected" in d and isinstance(d["expected"], str):
                qc.set_param_typed(d["row"], d["col"], pidx, [[None, None, d["expected"]]])
            retried += 1
        elif kind == "bypass_mismatch":
            qc.set_block_bypass(d["row"], d["col"], bypassed=bool(d["expected_bypassed"]))
            retried += 1
        time.sleep(0.05)

    if retried:
        time.sleep(0.4)
    return retried


def build_and_verify(
    qc,
    spec: dict[str, Any],
    clear: bool = True,
    auto_retry: bool = True,
    norm_tol: float = 0.025,
) -> dict[str, Any]:
    """Build a preset over USB-HID, verify by read-back, and auto-retry any drift."""
    _apply_spec(qc, spec, clear=clear)
    ver = verify_preset_state(qc, spec, norm_tol=norm_tol, strict_extra_blocks=clear)

    retries = 0
    if auto_retry and not ver["passed"]:
        retries = _retry_diffs(qc, spec, ver["diffs"])
        if retries > 0:
            ver = verify_preset_state(qc, spec, norm_tol=norm_tol, strict_extra_blocks=clear)

    return {
        "passed": ver["passed"],
        "retries_performed": retries,
        "verification": ver,
    }


def snapshot_current_position(qc) -> dict[str, Any]:
    """Record the currently loaded setlist folder & slot so it can be restored later."""
    pos = qc.get_setlist_position()
    if not pos:
        return {}
    if isinstance(pos, dict):
        return {
            "folder_key": pos.get("folder_key", ""),
            "position": int(pos.get("position", 0)),
            "is_factory": bool(pos.get("is_factory", False)),
            "scene": _active_scene(qc),
        }
    return {
        "folder_key": getattr(pos, "folder_key", ""),
        "position": int(getattr(pos, "position", 0)),
        "is_factory": bool(getattr(pos, "is_factory", False)),
        "scene": _active_scene(qc),
    }


def restore_position_snapshot(qc, snap: dict[str, Any]) -> bool:
    """Recall the previously snapshotted preset slot & scene."""
    if not snap or not snap.get("folder_key"):
        return False
    qc.recall(
        folder_key=snap["folder_key"],
        position=int(snap["position"]),
        is_factory=bool(snap.get("is_factory", False)),
    )
    time.sleep(0.5)
    if "scene" in snap:
        try:
            qc.set_scene(int(snap["scene"]))
        except Exception:
            pass
    return True
