"""Curated, catalog-verified Quad Cortex rig archetypes & song-to-rig blueprints.

Every device hash and parameter index here is validated against ModelRepo.xml.
Each archetype provides:
  - description & iconic song/artist references
  - ready-to-build `spec` for `build_and_verify_preset`
  - `target_profile` acoustic anchor for `reamp_and_compare`
"""
from __future__ import annotations

from typing import Any

from . import catalog

ARCHETYPES: dict[str, dict[str, Any]] = {
    "clean_fender": {
        "title": "Fender Blackface Clean",
        "tags": ["clean", "fender", "john mayer", "neo-soul", "funk", "ballad", "pop", "twin", "deluxe"],
        "description": "Glassy, scooped-mid American clean with subtle compression and warm spring reverb (John Mayer / funk / clean pop).",
        "spec": {
            "name": "Clean Blackface",
            "tempo": 100,
            "chains": [{
                "row": 0, "in_port": 1, "out_port": 19,
                "blocks": [
                    {"col": 0, "hash": 5011, "params": {"0": 3.5, "1": 5.5, "2": 5.5, "4": 65.0}},  # Jewel Comp
                    {"col": 2, "hash": 1083, "params": {"0": 4.2, "1": 1.0, "2": 5.2, "3": 4.5, "4": 6.2, "5": 0.0}},  # US TWN Normal
                    {"col": 3, "hash": 12022},  # 212 US TWN C12Q 00s (M)
                    {"col": 5, "hash": 8001, "params": {"0": 26.0, "1": 35.0, "2": 60.0, "3": 25.0}},  # Spring (ST)
                ],
            }],
        },
        "target_profile": {
            "eq_bands_db": {"sub": -14.0, "bass": 2.0, "low_mid": 1.5, "mid": -1.5, "high_mid": -2.0, "presence": -4.0, "air": -16.0},
            "dynamics": {"crest_factor_db": 16.0, "harmonic_ratio_db": -8.0, "gain_stage": "clean"},
            "time_fx": {"reverb_tail_db": -24.0, "delay_ms": None},
            "stereo": {"width": 0.25},
        },
    },
    "edge_of_breakup_vox": {
        "title": "Vox AC30 Chime & Tape Echo",
        "tags": ["vox", "ac30", "britpop", "indie", "chime", "the shadows", "u2", "edge of breakup", "clean"],
        "description": "Chimey British Class-A edge-of-breakup with warm tape echo and spring reverb (The Shadows / Britpop / U2).",
        "spec": {
            "name": "Vox Chime Echo",
            "tempo": 120,
            "chains": [{
                "row": 0, "in_port": 1, "out_port": 19,
                "blocks": [
                    {"col": 0, "hash": 5011, "params": {"0": 3.0, "1": 5.0, "2": 5.0, "4": 60.0}},  # Jewel Comp
                    {"col": 2, "hash": 1011, "params": {"0": 4.8, "1": 0.0, "2": 4.8, "3": 6.0, "4": 4.2, "5": 0.0}},  # UK C30 TopBoost
                    {"col": 3, "hash": 12024},  # 212 UK C30 65 (M)
                    {"col": 5, "hash": 6004, "params": {"1": 28.0, "2": 32.0, "8": 280.0}},  # Tape Delay (ST)
                    {"col": 6, "hash": 8001, "params": {"0": 22.0, "1": 40.0, "2": 55.0}},  # Spring (ST)
                ],
            }],
        },
        "target_profile": {
            "eq_bands_db": {"sub": -16.0, "bass": 0.5, "low_mid": 1.0, "mid": 0.5, "high_mid": 0.0, "presence": -1.5, "air": -14.0},
            "dynamics": {"crest_factor_db": 13.0, "harmonic_ratio_db": -3.5, "gain_stage": "edge_of_breakup"},
            "time_fx": {"reverb_tail_db": -22.0, "delay_ms": 280.0},
            "stereo": {"width": 0.35},
        },
    },
    "blues_lead": {
        "title": "TS808 + Blackface Blues Lead",
        "tags": ["blues", "srv", "john mayer", "slow dancing", "ts808", "overdrive", "lead", "texas"],
        "description": "Mid-pushed Tube Screamer driving a Blackface Deluxe Reverb with lush plate reverb (SRV / John Mayer Slow Dancing).",
        "spec": {
            "name": "Blues TS Lead",
            "tempo": 74,
            "chains": [{
                "row": 0, "in_port": 1, "out_port": 19,
                "blocks": [
                    {"col": 1, "hash": 5, "params": {"0": 3.5, "1": 5.8, "2": 6.8}},  # Green 808
                    {"col": 2, "hash": 1094, "params": {"0": 5.5, "1": 5.0, "2": 5.8, "3": 0.0}},  # US DLX Normal
                    {"col": 3, "hash": 12017},  # 112 US DLX Black C12K 00s (M)
                    {"col": 5, "hash": 8013, "params": {"0": 28.0, "1": 42.0}},  # Plate
                ],
            }],
        },
        "target_profile": {
            "eq_bands_db": {"sub": -16.0, "bass": 0.5, "low_mid": 2.0, "mid": 2.0, "high_mid": -1.0, "presence": -5.0, "air": -18.0},
            "dynamics": {"crest_factor_db": 11.5, "harmonic_ratio_db": -2.0, "gain_stage": "edge_of_breakup"},
            "time_fx": {"reverb_tail_db": -21.0, "delay_ms": None},
            "stereo": {"width": 0.25},
        },
    },
    "classic_rock_crunch": {
        "title": "Marshall JCM800 Classic Rock Crunch",
        "tags": ["rock", "classic rock", "acdc", "marshall", "jcm800", "plexi", "crunch", "guns n roses", "led zeppelin"],
        "description": "Punchy British crunch with tight low end, singing upper mids, and subtle room ambience (AC/DC / Guns N' Roses / Classic Rock).",
        "spec": {
            "name": "Brit 2203 Crunch",
            "tempo": 120,
            "chains": [{
                "row": 0, "in_port": 1, "out_port": 19,
                "blocks": [
                    {"col": 1, "hash": 1, "params": {"0": 2.2, "1": 5.5, "2": 6.5}},  # Myth Drive (Klon boost)
                    {"col": 2, "hash": 1001, "params": {"0": 6.0, "1": 5.2, "2": 6.5, "3": 6.0, "4": 5.5, "5": 5.5, "6": 0.0}},  # Brit 2203
                    {"col": 3, "hash": 12005},  # 412 Brit 60B GB 90s (M)
                    {"col": 5, "hash": 8000, "params": {"0": 0.8, "4": 18.0}},  # Room
                ],
            }],
        },
        "target_profile": {
            "eq_bands_db": {"sub": -18.0, "bass": 0.0, "low_mid": 1.5, "mid": 2.5, "high_mid": 1.5, "presence": -1.5, "air": -15.0},
            "dynamics": {"crest_factor_db": 10.0, "harmonic_ratio_db": 0.5, "gain_stage": "crunch"},
            "time_fx": {"reverb_tail_db": -28.0, "delay_ms": None},
            "stereo": {"width": 0.15},
        },
    },
    "jrock_anime": {
        "title": "J-Rock / Kessoku Band Punchy Drive",
        "tags": ["jrock", "j-rock", "anime", "bocchi", "kessoku", "结束乐队", "転がる岩", "blues driver", "telecaster", "les paul"],
        "description": "Crisp, articulate Japanese rock crunch with Blues Driver push into JCM800/4x12 Greenback, tight delay and room reverb (Bocchi the Rock / Asian Kung-Fu Generation).",
        "spec": {
            "name": "J-Rock Punch",
            "tempo": 135,
            "chains": [{
                "row": 0, "in_port": 1, "out_port": 19,
                "blocks": [
                    {"col": 0, "hash": 16001, "params": {"0": 25.0}},  # Adaptive Gate
                    {"col": 1, "hash": 18, "params": {"0": 4.0, "1": 6.0, "2": 6.2}},  # Chief BD2 (BOSS BD-2)
                    {"col": 2, "hash": 1001, "params": {"0": 5.2, "1": 4.8, "2": 6.2, "3": 6.5, "4": 5.5, "5": 6.0, "6": 0.0}},  # Brit 2203
                    {"col": 3, "hash": 12005},  # 412 Brit 60B GB 90s (M)
                    {"col": 5, "hash": 6011, "params": {"0": 14.0, "1": 22.0, "7": 330.0}},  # Digital Delay (ST)
                    {"col": 6, "hash": 8000, "params": {"0": 0.9, "4": 16.0}},  # Room
                ],
            }],
        },
        "target_profile": {
            "eq_bands_db": {"sub": -18.0, "bass": -0.5, "low_mid": 1.0, "mid": 2.0, "high_mid": 2.0, "presence": -0.5, "air": -14.0},
            "dynamics": {"crest_factor_db": 9.8, "harmonic_ratio_db": 1.0, "gain_stage": "crunch"},
            "time_fx": {"reverb_tail_db": -26.0, "delay_ms": 330.0},
            "stereo": {"width": 0.2},
        },
    },
    "80s_lead_gilmour": {
        "title": "Gilmour / Soaring Fuzz-Lead Stereo",
        "tags": ["pink floyd", "gilmour", "comfortably numb", "fuzz", "big muff", "solo", "lead", "80s", "stereo delay"],
        "description": "Thick singing Muff sustain into high-headroom clean amp with wide stereo digital delay and concert hall reverb (Pink Floyd - Comfortably Numb).",
        "spec": {
            "name": "Gilmour Lead",
            "tempo": 126,
            "chains": [{
                "row": 0, "in_port": 1, "out_port": 19,
                "blocks": [
                    {"col": 0, "hash": 5011, "params": {"0": 4.5, "1": 5.0, "2": 6.0, "4": 70.0}},  # Jewel Comp
                    {"col": 1, "hash": 15, "params": {"0": 6.8, "1": 5.5, "2": 6.0}},  # Fuzz Pi (Big Muff)
                    {"col": 2, "hash": 1083, "params": {"0": 4.0, "1": 0.0, "2": 5.5, "3": 6.0, "4": 5.5, "5": 0.0}},  # US TWN Normal
                    {"col": 3, "hash": 12005},  # 412 Brit 60B GB 90s (M)
                    {"col": 5, "hash": 6011, "params": {"0": 32.0, "1": 38.0, "7": 440.0}},  # Digital Delay (ST)
                    {"col": 6, "hash": 8003, "params": {"0": 3.2, "4": 30.0}},  # Hall
                ],
            }],
        },
        "target_profile": {
            "eq_bands_db": {"sub": -16.0, "bass": 1.0, "low_mid": 2.0, "mid": 1.5, "high_mid": 0.5, "presence": -2.5, "air": -15.0},
            "dynamics": {"crest_factor_db": 8.0, "harmonic_ratio_db": 2.0, "gain_stage": "high_gain"},
            "time_fx": {"reverb_tail_db": -16.0, "delay_ms": 440.0},
            "stereo": {"width": 0.45},
        },
    },
    "modern_high_gain": {
        "title": "Modern High-Gain Metal (5150 + V30)",
        "tags": ["metal", "high gain", "metallica", "periphery", "5150", "djent", "heavy", "chug", "rectifier"],
        "description": "Tight noise-gated TS808 boost into EVH 5150 III Red and Mesa 4x12 V30 cab for aggressive palm-muted metal.",
        "spec": {
            "name": "5150 High Gain",
            "tempo": 140,
            "chains": [{
                "row": 0, "in_port": 1, "out_port": 19,
                "blocks": [
                    {"col": 0, "hash": 16001, "params": {"0": 55.0}},  # Adaptive Gate
                    {"col": 1, "hash": 5, "params": {"0": 0.5, "1": 6.5, "2": 8.5}},  # Green 808 (clean boost)
                    {"col": 2, "hash": 1017, "params": {"0": 6.2, "1": 5.5, "2": 5.2, "3": 6.2, "4": 5.0, "5": 6.0, "6": 5.5, "7": 0.0}},  # EV101IIIS Red
                    {"col": 3, "hash": 12001},  # 412 CA Stand OS S V30 90s (M)
                    {"col": 5, "hash": 8000, "params": {"0": 0.5, "4": 10.0}},  # Tight Room
                ],
            }],
        },
        "target_profile": {
            "eq_bands_db": {"sub": -16.0, "bass": 1.0, "low_mid": 0.5, "mid": 0.0, "high_mid": 2.0, "presence": 0.5, "air": -12.0},
            "dynamics": {"crest_factor_db": 7.5, "harmonic_ratio_db": 3.5, "gain_stage": "high_gain"},
            "time_fx": {"reverb_tail_db": -34.0, "delay_ms": None},
            "stereo": {"width": 0.1},
        },
    },
    "ambient_shoegaze": {
        "title": "Lush Stereo Ambient / Shoegaze",
        "tags": ["ambient", "shoegaze", "post-rock", "dream pop", "chorus", "reverb", "shimmer", "wide", "stereo"],
        "description": "Wide stereo chorus, dotted-eighth digital delay, and Nordic Concert Hall reverb over a sparkling Twin clean.",
        "spec": {
            "name": "Ambient Stereo",
            "tempo": 110,
            "chains": [{
                "row": 0, "in_port": 1, "out_port": 19,
                "blocks": [
                    {"col": 0, "hash": 5011, "params": {"0": 4.5, "1": 5.0, "2": 5.5, "4": 70.0}},  # Jewel Comp
                    {"col": 1, "hash": 1083, "params": {"0": 4.0, "1": 1.0, "2": 5.0, "3": 4.8, "4": 6.0, "5": 0.0}},  # US TWN Normal
                    {"col": 2, "hash": 12022},  # 212 US TWN C12Q 00s (M)
                    {"col": 4, "hash": 7022, "params": {"0": 45.0, "1": 35.0, "4": 55.0}},  # Dream Chorus (ST)
                    {"col": 5, "hash": 6011, "params": {"0": 38.0, "1": 48.0, "4": 1.0, "7": 410.0}},  # Digital Delay (ST) Ping-Pong
                    {"col": 6, "hash": 8028, "params": {"0": 45.0, "1": 6.5, "3": 75.0}},  # Nordic Concert Hall (ST)
                ],
            }],
        },
        "target_profile": {
            "eq_bands_db": {"sub": -14.0, "bass": 1.0, "low_mid": 1.0, "mid": -1.0, "high_mid": -1.0, "presence": -2.0, "air": -10.0},
            "dynamics": {"crest_factor_db": 13.5, "harmonic_ratio_db": -6.0, "gain_stage": "clean"},
            "time_fx": {"reverb_tail_db": -10.0, "delay_ms": 410.0},
            "stereo": {"width": 0.65},
        },
    },
}


def validate_archetypes() -> list[str]:
    """Verify every device hash and param index in ARCHETYPES exists in ModelRepo.xml."""
    errors: list[str] = []
    for key, arch in ARCHETYPES.items():
        for ch in arch["spec"].get("chains", []):
            for blk in ch.get("blocks", []):
                h = int(blk["hash"])
                m = catalog.lookup(h)
                if not m:
                    errors.append(f"{key}: unknown device hash {h}")
                    continue
                for pidx_s in (blk.get("params") or {}):
                    pidx = int(pidx_s)
                    if pidx < 0 or pidx >= len(m["params"]):
                        errors.append(f"{key}: hash {h} ({m['name']}) has no param index {pidx}")
    return errors


def _model_name(h: int) -> str:
    m = catalog.lookup(h)
    return m["name"] if m else f"#{h}"


def list_archetypes(query: str = "") -> list[dict[str, Any]]:
    """Search curated rig archetypes by style, artist, song, or keyword."""
    q = (query or "").strip().lower()
    out = []
    for key, arch in ARCHETYPES.items():
        hay = " ".join([key, arch["title"], arch["description"], *arch["tags"]]).lower()
        if not q or any(tok in hay for tok in q.split()):
            blocks = []
            for ch in arch["spec"]["chains"]:
                for b in ch["blocks"]:
                    blocks.append(f"{_model_name(b['hash'])}({b['hash']})")
            out.append({
                "key": key,
                "title": arch["title"],
                "description": arch["description"],
                "tags": arch["tags"],
                "signal_chain": " -> ".join(blocks),
            })
    return out


def get_archetype(key: str) -> dict[str, Any]:
    """Return full spec + target_profile for a named archetype."""
    if key not in ARCHETYPES:
        raise KeyError(f"Unknown archetype {key!r}. Available: {', '.join(sorted(ARCHETYPES))}")
    return ARCHETYPES[key]
