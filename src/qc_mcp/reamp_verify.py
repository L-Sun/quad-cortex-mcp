"""Closed-loop USB Reamp & acoustic tone verification for Quad Cortex.

Safely routes a preset's input to USB 5/6 (in_portid=12) and output to USB 5/6
(out_portid=14), plays a deterministic synthetic DI probe (or user DI WAV) over
host USB Out 5/6, records the real Quad Cortex DSP wet output on host USB In 5/6,
always restores original lane routing in a `finally` block, and runs acoustic
tone fingerprinting + optional reference comparison.

Never plays on host outputs 1-4 (monitors) — enforced by audio_io.play_and_record.
"""
from __future__ import annotations

from typing import Any

from . import audio_io
from . import autolevel
from . import riffs
from . import tone_analyzer


def _load_stimulus(riff: str = "probe", di_path: str = ""):
    """Return (float32 samples, rate, is_probe, label)."""
    if di_path:
        data, rate = tone_analyzer.load_audio_any(di_path, target_rate=audio_io.QC_RATE)
        return data, rate, False, di_path
    if riff == "probe":
        return tone_analyzer.render_probe_di(rate=audio_io.QC_RATE), audio_io.QC_RATE, True, "synthetic:probe"
    return riffs.render(riff, rate=audio_io.QC_RATE), audio_io.QC_RATE, False, f"synthetic:{riff}"


def reamp_and_analyze(
    qc,
    riff: str = "probe",
    di_path: str = "",
    row: int | None = None,
    tail_s: float = 1.2,
    save_wav_path: str = "",
) -> dict[str, Any]:
    """Reamp a DI stimulus through the live Quad Cortex preset and analyze its tone."""
    stim, rate, is_probe, label = _load_stimulus(riff=riff, di_path=di_path)

    if row is None:
        in_row, out_row = autolevel.measurement_rows(qc)
    else:
        in_row = out_row = int(row)

    with autolevel.reamp_routing(qc, in_row=in_row, out_row=out_row, restore=True):
        rec, rec_rate = audio_io.play_and_record(
            stim,
            rate=rate,
            out_channels=audio_io.DEFAULT_REAMP_CHANNELS,
            in_channels=audio_io.DEFAULT_MEASURE_CHANNELS,
            tail_s=tail_s,
        )

    saved = None
    if save_wav_path:
        saved = audio_io.save_wav(save_wav_path, rec, rec_rate)

    profile = tone_analyzer.analyze_tone(rec, rate=rec_rate, is_probe=is_probe, source=label)
    profile["reamp_routing"] = {"in_row": in_row, "out_row": out_row}
    if saved:
        profile["saved_wav"] = saved
    return profile


def analyze_reference_audio(
    path: str,
    start_s: float = 0.0,
    duration_s: float | None = 15.0,
) -> dict[str, Any]:
    """Analyze a reference song/stem/clip (WAV/FLAC/MP3/M4A/OGG) into a ToneProfile."""
    data, rate = tone_analyzer.load_audio_any(
        path, target_rate=audio_io.QC_RATE, start_s=start_s, duration_s=duration_s,
    )
    profile = tone_analyzer.analyze_tone(data, rate=rate, is_probe=False, source=path)
    profile["window"] = {"start_s": start_s, "duration_s": duration_s}
    return profile


def reamp_and_compare(
    qc,
    target_audio_path: str = "",
    target_profile: dict[str, Any] | None = None,
    riff: str = "chords",
    di_path: str = "",
    start_s: float = 0.0,
    duration_s: float | None = 15.0,
    row: int | None = None,
    save_wav_path: str = "",
) -> dict[str, Any]:
    """Closed-loop comparison: reamp live QC preset and compare against a reference track or profile."""
    if target_audio_path:
        target = analyze_reference_audio(target_audio_path, start_s=start_s, duration_s=duration_s)
    elif target_profile:
        target = target_profile
    else:
        raise ValueError("Provide either target_audio_path or target_profile")

    actual = reamp_and_analyze(
        qc, riff=riff, di_path=di_path, row=row, save_wav_path=save_wav_path,
    )
    comparison = tone_analyzer.compare_tone(actual, target)
    return {
        "comparison": comparison,
        "actual": actual,
        "target": target,
    }
