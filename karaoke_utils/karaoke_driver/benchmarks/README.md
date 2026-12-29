# Benchmarks (M2 feasibility spike)

Scripts used to answer: *is real-time chunked separation feasible with demucs `htdemucs` on the target CPU (i5-7300U, 2C/4T), and what cheaper alternatives exist?*

## Setup (one-time, outside the repo)

The service deps are not installed on the dev box; use a Python 3.11 venv (uv-managed
3.11 is fine). CPU-only torch wheels keep the download small.

```bash
python3.11 -m venv /tmp/opencode/demucs_venv
/tmp/opencode/demucs_venv/bin/pip install --index-url https://download.pytorch.org/whl/cpu "torch<2.6" "torchaudio<2.6"
/tmp/opencode/demucs_venv/bin/pip install numpy demucs
```

## Run

From `karaoke_utils/karaoke_driver/`:

```bash
# RTF / RAM / thread-scaling / chunk-config scan  (~5-15 min)
/tmp/opencode/demucs_venv/bin/python benchmarks/bench_model.py --audio-seconds 20 --threads 2 --reps 2 --out benchmarks/results/raw_model.json

# chunk-vs-batch (oracle) fidelity check  (~5 min)
/tmp/opencode/demucs_venv/bin/python benchmarks/bench_fidelity.py --audio-seconds 20 --threads 2

# single-config benchmark of a specific model/config
/tmp/opencode/demucs_venv/bin/python benchmarks/bench_model.py --audio-seconds 20 --threads 2 --reps 1 --segment 7.8 --overlap 2 --model demucs
```

Notes:
* The first run downloads `htdemucs` weights (~305MB) into `~/.cache/torch/hub/checkpoints` — that download time is logged as the cold-load figure.
* `--segment`/`--overlap` for the manual (streaming-sim) loop are in **seconds**; demucs's own `overlap` param is a **fraction** (0.25 → 1.95s on the native 7.8s segment).
* `bench_fidelity.py --out-wav-dir DIR` additionally writes the mixture + oracle/streaming instrumental stems as wavs for subjective A/B listening (requires `pip install soundfile`).

## Findings

See `benchmarks/RESULTS.md` for the numbers and the verdict.
