import type { Mix } from "./types";

type Track = keyof Mix;
const TRACKS: Track[] = ["music", "vocals"];

/**
 * Plays the music and singer tracks together, each through its own volume
 * control. Both run on one audio clock, so they cannot drift apart.
 */
export class StemPlayer {
  private context = new AudioContext({ sampleRate: 44100 });
  private gains: Record<Track, GainNode>;
  private buffers: Partial<Record<Track, AudioBuffer>> = {};
  private sources: AudioBufferSourceNode[] = [];
  private startedAt = 0;
  private pausedAt = 0;
  private abort = new AbortController();

  constructor(
    mix: Mix,
    private onEnded: () => void
  ) {
    const gain = (level: number) => {
      const node = this.context.createGain();
      node.gain.value = level / 100;
      node.connect(this.context.destination);
      return node;
    };
    this.gains = { music: gain(mix.music), vocals: gain(mix.vocals) };
  }

  async load(urls: Record<Track, string>): Promise<void> {
    await Promise.all(
      TRACKS.map(async (track) => {
        const res = await fetch(urls[track], { signal: this.abort.signal });
        if (!res.ok) throw new Error("Could not load the tracks");
        this.buffers[track] = await this.context.decodeAudioData(await res.arrayBuffer());
      })
    );
  }

  setMix(mix: Mix): void {
    for (const track of TRACKS) {
      // A short ramp avoids clicks while the slider moves
      this.gains[track].gain.setTargetAtTime(mix[track] / 100, this.context.currentTime, 0.015);
    }
  }

  get duration(): number {
    return this.buffers.music?.duration ?? 0;
  }

  get playing(): boolean {
    return this.sources.length > 0;
  }

  get position(): number {
    if (!this.playing) return this.pausedAt;
    return Math.min(Math.max(this.context.currentTime - this.startedAt, 0), this.duration);
  }

  /** Continue from the current position. Waits while the browser blocks sound. */
  async play(): Promise<void> {
    await this.context.resume();
    if (this.playing) return;
    const when = this.context.currentTime + 0.05;
    const offset = this.pausedAt;
    this.sources = TRACKS.map((track) => {
      const source = this.context.createBufferSource();
      source.buffer = this.buffers[track] ?? null;
      source.connect(this.gains[track]);
      source.start(when, offset);
      return source;
    });
    this.startedAt = when - offset;
    this.sources[0].onended = () => {
      this.stopSources();
      this.pausedAt = 0;
      this.onEnded();
    };
  }

  pause(): void {
    this.pausedAt = this.position;
    this.stopSources();
  }

  async seek(seconds: number): Promise<void> {
    const wasPlaying = this.playing;
    this.stopSources();
    this.pausedAt = seconds;
    if (wasPlaying) await this.play();
  }

  dispose(): void {
    this.abort.abort();
    this.stopSources();
    this.buffers = {};
    void this.context.close();
  }

  private stopSources(): void {
    for (const source of this.sources) {
      source.onended = null;
      source.stop();
      source.disconnect();
    }
    this.sources = [];
  }
}
