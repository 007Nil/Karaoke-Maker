"""M2 fidelity test: manual chunk/streaming-loop vs demucs's own batch pipeline.

Checks on the instrumental ('no vocals') stems:
  1. Exactness: manual loop with demucs's default config (seg=10, overlap=2.5s)
     must match demucs's split=True oracle essentially bit-for-bit.
  2. Quality: manual loop with streaming config (ov=2/1) vs oracle — spectral dB
     error, RMS error dB, max sample diff, correlation, seam discontinuity.

run (from karaoke_utils/karaoke_driver/):
    python benchmarks/bench_fidelity.py
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bench_common import SR, make_mixture, to_torch

import numpy as np
import torch
from demucs.apply import apply_model
from demucs.pretrained import get_model

from bench_model import manual_chunk_separate, oracle_separate


def spectral_db_diff(a: np.ndarray, b: np.ndarray, sr: int = SR, frac_oct_bands=33):
    """Mean 1/3-octave-ish band energy difference (dB). diag of magnitudes only."""
    assert a.shape == b.shape
    a = a.astype(np.float64); b = b.astype(np.float64)
    bands = []
    f = 30.0
    freqs = np.fft.rfftfreq(a.shape[-1], 1 / sr)
    while f < sr / 2:
        lo, hi = f, f * 2 ** (1 / 3)
        idx = (freqs >= lo) & (freqs < hi)
        if idx.any():
            fa = np.fft.rfft(a, axis=-1)[..., idx]
            fb = np.fft.rfft(b, axis=-1)[..., idx]
            ea = max(float(np.linalg.norm(fa)), 1e-9) ** 2
            eb = max(float(np.linalg.norm(fb)), 1e-9) ** 2
            bands.append(10 * np.log10(ea / eb))
        f = hi
    return float(np.mean(np.abs(bands))), float(np.max(np.abs(bands))), float(np.mean(bands))


def seam_discontinuity(w: np.ndarray, stride: int, span: int = 64) -> tuple:
    """Max |Δsample| in 64-sample windows around chunk seams vs global baseline."""
    deltas = np.abs(np.diff(w.reshape(w.shape[0], -1), axis=1))
    seam_idx = np.arange(stride, w.shape[1], stride)
    seam_max, within = 0.0, deltas.max()
    for idx in seam_idx[:-1]:
        lo = max(0, idx - span // 2)
        hi = idx + span // 2
        if hi < deltas.shape[1]:
            seam_max = max(seam_max, float(deltas[:, lo:hi].max()))
    return seam_max, float(within)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--audio-seconds", type=float, default=20.0)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--model", default="htdemucs")
    p.add_argument("--out-wav-dir", default=None, help="write stems here for listening")
    args = p.parse_args()

    torch.set_num_threads(args.threads)
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:
        pass

    model = get_model(args.model)
    wav = to_torch(make_mixture(args.audio_seconds, SR, seed=0))
    mix = wav.numpy()
    length = wav.shape[-1]

    torch.manual_seed(0)
    oracle = oracle_separate(model, wav, overlap=0.25).numpy()

    def instrumental(x):
        # 4-stem model: vocals is index of 'vocals'; instrumental = mix - vocals
        sources = list(model.sources)
        v = sources.index("vocals")
        return x[:, v]

    def report(tag, arr):
        return {"tag": tag, "max_abs": float(np.max(np.abs(arr)))}

    results = {"model": args.model, "audio_s": args.audio_seconds, "checks": []}

    # --- check 1: exactness of manual loop vs oracle at demucs's default config
    # htdemucs native segment = 7.8s, default overlap fraction = 0.25 -> 1.95s
    manual_exact, _, n_ch, _ = manual_chunk_separate(model, wav, 7.8, 1.95)
    ok_exact = torch.allclose(manual_exact, torch.from_numpy(oracle), atol=1e-4)
    maxdiff = float(np.max(np.abs(manual_exact.numpy() - oracle)))
    results["checks"].append({"check": "manual_loop==oracle(seg7.8,ov1.95)", "n_chunks": n_ch,
                              "allclose_1e-4": bool(ok_exact), "max_abs_diff": maxdiff})
    print(f"[fidelity] exactness manual(seg7.8,ov1.95) vs oracle: allclose={ok_exact} maxdiff={maxdiff:.2e}", flush=True)

    # --- check 2: streaming-config fidelity on instrumental stem
    base_instrumental = (mix - instrumental(oracle)).astype(np.float32)
    for seg, ov in ((7.8, 2.0), (7.8, 1.0), (6.0, 1.0)):
        out, _, _, _ = manual_chunk_separate(model, wav, seg, ov)
        inst = (mix - instrumental(out.numpy())).astype(np.float32)
        rms = float(np.sqrt(np.mean((inst - base_instrumental) ** 2)))
        ref_rms = float(np.sqrt(np.mean(base_instrumental ** 2)))
        rms_db = 20 * np.log10(max(rms, 1e-9) / max(ref_rms, 1e-9))
        bandmean, bandmax, bias = spectral_db_diff(inst, base_instrumental)
        corr = float(np.corrcoef(inst.ravel(), base_instrumental.ravel())[0, 1])
        stride = int(SR * (seg - ov))
        seam_max, within_max = seam_discontinuity(inst, stride)
        results["checks"].append({
            "check": f"stream(seg{seg},ov{ov}) vs oracle",
            "rms_diff_db": rms_db,
            "spectral_band_mean_db": bandmean,
            "spectral_band_max_db": bandmax,
            "spectral_bias_db": bias,
            "corr": corr,
            "seam_max_delta": seam_max,
            "within_max_delta": within_max,
        })
        print(f"[fidelity] seg={seg} ov={ov}: rmsΔ={rms_db:.1f}dB bands={bandmean:.2f}dB corr={corr:.6f} seamΔ={seam_max:.3f} withinΔ={within_max:.3f}", flush=True)

    if args.out_wav_dir:
        os.makedirs(args.out_wav_dir, exist_ok=True)
        from soundfile import write as sf_write  # soundfile optional
        sf_write(os.path.join(args.out_wav_dir, "oracle_instrumental.wav"), base_instrumental.T, SR)
        out, _, _, _ = manual_chunk_separate(model, wav, 10.0, 2.0)
        inst = (mix - instrumental(out.numpy())).astype(np.float32)
        sf_write(os.path.join(args.out_wav_dir, "stream10_2_instrumental.wav"), inst.T, SR)
        sf_write(os.path.join(args.out_wav_dir, "mixture.wav"), mix.T, SR)

    print(json.dumps(results, indent=1))
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "fidelity.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(results, f, indent=1)
    print("[fidelity] DONE ->", out_path, flush=True)


if __name__ == "__main__":
    main()
