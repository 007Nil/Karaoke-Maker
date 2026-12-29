"""Shared helpers for the M2 streaming-feasibility benchmarks.

run: python benchmarks/bench_model.py   (from karaoke_utils/karaoke_driver/)
venv: see benchmarks/README.md
"""
import resource
import threading
import time

import numpy as np
import torch

SR = 44100


def make_mixture(total_s: float = 60.0, sr: int = SR, seed: int = 0) -> np.ndarray:
    """Deterministic synthetic 'music-like' stereo mixture at exact sr.

    Layers: bass drone, chord pad with slow detune, on-beat transients,
    broadband percussion, formant-swept 'vocal-like' line.
    """
    rng = np.random.default_rng(seed)
    n = int(sr * total_s)
    t = np.arange(n) / sr
    bass = 0.25 * np.sin(2 * np.pi * 55 * t) + 0.10 * np.sin(2 * np.pi * 110 * t + 0.5)
    chord = sum(
        0.07 * np.sin(2 * np.pi * f * (1 + 0.02 * np.sin(2 * np.pi * 0.25 * t)) * t + i)
        for i, f in enumerate((220.0, 277.18, 329.63, 440.0))
    )
    beat = 0.25 * np.sin(2 * np.pi * 80 * t) * np.exp(-8 * np.mod(t, 0.5))
    perc = 0.05 * rng.standard_normal(n) * np.exp(-30 * np.mod(t, 0.25))
    vocalish = 0.10 * np.sin(2 * np.pi * (300 + 200 * np.sin(2 * np.pi * 0.5 * t)) * t) * np.exp(-5 * np.mod(t, 1.0))
    mono = bass + chord + beat + perc + vocalish
    left = 0.5 * mono + 0.15 * np.roll(mono, int(0.0011 * sr))
    right = 0.5 * mono + 0.15 * np.roll(mono, int(0.0007 * sr))
    mix = np.stack([left, right]).astype(np.float32)
    peak = max(float(np.max(np.abs(mix))), 1e-9)
    return mix / peak


def to_torch(mix_np: np.ndarray) -> torch.Tensor:
    """[1, 2, N] float32 tensor in [-1, 1] -- demucs's expected (batch, ch, frames)."""
    return torch.from_numpy(mix_np[None])


class RSAmp:
    """Sample ru_maxrss in a background thread; exposes current mb."""

    def __init__(self, every=0.05):
        self.every = every
        self._stop = threading.Event()
        self.current_mt = 0.0
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.is_set():
            # ru_maxrss on linux is KB of the high-water mark of THIS process.
            self.current_mt = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
            time.sleep(self.every)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self.thread.join(timeout=2.0)

    @property
    def mb(self):
        return self.current_mt


def median_of_3(fn):
    times = []
    for _ in range(3):
        times.append(fn())
    return float(np.median(times)), times
