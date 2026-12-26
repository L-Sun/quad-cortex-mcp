# quad-cortex-mcp

Protocol-level MCP server for **Neural DSP Quad Cortex** (CorOS 4.0, 4.1 & 4.2) — zero GUI automation.

Speaks the Quad Cortex **USB-HID / Protobuf** protocol directly (or via a macOS HID bridge alongside Cortex Control) and uses **USB Audio 5/6 Reamp** for closed-loop loudness leveling and acoustic tone verification.

## Core Capabilities

1. **Pure Protocol Control (USB-HID / Protobuf)**
   - Read and write presets, 4×8 signal grid, splitters/mixers, lane routing, per-scene parameters & bypasses, stomp/expression assignments, I/O settings, Global EQ, device presets (CorOS 4.1+), MIDI settings / Relative CC / Grid MIDI / Preset MIDI Out / Main Menu / DSP telemetry (CorOS 4.2+), and the on-device directory (651 built-in models + user Captures & IRs).
   - **Direct mode** (exclusive USB-HID on macOS & Windows; close Cortex Control first) and **Bridge mode** (macOS DYLD HID interposer in `interceptor/` or shared HID handle on Windows so Cortex Control stays live-synced).

2. **Protocol-Level Read-Back Verification (`verify.py`)**
   - `verify_preset_state(spec)`: reads back the live `BinaryPreset` over USB-HID and diffs chains, routing, splitters, blocks, taper-aware parameter values, bypasses, and CPU load against `spec`.
   - `build_and_verify_preset(spec, clear=True, auto_retry=True, run_audio_check=False)`: builds a chain, verifies every block/param on hardware, retries dropped writes automatically, and optionally runs USB Reamp verification.

3. **Closed-Loop USB 5/6 Reamp Loudness & Acoustic Tone Verification (`tone_analyzer.py`, `reamp_verify.py`, `autolevel.py`)**
   - `reamp_and_analyze`: temporarily routes preset input/output to USB 5/6 (`in_portid=12`, `out_portid=14`, always restored in `finally`), feeds a deterministic Karplus-Strong guitar DI probe (or custom WAV) on host USB Out 5/6 (Out 1–4 are hard-blocked to protect monitors), records wet DSP output on USB In 5/6, and extracts a volume-invariant `ToneProfile` (7-band EQ, spectral centroid/rolloff/brightness, gain stage & dynamics, reverb/delay estimation, stereo width, LUFS & true peak).
   - `analyze_reference_audio` & `reamp_and_compare`: compares live wet output against a reference track/clip (WAV/FLAC/MP3/M4A/OGG) or target profile, returning a 0–100 match score, band-by-band EQ diff (dB), and prioritized parameter hints.
   - `measure_loudness`, `level_preset`, `level_scenes`, `level_setlist`: BS.1770 LUFS / perceived loudness leveling across presets and scenes.

4. **Song-to-Rig Blueprints (`rig_planner.py`)**
   - `suggest_rig_archetypes(query)` / `get_rig_archetype(key)`: `ModelRepo.xml`-verified signal chain blueprints (`clean_fender`, `edge_of_breakup_vox`, `blues_lead`, `classic_rock_crunch`, `jrock_anime`, `80s_lead_gilmour`, `modern_high_gain`, `ambient_shoegaze`) with target `ToneProfile` anchors.

## MCP Tools (67)

| Category | Tools |
| --- | --- |
| Connection & Telemetry | `connect`, `disconnect`, `device_info`, `cpu_load`, `output_meter`, `set_master_volume`, `get_tempo` |
| Presets, Scenes & Modes | `get_current_preset`, `recall_preset`, `switch_preset`, `current_preset_position`, `switch_scene`, `get_mode`, `switch_mode`, `set_mode_cycle` |
| Signal Chain & Persistence | `build_preset`, `clear_grid`, `add_block`, `remove_block`, `add_capture`, `add_ir`, `add_split`, `set_lane_routing`, `set_lane_output`, `set_mixer`, `set_parameter`, `set_parameter_scenes`, `set_block_bypass`, `assign_expression`, `assign_stomp`, `unassign_stomp`, `set_preset_meta`, `list_empty_slots`, `save_preset`, `save_preset_as` |
| Catalog, Device Presets & Global Settings | `find_devices`, `directory_summary`, `search_directory`, `list_favorites`, `list_device_presets`, `load_device_preset`, `save_device_preset`, `delete_device_preset`, `list_settings_presets`, `load_settings_preset`, `set_global_eq`, `get_io_settings`, `set_io_port` |
| Sampling & Auto-Leveling | `audio_devices`, `sample_arm`, `sample_status`, `sample_stop`, `sample_discard`, `measure_loudness`, `measure_preset`, `compare_presets`, `suggest_levels`, `level_preset`, `level_scenes`, `level_setlist` |
| Verification, Tone Analysis & Blueprints | `verify_preset_state`, `build_and_verify_preset`, `reamp_and_analyze`, `analyze_reference_audio`, `reamp_and_compare`, `suggest_rig_archetypes`, `get_rig_archetype` |

## Setup & MCP Registration

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

Register with any stdio MCP client (Claude Code, Codex, Cursor, Antigravity):

```json
{
  "mcpServers": {
    "quad-cortex": {
      "command": "/ABSOLUTE/PATH/TO/quad-cortex-mcp/.venv/bin/quad-cortex-mcp"
    }
  }
}
```

### Running Alongside Cortex Control (macOS Bridge Mode)

```bash
interceptor/build.sh
interceptor/run-bridge.sh &
```

## Testing

```bash
# Offline unit tests (no hardware required)
.venv/bin/pytest

# Live hardware end-to-end test (requires connected Quad Cortex, Cortex Control closed)
.venv/bin/python tests/hardware_e2e.py
```

## Disclaimer & Credits

This is an **unofficial**, community reverse-engineering project not affiliated with or endorsed by Neural DSP Technologies Oy. It communicates with hardware over an undocumented protocol — use at your own risk.

Protocol framing, CorOS 4.0–4.2 protobuf descriptors, `ModelRepo.xml` catalog tapers, HID backends, and USB Audio 5/6 reamp patterns are adapted from [lexasoft123/qc-mcp](https://github.com/lexasoft123/qc-mcp) (MIT), with reference to [stokes-audio/pyquadcortex](https://github.com/stokes-audio/pyquadcortex).
