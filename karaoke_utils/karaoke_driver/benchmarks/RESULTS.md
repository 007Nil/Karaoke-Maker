# M2 Results: streaming-feasibility spike for demucs `htdemucs` on the target CPU

Hardware: **Intel i5-7300U (2 cores / 4 threads, AVX2+FMA), 16GB RAM, CPU-only** —
same class as the stated deployment target (ThinkPad T470).
Software: torch 2.5.1+cpu, torchaudio 2.5.1+cpu, demucs 4.1.0, numpy 2.4.6, Python 3.11.

## Verdict (TL;DR)

1. **Chunked/streaming separation is bit-identical to batch** at demucs's own
   configuration (max abs diff = 0.0), and ~inaudible (−69dB RMS delta) even with
   aggressive tuning (1s overlap, larger stride). Quality is NOT a reason to reject
   streaming — demucs's batch mode already processes internally in overlapping chunks.
2. **True xRT streaming is NOT feasible with htdemucs on this CPU.** Best measured
   RTF ≈ **1.20** (1s overlap) — i.e., it takes 1.2s of wall time to process 1s of
   audio. Continuous playback would stall.
3. The realistic architecture on this hardware is therefore **progressive
   pre-buffered playback**: process the song chunk-by-chunk (unchanged per-chunk
   cost as batch), start playback after a *computed* prebuffer that guarantees the
   separation engine never falls behind for the rest of the song, and finish
   production of the final full video in batch mode as today.
4. htdemucs stays the right engine for *quality*; lighter engines (see options) are
   the route to faster-than-realtime but trade accuracy.

## Model load & memory

| measurement | value |
|---|---|
| cold load (incl. weight download, ~305MB) | 46.3s |
| warm load | 1.5–6.7s |
| parameters | 42.0M (fp32) |
| native segment | **7.8s** (39/5 s = 343'980 samples), NOT 10s |
| default overlap | fraction 0.25 → 1.95s overlap, 5.85s stride |
| peak RSS | 1.4–2.0 GB (torch runtime dominates) |

## RTF (processing time / audio duration) — lower is better

| config (segment/overlap) | threads | RTF |
|---|---|---|
| oracle = demucs's own split pipeline, default (7.8s, 1.95s) | 1 | 2.38 |
| oracle | 2 | 1.66–1.74 |
| oracle | 4 | 1.66 |
| manual chunk loop 7.8s / 2.0s | 2 | 1.62 |
| manual chunk loop 7.8s / 1.0s | 2 | **1.20** ← best |
| manual chunk loop 6s / 2s | 2 | 2.10 |
| manual chunk loop 6s / 1s | 2 | 1.76 |
| manual chunk loop 5s / 2s | 2 | 2.80 |
| manual chunk loop 5s / 1s | 2 | 1.99 |

Notes: `torch.set_num_threads(2)` is optimal (2 physical cores; 4 threads don't
help: hyperthreading). Manual chunk loop ≈ oracle cost at identical config —
per-chunk processing adds no overhead, feeding chunks one at a time is free.
Short segments hurt badly: htdemucs needs long context per segment.

## Chunk-vs-batch fidelity (instrumental stem, synthetic 20s mixture)

| metric | seg 7.8/ov 2.0 | seg 7.8/ov 1.0 | seg 6/ov 1.0 |
|---|---|---|---|
| vs oracle RMS delta | −69.0 dB | −68.8 dB | −67.8 dB |
| spectral band err (mean) | 0.0002 dB | 0.0003 dB | 0.001 dB |
| correlation | 0.99999994 | 0.99999993 | 0.99999992 |
| **max seam delta** | **0.0** | **0.0** | **0.0** |
| max within-chunk sample delta (baseline) | 0.404 | 0.404 | 0.404 |

And at demucs's exact default config, the manual streaming loop equals the oracle
**bitwise** (`max_abs_diff = 0.0`) — cross-check for the M3 in-process engine:
whatever window+weight scheme `apply_model(split=True)` does, a streaming worker
can and should replicate exactly.

## Real-time factor implications & prebuffer math

RTF definitions from the brief: RTF = processing time / audio duration.

For streaming-like playback with zero underruns on a song of length T (s),
starting separation at t=0 and playback at t=S:

    S ≈ (1 − 1/RTF) · T + safety margin

| RTF | 3:30 song (T=210s) prebuffer | 5:00 song (T=300s) |
|---|---|---|
| 1.20 (best measured) | 35s (+ margin → **~45s**) | 50s → ~60s |
| 1.66 (typical measured) | 85s → ~100s | 121s → ~145s |

First chunk of instrumental is ready ≈ model load (1.5s) + first chunk inference
(RTF × 7.8s ≈ 9–13s) ≈ **11–15s after start** — the prebuffer above is what makes
the *rest* of the song unrollable without stalls.

## ONNX Runtime — not viable (timeboxed, 2 attempts)

`torch.onnx.export` of htdemucs fails even at opset 17:
`aten::stft` unsupported at 16, and at 17 the exporter hits
`STFT does not currently support complex types` (`SymbolicValueError`) in the
frequency-encoder path. No ONNX path for htdemucs without deep model surgery.
Drop this option.

## Alternatives appraisal

| option | class | quality vs htdemucs | speed (CPU) | verdict |
|---|---|---|---|---|
| htdemucs_ft (finetuned bag, 167.9M params) | heavier demucs | better | RTF ≈ 3–4× worse | rejected — worse on every axis we care about |
| `demucs` v3 (older base) | similar cost | mixed | comparable RTF | rejected — no speed win |
| Spleeter (TensorFlow) | light TF separations | clearly worse | ~real-time CPU | rejected — TF dependency + quality |
| **U-Net vocal-remover (github.com/tovic/vocal-remover)** | tiny conv UNet, vocals+instr 2-stem | somewhat below htdemucs, usable for karaoke | **RTF well below 1** (community reported) | **only real candidate** — requires a dedicated M3 prep spike (download weights, A/B quality on real music, CPU bench) before any switch |
| torch.compile / dynamic int8 quantization on htdemucs | optimization | identical | ~1.1–1.5× hoped | does not flip RTF < 1; optional future tuning, not a plan |

## Recommended path (feeds M3 decision)

- Keep `htdemucs` (bitwise-fidelity guarantee, no dependency changes).
- Implement streaming mode as **progressive prebuffered instrumental playback**
  — per-chunk in-process inference loop verified above, chunk timestamps =
  original audio time, `buffered_seconds` exposed in job status, prebuffer
  computed from measured RTF, and the existing batch(video-artifact) path
  untouched behind `KARAOKE_MODE=batch`.
- Optionally spike the tovic U-Net as a "fast engine" later; only accept it if
  A/B quality on real karaoke material is acceptable since htdemucs would then
  be replaced for streaming sessions only.
