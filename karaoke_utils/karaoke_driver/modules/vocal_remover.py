import logging
import os
import subprocess
from pathlib import Path

import torch

logger = logging.getLogger(__name__)


def separate(working_dir: str) -> tuple[str, str]:
    """Split original.mp3 and return the paths of the (music, vocals) WAV files."""
    audio_input = os.path.abspath(os.path.join(working_dir, "original.mp3"))
    stems_dir = os.path.join(working_dir, "stems")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    logger.info("Running demucs on device: %s", device)

    result = subprocess.run(
        [
            "demucs",
            "--two-stems=vocals",
            # The default rescales each stem on its own, which shifts their balance
            "--clip-mode", "clamp",
            "--device", device,
            "-o", stems_dir,
            audio_input,
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        logger.error("demucs failed (rc=%d)\nstdout:\n%s\nstderr:\n%s",
                     result.returncode, result.stdout[-2000:], result.stderr[-2000:])
        raise RuntimeError(
            f"demucs failed (rc={result.returncode}): "
            f"{(result.stderr or result.stdout)[-500:] or 'no output'}"
        )

    # demucs outputs: stems/<model>/original/{no_vocals,vocals}.wav
    music = next(Path(stems_dir).glob("*/original/no_vocals.wav"), None)
    vocals = next(Path(stems_dir).glob("*/original/vocals.wav"), None)
    if not music or not vocals:
        raise RuntimeError(
            f"demucs: expected two stems under {stems_dir}. "
            f"Contents: {list(Path(stems_dir).rglob('*.wav'))}"
        )
    logger.info("Separation complete: %s, %s", music, vocals)
    return str(music), str(vocals)
