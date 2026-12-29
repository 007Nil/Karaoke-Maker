"use client";

import { useEffect, useState } from "react";
import { Music2 } from "lucide-react";
import { AppHeader } from "@/components/AppHeader";
import { UrlInput } from "@/components/UrlInput";
import { VideoCard } from "@/components/VideoCard";
import { getConfig, getVideoInfo } from "@/lib/api";
import type { VideoInfo } from "@/lib/types";

export default function HomePage() {
  const [video, setVideo] = useState<VideoInfo | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [karaokeEnabled, setKaraokeEnabled] = useState(true);

  useEffect(() => {
    getConfig().then((cfg) => setKaraokeEnabled(cfg.karaokeEnabled)).catch(() => {});
  }, []);

  async function handleSubmit(url: string) {
    setLoading(true);
    setError(null);
    try {
      setVideo(await getVideoInfo(url));
    } catch (err) {
      setVideo(null);
      setError(err instanceof Error ? err.message : "The link could not be loaded.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen bg-background">
      <AppHeader />

      <div className="max-w-7xl mx-auto px-4 py-8 space-y-8">
        {!video && (
          <div className="text-center py-12 space-y-4">
            <div className="flex justify-center">
              <div className="bg-primary/10 rounded-2xl p-4">
                <Music2 className="h-12 w-12 text-primary" />
              </div>
            </div>
            <h1 className="text-4xl font-bold tracking-tight">Make Any Song a Karaoke Track</h1>
            <p className="text-muted-foreground text-lg max-w-md mx-auto">
              Paste a link, then sing along with your own music and singer volume.
            </p>
          </div>
        )}

        <div className="flex justify-center">
          <UrlInput onSubmit={handleSubmit} isLoading={loading} />
        </div>

        {error && (
          <p role="alert" className="text-center text-destructive text-sm">
            {error}
          </p>
        )}

        {video && (
          <div className="mx-auto max-w-md">
            {/* The key gives each link its own job state */}
            <VideoCard key={video.link} video={video} karaokeEnabled={karaokeEnabled} />
          </div>
        )}
      </div>
    </main>
  );
}
