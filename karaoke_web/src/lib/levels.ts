import type { Mix } from "./types";

const KEY = "karaoke.levels";
const DEFAULT: Mix = { music: 100, vocals: 0 };

const valid = (value: unknown): value is number =>
  typeof value === "number" && value >= 0 && value <= 100;

/** The slider positions are remembered in this browser, never in the songs. */
export function loadLevels(): Mix {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "null");
    if (valid(saved?.music) && valid(saved?.vocals)) {
      return { music: saved.music, vocals: saved.vocals };
    }
  } catch {
    // Storage blocked or damaged: use the default
  }
  return DEFAULT;
}

export function saveLevels(mix: Mix): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(mix));
  } catch {
    // Not remembering the levels is harmless
  }
}
