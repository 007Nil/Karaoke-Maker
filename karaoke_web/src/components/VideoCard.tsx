"use client";

import { useState } from "react";
import Image from "next/image";
import { Download, Music } from "lucide-react";
import { startKaraoke, startMp3Download } from "@/lib/api";
import type { VideoInfo } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter } from "@/components/ui/card";
import { KaraokeStatusModal } from "./KaraokeStatusModal";

interface VideoCardProps {
  video: VideoInfo;
  karaokeEnabled?: boolean;
}

export function VideoCard({ video, karaokeEnabled = true }: VideoCardProps) {
  const [karaokeJobId, setKaraokeJobId] = useState<string | null>(null);
  const [karaokeOpen, setKaraokeOpen] = useState(false);
  const [mp3JobId, setMp3JobId] = useState<string | null>(null);
  const [mp3Open, setMp3Open] = useState(false);
  const [mp3Loading, setMp3Loading] = useState(false);
  const [karaokeLoading, setKaraokeLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleMp3() {
    setMp3Loading(true);
    setError(null);
    try {
      const { job_id } = await startMp3Download(video.link, video.title);
      setMp3JobId(job_id);
      setMp3Open(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The download could not start.");
    } finally {
      setMp3Loading(false);
    }
  }

  async function handleKaraoke() {
    setKaraokeLoading(true);
    setError(null);
    try {
      const { job_id } = await startKaraoke(video.link);
      setKaraokeJobId(job_id);
      setKaraokeOpen(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The karaoke job could not start.");
    } finally {
      setKaraokeLoading(false);
    }
  }

  return (
    <>
      <Card className="flex flex-col overflow-hidden h-full transition-shadow hover:shadow-lg hover:shadow-primary/10">
        <div className="relative aspect-video w-full">
          <Image
            src={video.thumbnailUrl}
            alt={video.title}
            fill
            className="object-cover"
            sizes="(max-width: 768px) 100vw, 448px"
          />
        </div>

        {/* Content */}
        <CardContent className="flex-1 pt-3">
          <h3
            className="text-sm font-semibold leading-snug line-clamp-2 mb-1"
            title={video.title}
          >
            {video.title}
          </h3>
          {video.channelName && (
            <p className="text-xs text-muted-foreground truncate">{video.channelName}</p>
          )}
          {error && (
            <p role="alert" className="text-xs text-destructive mt-1">
              {error}
            </p>
          )}
        </CardContent>

        {/* Actions */}
        <CardFooter className="gap-2 flex-wrap pt-0">
          <Button
            variant="outline"
            size="sm"
            className="flex-1"
            onClick={handleMp3}
            disabled={mp3Loading}
          >
            <Download className="h-3.5 w-3.5" />
            {mp3Loading ? "…" : "MP3"}
          </Button>
          {karaokeEnabled && (
            <Button
              size="sm"
              className="flex-1"
              onClick={handleKaraoke}
              disabled={karaokeLoading}
            >
              <Music className="h-3.5 w-3.5" />
              Karaoke
            </Button>
          )}
        </CardFooter>
      </Card>

      {mp3JobId && (
        <KaraokeStatusModal
          jobId={mp3JobId}
          videoTitle={video.title}
          open={mp3Open}
          onOpenChange={setMp3Open}
          mode="mp3"
        />
      )}

      {karaokeJobId && (
        <KaraokeStatusModal
          jobId={karaokeJobId}
          videoTitle={video.title}
          open={karaokeOpen}
          onOpenChange={setKaraokeOpen}
        />
      )}
    </>
  );
}
