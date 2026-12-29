"use client";

import { useEffect, useState } from "react";
import { ExternalLink } from "lucide-react";
import { getLyrics } from "@/lib/api";

/** Lyrics of one song. Give it a `key` per song. */
export function Lyrics({ name }: { name: string }) {
  const [lyrics, setLyrics] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getLyrics(name)
      .then((data) => active && setLyrics(data.lyrics))
      .catch(() => active && setLyrics(""));
    return () => {
      active = false;
    };
  }, [name]);

  // The lookup can take a while, so the Google link is there from the start
  return (
    <section aria-label="Lyrics" className="space-y-4 text-center">
      {lyrics ? (
        <p className="whitespace-pre-line text-xl leading-relaxed">{lyrics}</p>
      ) : (
        <p className="text-sm text-muted-foreground">
          {lyrics === null ? "Looking for lyrics…" : "No lyrics found for this song."}
        </p>
      )}
      <a
        href={`https://www.google.com/search?q=${encodeURIComponent(`${name} lyrics`)}`}
        target="_blank"
        rel="noreferrer"
        className="inline-flex items-center gap-1 text-sm text-primary hover:underline"
      >
        Search lyrics on Google
        <ExternalLink className="h-3.5 w-3.5" />
      </a>
    </section>
  );
}
