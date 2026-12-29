"use client";

import { useEffect, useRef, useState } from "react";
import { Loader2, Pause, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { trackUrl } from "@/lib/api";
import { loadLevels, saveLevels } from "@/lib/levels";
import { StemPlayer } from "@/lib/stemPlayer";
import type { Mix } from "@/lib/types";
import { formatTime } from "@/lib/utils";

/** Plays one song. Give it a `key` per song so each gets its own player. */
export function KaraokePlayer({ name }: { name: string }) {
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading");
  const [playing, setPlaying] = useState(false);
  const [position, setPosition] = useState(0);
  const [duration, setDuration] = useState(0);
  const [levels, setLevels] = useState<Mix>(loadLevels);
  const [attempt, setAttempt] = useState(0);
  const player = useRef<StemPlayer | null>(null);

  useEffect(() => {
    let active = true;
    const current = new StemPlayer(loadLevels(), () => {
      setPlaying(false);
      setPosition(0);
    });
    player.current = current;
    setState("loading");
    current
      .load({ music: trackUrl(name, "music"), vocals: trackUrl(name, "vocals") })
      .then(() => {
        if (!active) return;
        setDuration(current.duration);
        setState("ready");
        // Stays pending if the browser wants a click first; Play is then shown
        return current.play().then(() => active && setPlaying(current.playing));
      })
      .catch(() => active && setState("failed"));
    return () => {
      active = false;
      current.dispose();
    };
  }, [name, attempt]);

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => setPosition(player.current?.position ?? 0), 250);
    return () => clearInterval(timer);
  }, [playing]);

  async function togglePlay() {
    const current = player.current;
    if (!current) return;
    if (current.playing) current.pause();
    else await current.play();
    setPlaying(current.playing);
    setPosition(current.position);
  }

  function changeLevel(track: keyof Mix, value: number) {
    const next = { ...levels, [track]: value };
    setLevels(next);
    saveLevels(next);
    player.current?.setMix(next);
  }

  const volume = (track: keyof Mix, label: string) => (
    <label className="block flex-1 space-y-1">
      <span className="flex justify-between text-sm">
        <span className="font-medium">{label}</span>
        <span className="text-muted-foreground tabular-nums">{levels[track]}%</span>
      </span>
      <input
        type="range"
        min={0}
        max={100}
        value={levels[track]}
        onChange={(e) => changeLevel(track, Number(e.target.value))}
        aria-label={`${label} volume`}
        className="w-full accent-primary"
      />
    </label>
  );

  return (
    <div className="space-y-4 rounded-md border border-border bg-card p-4">
      <div className="flex items-center gap-3">
        <Button
          size="icon"
          onClick={togglePlay}
          disabled={state !== "ready"}
          aria-label={playing ? "Pause" : "Play"}
        >
          {state === "loading" ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : playing ? (
            <Pause className="h-4 w-4" />
          ) : (
            <Play className="h-4 w-4" />
          )}
        </Button>
        <input
          type="range"
          min={0}
          max={Math.floor(duration)}
          value={Math.floor(position)}
          onChange={(e) => {
            const seconds = Number(e.target.value);
            setPosition(seconds);
            void player.current?.seek(seconds);
          }}
          disabled={state !== "ready"}
          aria-label="Position"
          className="min-w-0 flex-1 accent-primary"
        />
        <span className="text-xs text-muted-foreground tabular-nums">
          {formatTime(position)} / {formatTime(duration)}
        </span>
      </div>
      <div className="flex flex-col gap-4 sm:flex-row sm:gap-8">
        {volume("music", "Music")}
        {volume("vocals", "Singer")}
      </div>
      {state === "failed" && (
        <p role="alert" className="flex items-center gap-3 text-sm text-destructive">
          The song could not be loaded.
          <Button size="sm" variant="outline" onClick={() => setAttempt((n) => n + 1)}>
            Try again
          </Button>
        </p>
      )}
    </div>
  );
}
