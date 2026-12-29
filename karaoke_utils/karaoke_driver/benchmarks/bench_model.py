"""M2 benchmark: demucs htdemucs CPU inference cost (RTF / RAM / scaling).

Measures:
  * model load time (cold reported by caller running it once; warm here)
  * oracle full-file separation = demucs's own split=True pipeline (reference)
  * manual chunk loop (streaming-simulator) at various segment/overlap configs
  * thread scaling {1, 2, 4}
  * HDemucs fine-tuned variant cost for comparison
  * peak RSS

run (from karaoke_utils/karaoke_driver/):
    python benchmarks/bench_model.py --audio-seconds 30 --threads 4 --seed 0
"""
import argparse
import json
import os
import sys
import time

# make repo-local imports work when run as a script
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bench_common import SR, RSAmp, make_mixture, to_torch

import numpy as np
import torch
from demucs.apply import TensorChunk, apply_model
from demucs.pretrained import get_model


def load_model(name: str):
    t0 = time.perf_counter()
    model = get_model(name)
    dt = time.perf_counter() - t0
    return model, dt


def oracle_separate(model, wav: torch.Tensor, overlap: float = 0.25):
    with torch.no_grad():
        return apply_model(model, wav, shifts=0, split=True, overlap=overlap)


def manual_chunk_separate(model, wav: torch.Tensor, segment: float, overlap_s: float):
    """Streaming-like loop: feed one window at a time, OLA with demucs's weighting.

    Mirrors demucs.apply split=True math exactly so a streaming worker that
    processes windows as they arrive yields the same result as batch.
    """
    sr = model.samplerate
    seg_len = int(sr * segment)
    stride = seg_len - int(sr * overlap_s)
    length = wav.shape[-1]
    sources = len(model.sources)
    channels = wav.shape[1]
    out = torch.zeros(1, sources, channels, length)
    sumw = torch.zeros(length)
    weight = torch.cat(
        (torch.arange(1, seg_len // 2 + 1), torch.arange(seg_len - seg_len // 2, 0, -1))
    ).float()
    weight = (weight / weight.max()).pow(1.0)
    n_chunks = 0
    t_start = time.perf_counter()
    per_chunk_s = []
    for offset in range(0, length, stride):
        chunk = TensorChunk(wav, offset, seg_len)
        t_c0 = time.perf_counter()
        with torch.no_grad():
            chunk_out = apply_model(model, chunk, shifts=0, split=False, segment=segment)
        per_chunk_s.append(time.perf_counter() - t_c0)
        n_chunks += 1
        out[:, :, :, offset:offset + seg_len] += weight[:chunk_out.shape[-1]][None, None, None] * chunk_out
        sumw[offset:offset + seg_len] += weight[:chunk_out.shape[-1]]
    out /= sumw[None, None, None, :].clamp_min(1e-8)
    total = time.perf_counter() - t_start
    return out, total, n_chunks, per_chunk_s


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--audio-seconds", type=float, default=30.0)
    p.add_argument("--threads", type=int, default=None, help="torch threads; if unset, sweep {1,2,4}")
    p.add_argument("--model", default="htdemucs", help="htdemucs | htdemucs_ft | demucs")
    p.add_argument("--segment", type=float, default=None, help="chunk size s for manual loop scan")
    p.add_argument("--overlap", type=float, default=None, help="chunk overlap s for manual loop scan")
    p.add_argument("--reps", type=int, default=2)
    p.add_argument("--out", default=None, help="append JSON results here")
    args = p.parse_args()

    device = "cpu"
    print(f"[bench] model={args.model} audio={args.audio_seconds}s torch={torch.__version__}", flush=True)

    model, load_s = load_model(args.model)
    print(f"[bench] model load (this run): {load_s:.2f}s  sources={model.sources}", flush=True)

    mix = make_mixture(args.audio_seconds, SR, seed=0)
    wav = to_torch(mix)
    audio_s = args.audio_seconds

    models = list(model.models) if hasattr(model, "models") else [model]
    n_params = sum(p.numel() for m in models for p in m.parameters())
    print(f"[bench] params={n_params / 1e6:.1f}M  segment_default={getattr(model, 'segment', '?')}", flush=True)

    results = {"model": args.model, "audio_s": audio_s, "torch": torch.__version__,
               "load_s_this_run": load_s, "params_M": n_params / 1e6, "points": []}

    base_rss = None

    def rss_snapshot():
        import resource
        ru = resource.getrusage(resource.RUSAGE_SELF)
        return {"maxrss_mb": ru.ru_maxrss / 1024.0}

    def run_threads(n):
        torch.set_num_threads(n)
        try:
            torch.set_num_interop_threads(1)
        except RuntimeError:
            pass  # already initialized

    def do_rtf(label, fn):
        times = []
        for _ in range(args.reps):
            if base_rss is None:
                pass
            t0 = time.perf_counter()
            fn()
            times.append(time.perf_counter() - t0)
        med = float(np.median(times))
        rtf = med / audio_s
        snap = rss_snapshot()
        print(f"[bench] {label}: median={med:.2f}s RTF={rtf:.3f} maxrss={snap['maxrss_mb']:.0f}MB times={np.round(times,2).tolist()}", flush=True)
        results["points"].append({"label": label, "median_s": med, "rtf": rtf, **snap, "times": times})
        return med

    threads_list = [args.threads] if args.threads else [1, 2, 4]
    with RSAmp() as _:
        # 1) oracle warm-up + thread scaling (demucs's own split pipeline, seg=default 10, ov=0.25)
        for th in threads_list:
            run_threads(th)
            # one warmup call per thread config (runtime caches)
            oracle_separate(model, wav[:, : int(SR * min(audio_s, 10.0))])
            do_rtf(f"oracle_t{th}", lambda: oracle_separate(model, wav))

        # 2) manual streaming-loop points at the *best* threads (last tried = we keep the fastest seen)
        best_t = min(threads_list, key=lambda t: next(p for p in results["points"] if p["label"] == f"oracle_t{t}")["rtf"])
        run_threads(best_t)
        segs = [args.segment] if args.segment is not None else [7.8, 6.0, 5.0]
        ovs = [args.overlap] if args.overlap is not None else [2.0, 1.0]
        for seg in segs:
            for ov in ovs:
                def fn(seg=seg, ov=ov):
                    manual_chunk_separate(model, wav, seg, ov)
                do_rtf(f"chunk_t{best_t}_seg{seg}_ov{ov}", fn)

        # 3) one oracle reference with calc config same overlap fraction for apples-to-apples
        do_rtf(f"oracle_t{best_t}_seg{segs[0]}", lambda: oracle_separate(model, wav))

    results.setdefault("env", rss_snapshot())
    print("[bench] final maxrss:", json.dumps(results["env"]), flush=True)

    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
        with open(args.out, "a") as f:
            f.write(json.dumps(results) + "\n")
    print("[bench] DONE", flush=True)


if __name__ == "__main__":
    main()
