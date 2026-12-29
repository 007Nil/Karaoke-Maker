"use client";

import { useCallback, useEffect, useState } from "react";
import { Loader2, Music, RefreshCw } from "lucide-react";
import { AppHeader } from "@/components/AppHeader";
import { FolderPicker } from "@/components/FolderPicker";
import { KaraokePlayer } from "@/components/KaraokePlayer";
import { Lyrics } from "@/components/Lyrics";
import { Button } from "@/components/ui/button";
import { getLibrary, getSettings } from "@/lib/api";
import type { Settings, Song } from "@/lib/types";
import { cn } from "@/lib/utils";

export default function LibraryPage() {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [songs, setSongs] = useState<Song[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [nextSettings, library] = await Promise.all([getSettings(), getLibrary()]);
      setSettings(nextSettings);
      setSongs(library.songs);
      return library.songs;
    } catch (err) {
      setError(err instanceof Error ? err.message : "The library could not be loaded.");
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // "Play now" links here with ?song=<name>
    const wanted = new URLSearchParams(window.location.search).get("song");
    void refresh().then((loaded) => {
      if (!wanted || !loaded) return;
      if (loaded.some((song) => song.name === wanted)) setSelected(wanted);
      else setError(`"${wanted}" is not in the folder that is selected now.`);
    });
  }, [refresh]);

  return (
    <main className="min-h-screen bg-background">
      <AppHeader />
      <div className="max-w-5xl mx-auto px-4 py-8 space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold tracking-tight">Library</h1>
          <Button variant="outline" size="sm" onClick={refresh} disabled={loading}>
            <RefreshCw className={cn("h-3.5 w-3.5", loading && "animate-spin")} />
            Refresh
          </Button>
        </div>

        {settings && (
          <FolderPicker
            settings={settings}
            onChanged={(next) => {
              setSettings(next);
              setSelected(null);
              void refresh();
            }}
          />
        )}

        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}

        {loading && songs.length === 0 ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading songs…
          </p>
        ) : (
          <ul className="max-h-72 divide-y divide-border overflow-y-auto rounded-md border border-border">
            {songs.map((song) => (
              <li key={song.name}>
                <button
                  type="button"
                  onClick={() => {
                    setError(null);
                    setSelected(song.name);
                  }}
                  aria-current={song.name === selected}
                  className={cn(
                    "flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-accent",
                    song.name === selected && "bg-accent"
                  )}
                >
                  <Music className="h-4 w-4 shrink-0 text-primary" />
                  <span className="min-w-0 flex-1 truncate text-sm">{song.name}</span>
                </button>
              </li>
            ))}
            {!loading && !error && songs.length === 0 && (
              <li className="px-4 py-6 text-center text-sm text-muted-foreground">
                No songs in this folder yet.
              </li>
            )}
          </ul>
        )}

        {selected && (
          <section aria-label="Player" className="space-y-6">
            {/* The controls stay in view while the lyrics scroll */}
            <div className="sticky top-14 z-10 space-y-2 bg-background py-2">
              <h2 className="font-semibold">{selected}</h2>
              <KaraokePlayer key={selected} name={selected} />
            </div>
            <Lyrics key={`lyrics-${selected}`} name={selected} />
          </section>
        )}
      </div>
    </main>
  );
}
