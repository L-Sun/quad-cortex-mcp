"""Acoustic tone fingerprinting & reference comparison for Quad Cortex.

Pure numpy/scipy (plus optional ffmpeg for MP3/M4A/OGG decoding). Zero GUI.
Designed for closed-loop tone self-verification:
  1. Render a deterministic diagnostic guitar DI probe (or load a real DI riff).
  2. Reamp it through the live Quad Cortex preset over USB Audio 5/6.
  3. Extract a volume-invariant 7-band EQ profile, spectral shape, gain/dynamics
     signature, reverb/delay tail metrics, and stereo width.
  4. Compare against a reference track (song/stem) or a target tone profile,
     producing a 0-100 match score and actionable Quad Cortex parameter tweaks.
"""
from __future__ import annotations

import math
import os
import shutil
import subprocess
from typing import Any

import numpy as np

from . import loudness

QC_RATE = 48_000

# 7 guitar-centric frequency bands (Hz)
EQ_BANDS: list[tuple[str, float, float]] = [
    ("sub", 20.0, 80.0),
    ("bass", 80.0, 200.0),
    ("low_mid", 200.0, 500.0),
    ("mid", 500.0, 1200.0),
    ("high_mid", 1200.0, 3000.0),
    ("presence", 3000.0, 6000.0),
    ("air", 6000.0, 12000.0),
]

CORE_GUITAR_BANDS = ("bass", "low_mid", "mid", "high_mid", "presence")


def _karplus_strong(freq: float, seconds: float, rate: int, velocity: float,
                    damping: float, seed: int) -> np.ndarray:
    n = max(1, int(round(rate / float(freq))))
    rng = np.random.default_rng(seed)
    buf = rng.uniform(-1.0, 1.0, n).astype(np.float64)
    buf = np.convolve(buf, np.ones(3) / 3.0, mode="same")
    total = int(seconds * rate)
    out = np.empty(total, dtype=np.float64)
    idx = 0
    for i in range(total):
        out[i] = buf[idx]
        buf[idx] = damping * 0.5 * (buf[idx] + buf[(idx + 1) % n])
        idx = (idx + 1) % n
    return out * velocity


def render_probe_di(rate: int = QC_RATE, peak_dbfs: float = -6.0) -> np.ndarray:
    """Render a 5.5-second 3-segment diagnostic guitar DI probe (float32 mono).

    Segment 1 (0.00 - 1.50 s): Sustained A2 (110 Hz) + E3 (164.81 Hz) dyad
                               -> harmonic distortion / sustain / brightness
    Segment 2 (1.70 - 3.50 s): 0.14 s sharp staccato chord + 1.66 s pure silence
                               -> reverb tail ratio, RT60 decay, delay echo ms
    Segment 3 (3.60 - 5.40 s): Broadband strummed open E chord (6 strings)
                               -> 7-band guitar EQ, centroid, crest factor, stereo
    """
    total = int(5.5 * rate)
    buf = np.zeros(total, dtype=np.float64)

    def _add(seg: np.ndarray, start_s: float, fade_out_s: float = 0.015):
        at = int(start_s * rate)
        room = min(len(seg), total - at)
        if room <= 0:
            return
        s = seg[:room].copy()
        nf = min(room, int(fade_out_s * rate))
        if nf > 1:
            s[-nf:] *= np.linspace(1.0, 0.0, nf)
        buf[at:at + room] += s

    # Segment 1: sustained A2 + E3 dyad
    _add(_karplus_strong(110.0, 1.45, rate, 0.9, 0.9975, seed=101), 0.02)
    _add(_karplus_strong(164.81, 1.45, rate, 0.75, 0.9972, seed=102), 0.03)

    # Segment 2: sharp staccato chord hit at 1.70s (0.14s long), then silence until 3.60s
    for idx, freq in enumerate((82.41, 123.47, 164.81, 207.65, 246.94, 329.63)):
        _add(_karplus_strong(freq, 0.14, rate, 0.9 - 0.04 * idx, 0.994, seed=200 + idx),
             1.70 + idx * 0.004, fade_out_s=0.025)

    # Segment 3: broadband open E major chord strummed at 3.60s and 4.50s
    for strum_idx, t0 in enumerate((3.60, 4.50)):
        for idx, freq in enumerate((82.41, 123.47, 164.81, 207.65, 246.94, 329.63)):
            _add(_karplus_strong(freq, 0.85, rate, 0.95 - 0.03 * idx, 0.996,
                                 seed=300 + strum_idx * 10 + idx),
                 t0 + idx * 0.014, fade_out_s=0.02)

    peak = float(np.max(np.abs(buf)))
    if peak > 0:
        buf *= (10.0 ** (peak_dbfs / 20.0)) / peak
    return buf.astype(np.float32)


def load_audio_any(
    path: str,
    target_rate: int = QC_RATE,
    start_s: float = 0.0,
    duration_s: float | None = None,
) -> tuple[np.ndarray, int]:
    """Load WAV/FLAC/AIFF (soundfile) or MP3/M4A/AAC/OGG/OPUS (ffmpeg) at target_rate."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Audio file not found: {path}")

    ext = os.path.splitext(path)[1].lower()
    if ext in (".wav", ".flac", ".aiff", ".aif", ".ogg"):
        import soundfile as sf
        from fractions import Fraction
        from scipy.signal import resample_poly

        data, rate = sf.read(path, dtype="float32", always_2d=True)
        if start_s > 0:
            s0 = int(start_s * rate)
            data = data[s0:]
        if duration_s is not None and duration_s > 0:
            data = data[:int(duration_s * rate)]
        if rate != target_rate and data.shape[0] > 0:
            frac = Fraction(target_rate, rate).limit_denominator(1000)
            data = resample_poly(data, frac.numerator, frac.denominator, axis=0).astype(np.float32)
        return data, target_rate

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(f"ffmpeg is required to decode {ext} files (install via brew install ffmpeg)")

    cmd = [ffmpeg, "-v", "error"]
    if start_s > 0:
        cmd += ["-ss", f"{start_s:.3f}"]
    cmd += ["-i", path]
    if duration_s is not None and duration_s > 0:
        cmd += ["-t", f"{duration_s:.3f}"]
    cmd += ["-f", "f32le", "-ac", "2", "-ar", str(target_rate), "pipe:1"]

    proc = subprocess.run(cmd, capture_output=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg decode failed: {proc.stderr.decode('utf-8', 'replace')[:300]}")
    raw = np.frombuffer(proc.stdout, dtype=np.float32)
    if raw.size == 0:
        raise RuntimeError(f"Decoded 0 samples from {path}")
    raw = raw[: (raw.size // 2) * 2].reshape(-1, 2)
    return raw, target_rate


def _db_safe(val: float, floor: float = -120.0) -> float:
    if val <= 1e-12:
        return floor
    return float(20.0 * math.log10(val))


def _power_db(val: float, floor: float = -120.0) -> float:
    if val <= 1e-24:
        return floor
    return float(10.0 * math.log10(val))


def _compute_eq_bands(mono: np.ndarray, rate: int) -> tuple[dict[str, float], dict[str, float]]:
    """Compute 7-band normalized guitar EQ (dB) and spectral descriptors."""
    from scipy.signal import welch

    nperseg = min(4096, max(256, len(mono) // 2))
    freqs, psd = welch(mono, fs=rate, nperseg=nperseg)
    df = freqs[1] - freqs[0] if len(freqs) > 1 else 1.0

    raw_db: dict[str, float] = {}
    for name, f_lo, f_hi in EQ_BANDS:
        mask = (freqs >= f_lo) & (freqs < f_hi)
        energy = float(np.sum(psd[mask]) * df) if np.any(mask) else 0.0
        raw_db[name] = _power_db(energy)

    # Normalize relative to mean of core guitar bands so EQ shape is volume-invariant
    ref = float(np.mean([raw_db[b] for b in ("bass", "low_mid", "mid", "high_mid")]))
    eq_norm = {k: round(v - ref, 2) for k, v in raw_db.items()}

    # Spectral centroid, rolloff 85%, brightness (>2k vs <2k), flatness
    g_mask = (freqs >= 60.0) & (freqs <= 12000.0)
    gf = freqs[g_mask]
    gp = psd[g_mask]
    total_p = float(np.sum(gp)) + 1e-24
    centroid = float(np.sum(gf * gp) / total_p)

    cumsum = np.cumsum(gp) / total_p
    r_idx = int(np.searchsorted(cumsum, 0.85))
    rolloff_85 = float(gf[min(r_idx, len(gf) - 1)])

    lo_e = float(np.sum(psd[(freqs >= 100.0) & (freqs < 2000.0)])) + 1e-24
    hi_e = float(np.sum(psd[(freqs >= 2000.0) & (freqs <= 8000.0)])) + 1e-24
    brightness_db = _power_db(hi_e / lo_e)

    # Spectral flatness (geometric mean / arithmetic mean) on guitar band
    gp_safe = np.maximum(gp, 1e-24)
    flatness = float(np.exp(np.mean(np.log(gp_safe))) / np.mean(gp_safe))

    spectral = {
        "centroid_hz": round(centroid, 1),
        "rolloff_85_hz": round(rolloff_85, 1),
        "brightness_db": round(brightness_db, 2),
        "flatness": round(flatness, 4),
    }
    return eq_norm, spectral


def _compute_time_fx(mono: np.ndarray, rate: int, is_probe: bool) -> dict[str, Any]:
    """Estimate reverb tail ratio, decay time, and delay echo time/strength."""
    hop = int(0.010 * rate)  # 10 ms RMS envelope
    if len(mono) < hop * 20:
        return {"reverb_tail_db": -60.0, "reverb_decay_s": 0.0, "delay_ms": None, "delay_strength": 0.0}

    n_frames = len(mono) // hop
    frames = mono[: n_frames * hop].reshape(n_frames, hop)
    env = np.sqrt(np.mean(frames ** 2, axis=1)) + 1e-12
    env_db = 20.0 * np.log10(env)

    reverb_tail_db = -60.0
    reverb_decay_s = 0.0
    delay_ms: float | None = None
    delay_strength = 0.0

    if is_probe and len(mono) >= int(3.4 * rate):
        # Probe Segment 2: hit at 1.70..1.90s, silence/tail at 2.00..3.45s
        hit_s, hit_e = int(1.70 / 0.010), int(1.90 / 0.010)
        tail_s, tail_e = int(2.05 / 0.010), int(3.35 / 0.010)
        hit_rms = float(np.max(env[hit_s:hit_e]))
        tail_seg = env[tail_s:tail_e]
        tail_rms = float(np.sqrt(np.mean(tail_seg ** 2)))
        reverb_tail_db = round(_db_safe(tail_rms / max(hit_rms, 1e-12)), 2)

        # Estimate decay time (time for tail to drop 30 dB below hit peak, extrapolated to RT60)
        hit_db = _db_safe(hit_rms)
        rel_db = env_db[hit_e:tail_e] - hit_db
        below_30 = np.flatnonzero(rel_db < -30.0)
        if below_30.size > 0:
            t30_s = float(below_30[0]) * 0.010
            reverb_decay_s = round(t30_s * 2.0, 2)
        else:
            # Still ringing above -30 dB at end of 1.45s window
            reverb_decay_s = 3.0

        # Delay echo detection on the tail envelope (peaks between 80ms and 850ms after hit onset)
        hit_peak_idx = hit_s + int(np.argmax(env[hit_s:hit_e]))
        search_start = hit_peak_idx + 12   # >= 120 ms (past the 140 ms dry burst)
        search_end = min(len(env), hit_peak_idx + 95)  # <= 950 ms
        if search_end > search_start + 5:
            from scipy.signal import find_peaks
            win = env[search_start:search_end]
            peaks, props = find_peaks(
                win,
                height=hit_rms * 0.03,
                prominence=hit_rms * 0.02,
                distance=8,
            )
            if peaks.size > 0:
                best_k = int(np.argmax(props["prominences"]))
                p_idx = int(peaks[best_k])
                # Offset relative to hit onset/peak
                delay_ms = round((search_start + p_idx - hit_peak_idx) * 10.0, 1)
                delay_strength = round(min(1.0, float(win[p_idx] / max(hit_rms, 1e-12)) * 2.5), 3)
    else:
        # General audio: estimate delay via normalized autocorrelation of onset-flux envelope
        diff = np.maximum(0.0, np.diff(env))
        if np.max(diff) > 1e-6:
            d0 = diff - np.mean(diff)
            ac = np.correlate(d0, d0, mode="full")[len(d0) - 1:]
            ac = ac / (ac[0] + 1e-12)
            lo_lag, hi_lag = 10, min(85, len(ac) - 1)  # 100ms..850ms
            if hi_lag > lo_lag:
                sub = ac[lo_lag:hi_lag]
                p_idx = int(np.argmax(sub))
                if sub[p_idx] > 0.25:
                    delay_ms = round((lo_lag + p_idx) * 10.0, 1)
                    delay_strength = round(float(sub[p_idx]), 3)
        # Approximate ambience ratio from 20th vs 90th percentile envelope dB
        active = env_db[env_db > -65.0]
        if active.size > 10:
            reverb_tail_db = round(float(np.percentile(active, 20) - np.percentile(active, 90)), 2)

    return {
        "reverb_tail_db": reverb_tail_db,
        "reverb_decay_s": reverb_decay_s,
        "delay_ms": delay_ms,
        "delay_strength": delay_strength,
    }


def _classify_gain_stage(crest_db: float, harmonic_ratio_db: float) -> str:
    if crest_db >= 13.5:
        return "clean"
    if crest_db >= 10.5:
        return "edge_of_breakup"
    if crest_db >= 7.8:
        return "crunch"
    return "high_gain"


def analyze_tone(
    data: np.ndarray,
    rate: int = QC_RATE,
    is_probe: bool = False,
    source: str = "capture",
) -> dict[str, Any]:
    """Extract a complete ToneProfile from audio samples (1D mono or 2D stereo)."""
    arr = np.asarray(data, dtype=np.float64)
    if arr.ndim == 1:
        arr = arr.reshape(-1, 1)
    mono = np.mean(arr, axis=1)

    peak = float(np.max(np.abs(arr))) if arr.size else 0.0
    rms = float(np.sqrt(np.mean(arr ** 2))) if arr.size else 0.0
    peak_dbfs = round(_db_safe(peak), 2)
    rms_dbfs = round(_db_safe(rms), 2)
    clipped = int(np.sum(np.abs(arr) >= 0.999))
    silent = peak_dbfs < -65.0

    # Loudness (LUFS + True Peak) via existing loudness module
    lufs_val = None
    tp_val = None
    try:
        lres = loudness.analyze(arr.astype(np.float32), rate, perceived=False)
        lufs_val = lres.get("lufs")
        tp_val = lres.get("true_peak_dbtp")
    except Exception:
        pass

    if silent:
        return {
            "source": source,
            "duration_s": round(len(mono) / float(rate), 2),
            "silent": True,
            "level": {
                "rms_dbfs": rms_dbfs, "peak_dbfs": peak_dbfs,
                "true_peak_dbtp": tp_val, "lufs": lufs_val, "clipped_samples": clipped,
            },
            "error": "Captured signal is silent (<-65 dBFS). Check USB 5/6 routing or macOS microphone permission.",
        }

    # For EQ & dynamics, use Segment 3 (broadband strummed chords) if probe, else active audio
    if is_probe and len(mono) >= int(5.2 * rate):
        eq_slice = mono[int(3.60 * rate):int(5.35 * rate)]
        harm_slice = mono[int(0.15 * rate):int(1.40 * rate)]
    else:
        eq_slice = mono
        harm_slice = mono

    eq_bands_db, spectral = _compute_eq_bands(eq_slice, rate)

    # Dynamics on active 50ms frames
    hop50 = int(0.050 * rate)
    n50 = max(1, len(eq_slice) // hop50)
    f50 = eq_slice[: n50 * hop50].reshape(n50, hop50)
    f50_rms = np.sqrt(np.mean(f50 ** 2, axis=1))
    f50_db = np.array([_db_safe(x) for x in f50_rms])
    active_db = f50_db[f50_db > -55.0]
    if active_db.size >= 3:
        dynamic_range_db = round(float(np.percentile(active_db, 95) - np.percentile(active_db, 20)), 2)
        active_rms = float(np.sqrt(np.mean(10.0 ** (active_db / 10.0))))
        active_peak = float(np.max(np.abs(eq_slice)))
        crest_factor_db = round(_db_safe(active_peak / max(active_rms, 1e-12)), 2)
    else:
        dynamic_range_db = 0.0
        crest_factor_db = round(peak_dbfs - rms_dbfs, 2)

    # Harmonic richness on sustained segment: energy 1.2k..6k vs 80..500Hz
    from scipy.signal import welch
    hf, hp = welch(harm_slice, fs=rate, nperseg=min(4096, max(256, len(harm_slice) // 2)))
    fund_e = float(np.sum(hp[(hf >= 80.0) & (hf < 500.0)])) + 1e-24
    over_e = float(np.sum(hp[(hf >= 1200.0) & (hf <= 6000.0)])) + 1e-24
    harmonic_ratio_db = round(_power_db(over_e / fund_e), 2)
    gain_stage = _classify_gain_stage(crest_factor_db, harmonic_ratio_db)

    # Time FX (reverb & delay)
    time_fx = _compute_time_fx(mono, rate, is_probe=is_probe)

    # Stereo width & L/R balance
    if arr.shape[1] >= 2:
        L, R = arr[:, 0], arr[:, 1]
        l_rms = float(np.sqrt(np.mean(L ** 2))) + 1e-12
        r_rms = float(np.sqrt(np.mean(R ** 2))) + 1e-12
        lr_bal = round(_db_safe(r_rms / l_rms), 2)
        corr = float(np.corrcoef(L, R)[0, 1]) if (l_rms > 1e-6 and r_rms > 1e-6) else 1.0
        if math.isnan(corr):
            corr = 1.0
        stereo_width = round(max(0.0, min(1.0, 1.0 - abs(corr))), 3)
    else:
        lr_bal = 0.0
        stereo_width = 0.0

    return {
        "source": source,
        "duration_s": round(len(mono) / float(rate), 2),
        "silent": False,
        "level": {
            "rms_dbfs": rms_dbfs,
            "peak_dbfs": peak_dbfs,
            "true_peak_dbtp": tp_val,
            "lufs": lufs_val,
            "clipped_samples": clipped,
        },
        "eq_bands_db": eq_bands_db,
        "spectral": spectral,
        "dynamics": {
            "crest_factor_db": crest_factor_db,
            "dynamic_range_db": dynamic_range_db,
            "harmonic_ratio_db": harmonic_ratio_db,
            "gain_stage": gain_stage,
        },
        "time_fx": time_fx,
        "stereo": {
            "width": stereo_width,
            "lr_balance_db": lr_bal,
        },
    }


def compare_tone(actual: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
    """Compare actual QC ToneProfile against a target ToneProfile.

    Returns overall_score (0-100), sub-scores, per-band EQ diff (actual - target),
    and prioritized actionable Quad Cortex parameter adjustment hints.
    """
    if actual.get("silent"):
        return {
            "overall_score": 0.0,
            "verdict": "silent_capture",
            "error": actual.get("error", "Actual capture is silent"),
            "adjustments": [{"area": "routing", "action": "Check USB 5/6 routing and macOS microphone permission"}],
        }

    act_eq = actual.get("eq_bands_db") or {}
    tgt_eq = target.get("eq_bands_db") or {}
    eq_diff: dict[str, float] = {}
    for band, _, _ in EQ_BANDS:
        if band in act_eq and band in tgt_eq:
            eq_diff[band] = round(float(act_eq[band]) - float(tgt_eq[band]), 2)

    core_errs = [abs(eq_diff[b]) for b in CORE_GUITAR_BANDS if b in eq_diff]
    eq_mae = float(np.mean(core_errs)) if core_errs else 0.0
    eq_score = max(0.0, min(100.0, 100.0 - eq_mae * 10.5))

    # Gain / dynamics score
    act_dyn = actual.get("dynamics") or {}
    tgt_dyn = target.get("dynamics") or {}
    crest_diff = float(act_dyn.get("crest_factor_db", 12.0)) - float(tgt_dyn.get("crest_factor_db", 12.0))
    harm_diff = float(act_dyn.get("harmonic_ratio_db", -5.0)) - float(tgt_dyn.get("harmonic_ratio_db", -5.0))
    gain_err = abs(crest_diff) * 7.0 + abs(harm_diff) * 3.5
    gain_score = max(0.0, min(100.0, 100.0 - gain_err))

    # Time FX score
    act_tfx = actual.get("time_fx") or {}
    tgt_tfx = target.get("time_fx") or {}
    tail_diff = float(act_tfx.get("reverb_tail_db", -30.0)) - float(tgt_tfx.get("reverb_tail_db", -30.0))
    time_err = abs(tail_diff) * 3.5
    tgt_delay = tgt_tfx.get("delay_ms")
    act_delay = act_tfx.get("delay_ms")
    if tgt_delay is not None and act_delay is None:
        time_err += 25.0
    elif tgt_delay is not None and act_delay is not None:
        time_err += min(30.0, abs(float(act_delay) - float(tgt_delay)) / 12.0)
    time_fx_score = max(0.0, min(100.0, 100.0 - time_err))

    # Stereo score
    act_w = float((actual.get("stereo") or {}).get("width", 0.0))
    tgt_w = float((target.get("stereo") or {}).get("width", 0.0))
    stereo_score = max(0.0, min(100.0, 100.0 - abs(act_w - tgt_w) * 110.0))

    overall = round(
        0.45 * eq_score + 0.25 * gain_score + 0.20 * time_fx_score + 0.10 * stereo_score, 1
    )

    if overall >= 85.0:
        verdict = "excellent_match"
    elif overall >= 70.0:
        verdict = "close_match"
    elif overall >= 50.0:
        verdict = "moderate_diff"
    else:
        verdict = "significant_diff"

    # Build actionable Quad Cortex parameter adjustment hints
    adjustments: list[dict[str, Any]] = []

    if (actual.get("level") or {}).get("clipped_samples", 0) > 0:
        adjustments.append({
            "priority": "high",
            "area": "headroom",
            "action": "Digital clipping detected! Lower Amp Output or Lane Output Control VOLUME by 3-6 dB.",
        })

    if abs(crest_diff) >= 2.5:
        if crest_diff > 0:
            adjustments.append({
                "priority": "high",
                "area": "gain",
                "delta_crest_db": round(crest_diff, 2),
                "action": f"Tone is too clean/dynamic (crest +{crest_diff:.1f} dB vs target). Increase Amp Gain, add/boost an Overdrive block, or add Compression.",
            })
        else:
            adjustments.append({
                "priority": "high",
                "area": "gain",
                "delta_crest_db": round(crest_diff, 2),
                "action": f"Tone is too compressed/saturated (crest {crest_diff:.1f} dB vs target). Lower Amp Gain or back off Overdrive/Compressor.",
            })

    band_tips = {
        "bass": ("80-200 Hz", "Amp Bass / Low-Cut HPF (80-120 Hz)"),
        "low_mid": ("200-500 Hz", "Amp Bass/Mid, Overdrive Tone, or Parametric EQ @ 350 Hz"),
        "mid": ("500-1.2 kHz", "Amp Mid or Graphic/Parametric EQ @ 800 Hz"),
        "high_mid": ("1.2-3 kHz", "Amp Mid/Treble, Cab mic position, or EQ @ 2 kHz"),
        "presence": ("3-6 kHz", "Amp Presence/Treble, Cab High-Cut LPF, or Tone Cut"),
    }
    for b in CORE_GUITAR_BANDS:
        d = eq_diff.get(b, 0.0)
        if abs(d) >= 2.5:
            hz, knob = band_tips[b]
            direction = "Cut" if d > 0 else "Boost"
            adjustments.append({
                "priority": "high" if abs(d) >= 4.5 else "medium",
                "area": f"eq_{b}",
                "delta_db": d,
                "action": f"{direction} {b} ({hz}) by ~{abs(d):.1f} dB — adjust {knob}.",
            })

    if abs(tail_diff) >= 6.0:
        if tail_diff < 0:
            adjustments.append({
                "priority": "medium",
                "area": "reverb",
                "delta_tail_db": round(tail_diff, 2),
                "action": "Reverb tail is too dry vs target — increase Reverb Mix or Decay.",
            })
        else:
            adjustments.append({
                "priority": "medium",
                "area": "reverb",
                "delta_tail_db": round(tail_diff, 2),
                "action": "Reverb tail is too wet/washy vs target — lower Reverb Mix or Decay.",
            })

    if tgt_delay is not None and act_delay is None:
        adjustments.append({
            "priority": "medium",
            "area": "delay",
            "action": f"Target has an audible ~{tgt_delay:.0f} ms delay echo; enable or raise Mix on a Delay block.",
        })
    elif tgt_delay is not None and act_delay is not None and abs(act_delay - tgt_delay) > 40.0:
        adjustments.append({
            "priority": "low",
            "area": "delay",
            "action": f"Delay time mismatch: measured ~{act_delay:.0f} ms vs target ~{tgt_delay:.0f} ms.",
        })

    if abs(act_w - tgt_w) >= 0.25:
        if act_w < tgt_w:
            adjustments.append({
                "priority": "low",
                "area": "stereo",
                "action": "Output is narrower than target — use Stereo Reverb/Delay/Chorus or pan dual cabs L/R.",
            })
        else:
            adjustments.append({
                "priority": "low",
                "area": "stereo",
                "action": "Output is wider than target — reduce stereo spread/ping-pong or use mono cab/reverb.",
            })

    return {
        "overall_score": overall,
        "verdict": verdict,
        "sub_scores": {
            "eq": round(eq_score, 1),
            "gain": round(gain_score, 1),
            "time_fx": round(time_fx_score, 1),
            "stereo": round(stereo_score, 1),
        },
        "eq_mae_db": round(eq_mae, 2),
        "eq_diff_db": eq_diff,
        "crest_diff_db": round(crest_diff, 2),
        "reverb_tail_diff_db": round(tail_diff, 2),
        "actual_gain_stage": act_dyn.get("gain_stage"),
        "target_gain_stage": tgt_dyn.get("gain_stage"),
        "adjustments": adjustments,
    }
