"""Offline unit tests for protocol verification, acoustic tone analysis, and rig planning."""
from __future__ import annotations

import numpy as np
import pytest

from qc_mcp import catalog, preset as PMOD, rig_planner, tone_analyzer, verify


def test_all_rig_archetypes_valid_in_catalog():
    errors = rig_planner.validate_archetypes()
    assert errors == [], f"Invalid archetype entries: {errors}"
    assert len(rig_planner.list_archetypes()) >= 8
    jrock = rig_planner.list_archetypes("bocchi")
    assert any(a["key"] == "jrock_anime" for a in jrock)


def test_probe_di_and_tone_analysis():
    probe = tone_analyzer.render_probe_di(rate=48000, peak_dbfs=-6.0)
    assert probe.dtype == np.float32
    assert len(probe) == int(5.5 * 48000)

    clean = tone_analyzer.analyze_tone(probe, rate=48000, is_probe=True, source="dry_probe")
    assert not clean["silent"]
    assert clean["dynamics"]["gain_stage"] in ("clean", "edge_of_breakup")
    assert clean["time_fx"]["reverb_tail_db"] < -35.0
    assert clean["stereo"]["width"] == 0.0

    # Simulate heavy distortion (hard clipping) + stereo delay @ 350ms + reverb tail
    dist = np.tanh(probe * 14.0) * 0.4
    delay_samples = int(0.350 * 48000)
    wet_l = dist.copy()
    wet_r = dist.copy()
    wet_l[delay_samples:] += 0.45 * dist[:-delay_samples]
    wet_r[delay_samples + 1200:] += 0.40 * dist[:-(delay_samples + 1200)]
    stereo_wet = np.stack([wet_l, wet_r], axis=1)

    prof_wet = tone_analyzer.analyze_tone(stereo_wet, rate=48000, is_probe=True, source="sim_wet")
    assert not prof_wet["silent"]
    assert prof_wet["dynamics"]["crest_factor_db"] < clean["dynamics"]["crest_factor_db"]
    assert prof_wet["time_fx"]["delay_ms"] is not None
    assert abs(prof_wet["time_fx"]["delay_ms"] - 350.0) <= 30.0
    assert prof_wet["stereo"]["width"] > 0.05

    # Self-comparison should score ~100
    self_cmp = tone_analyzer.compare_tone(prof_wet, prof_wet)
    assert self_cmp["overall_score"] >= 98.0
    assert self_cmp["verdict"] == "excellent_match"

    # Cross-comparison (clean vs distorted+delayed) should detect differences and suggest tweaks
    diff_cmp = tone_analyzer.compare_tone(clean, prof_wet)
    assert diff_cmp["overall_score"] < 80.0
    assert len(diff_cmp["adjustments"]) >= 1


class _FakeQC:
    """In-memory mock QuadCortex for offline verification tests."""

    def __init__(self, bp):
        self._bp = bp

    def get_current_preset(self):
        return self._bp

    def get_scene(self):
        return 0

    def get_cpu_load(self, timeout=1.5):
        return None


def test_verify_preset_state_pass_and_diff():
    # Build a BinaryPreset matching a simple chain: Green 808 (5) at col 1, Brit 2203 (1001) at col 2
    spec = {
        "chains": [{
            "row": 0, "in_port": 1, "out_port": 19,
            "blocks": [
                {"col": 1, "hash": 5, "params": {"0": 4.0, "1": 6.0}},
                {"col": 2, "hash": 1001, "params": {"0": 6.0}},
            ],
        }],
    }
    models = []
    for c in range(8):
        if c == 1:
            models.append({
                "hash": 5, "column": 0,
                "params": [
                    {"index": 0, "values": [[catalog.to_norm(5, 0, 4.0), None, None]]},
                    {"index": 1, "values": [[catalog.to_norm(5, 1, 6.0), None, None]]},
                    {"index": 2, "values": [[0.5, None, None]]},
                ],
            })
        elif c == 2:
            models.append({
                "hash": 1001, "column": 0,
                "params": [
                    {"index": 0, "values": [[catalog.to_norm(1001, 0, 6.0), None, None]]},
                ],
            })
        else:
            models.append({"hash": 0, "column": 0, "params": []})

    bp = PMOD.build({"chains": [{"row": 0, "in_portid": 1, "out_portid": 19, "models": models}]})
    qc = _FakeQC(bp)

    res_ok = verify.verify_preset_state(qc, spec, strict_extra_blocks=True)
    assert res_ok["passed"] is True
    assert res_ok["mismatch_count"] == 0

    # Now mutate spec to expect a different param value -> should report exact diff
    bad_spec = {
        "chains": [{
            "row": 0, "in_port": 1, "out_port": 19,
            "blocks": [
                {"col": 1, "hash": 5, "params": {"0": 8.5}},
                {"col": 2, "hash": 1001, "params": {"0": 6.0}},
            ],
        }],
    }
    res_bad = verify.verify_preset_state(qc, bad_spec)
    assert res_bad["passed"] is False
    assert res_bad["mismatch_count"] == 1
    assert res_bad["diffs"][0]["kind"] == "param_mismatch"
    assert res_bad["diffs"][0]["param_name"] == "OVERDRIVE"
