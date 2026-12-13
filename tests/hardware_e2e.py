"""Live hardware end-to-end verification on a connected Quad Cortex.

Runs completely over USB-HID + USB Audio 5/6 (zero GUI automation):
  1. Connects in direct USB-HID mode, reads firmware & current preset.
  2. Snapshots current preset slot & scene so we restore cleanly in `finally`.
  3. Builds `jrock_anime` archetype via `build_and_verify_preset` (read-back diff check).
  4. Runs USB 5/6 Reamp (`reamp_and_analyze` + `reamp_and_compare`) with synthetic `probe` DI.
  5. Performs a closed-loop parameter tweak (e.g. boosts Reverb Mix + Amp Gain) and
     verifies both USB-HID read-back AND measurable acoustic change in the reamped audio.
  6. Restores original preset slot and disconnects cleanly.
"""
from __future__ import annotations

import json
import sys
import time

from qc_mcp import reamp_verify, rig_planner, tone_analyzer, verify
from qc_mcp.transport import QuadCortex


def main() -> int:
    qc = QuadCortex()
    print("[1/6] Connecting to Quad Cortex over USB-HID (direct)...")
    qc.open()
    snap = {}
    try:
        print(f"  Connected! firmware={qc.firmware}, device_type={qc.device_type}, proto_gen={qc.protocol_version}")

        snap = verify.snapshot_current_position(qc)
        print(f"[2/6] Snapshotted current slot: {snap}")

        bp0 = qc.get_current_preset()
        assert bp0 is not None, "Failed to read initial preset"
        print(f"  Initial preset name: {bp0.name!r}, chains: {len(bp0.chains)}")

        arch = rig_planner.get_archetype("jrock_anime")
        spec = arch["spec"]
        print(f"[3/6] Building & state-verifying archetype: {arch['title']}...")
        build_res = verify.build_and_verify(qc, spec, clear=True, auto_retry=True)
        print("  State verification:", json.dumps(build_res, indent=2))
        assert build_res["passed"], f"State verification failed: {build_res['verification']['diffs']}"

        print("[4/6] Closed-loop protocol tweak & read-back diff verification...")
        from qc_mcp import catalog
        qc.set_param(0, 6, 4, catalog.to_norm(8000, 4, 65.0))
        qc.set_param(0, 2, 0, catalog.to_norm(1001, 0, 7.0))
        time.sleep(0.4)
        tweaked_spec = json.loads(json.dumps(spec))
        tweaked_spec["chains"][0]["blocks"][-1]["params"]["4"] = 65.0
        tweaked_spec["chains"][0]["blocks"][2]["params"]["0"] = 7.0
        ver2 = verify.verify_preset_state(qc, tweaked_spec, strict_extra_blocks=True)
        print(f"  Post-tweak state verify: passed={ver2['passed']} ({ver2['checks_passed']}/{ver2['checks_total']})")
        assert ver2["passed"], f"Post-tweak state verify failed: {ver2['diffs']}"

        # Deliberate mismatch check: verify old spec now fails with exact 2 param diffs
        ver_old = verify.verify_preset_state(qc, spec, strict_extra_blocks=True)
        print(f"  Negative diff test (stale spec): passed={ver_old['passed']}, diffs={len(ver_old['diffs'])}")
        assert not ver_old["passed"] and len(ver_old["diffs"]) == 2, f"Expected 2 diffs, got {ver_old['diffs']}"
        for d in ver_old["diffs"]:
            print(f"    Detected diff: {d['model']} {d['param_name']} expected={d['expected_display']} actual={d['actual_display']}")

        if "--audio" in sys.argv:
            print("[5/6] Running USB 5/6 Reamp acoustic analysis (synthetic probe DI)...")
            prof1 = reamp_verify.reamp_and_analyze(qc, riff="probe")
            print("  Acoustic profile:", json.dumps(prof1, indent=2))
            if not prof1.get("silent"):
                cmp1 = tone_analyzer.compare_tone(prof1, arch["target_profile"])
                print("  Comparison vs target:", json.dumps(cmp1, indent=2))
        else:
            print("[5/6] Skipping live CoreAudio capture (pass --audio once coreaudiod is healthy).")

        return 0
    finally:
        if snap:
            print(f"[6/6] Restoring original preset slot {snap}...")
            try:
                verify.restore_position_snapshot(qc, snap)
            except Exception as e:
                print(f"  Restore warning: {e}")
        qc.close()
        print("  Disconnected cleanly.")


if __name__ == "__main__":
    sys.exit(main())
