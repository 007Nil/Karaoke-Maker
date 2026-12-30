import type {
  JobStatusResponse,
  Library,
  Mix,
  Settings,
  VideoInfo,
} from "./types";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error ?? "Something went wrong. Please try again.");
  return data as T;
}

function putJson<T>(url: string, body: unknown): Promise<T> {
  return requestJson<T>(url, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export const getVideoInfo = (url: string) =>
  requestJson<VideoInfo>(`/api/video?url=${encodeURIComponent(url)}`);

export const getSettings = () => requestJson<Settings>("/api/settings");

export const setFolder = (folder: string) => putJson<Settings>("/api/settings", { folder });

export const getLibrary = () => requestJson<Library>("/api/library");

export const getLyrics = (name: string) =>
  requestJson<{ lyrics: string }>(`/api/library/lyrics?name=${encodeURIComponent(name)}`);

// Ad blockers block URLs containing "/track?name=", so the path is "audio"
export const trackUrl = (name: string, track: keyof Mix) =>
  `/api/library/audio?name=${encodeURIComponent(name)}&track=${track}`;

export async function startMp3Download(videoUrl: string, videoTitle?: string): Promise<{ job_id: string }> {
  const res = await fetch("/api/download-mp3", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ video_url: videoUrl, video_title: videoTitle ?? "" }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error ?? "MP3 download failed");
  }
  return res.json();
}

export async function startKaraoke(videoUrl: string): Promise<{ job_id: string }> {
  const res = await fetch("/api/karaoke", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ video_url: videoUrl }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error ?? "Karaoke job failed to start");
  }
  return res.json();
}

export async function pollJobStatus(jobId: string): Promise<JobStatusResponse> {
  const res = await fetch(`/api/job/${jobId}`);
  if (!res.ok) throw new Error("Failed to fetch job status");
  return res.json();
}

export async function pollMp3Status(jobId: string): Promise<JobStatusResponse> {
  const res = await fetch(`/api/mp3-status/${jobId}`);
  if (!res.ok) throw new Error("Failed to fetch MP3 job status");
  return res.json();
}

export async function getConfig(): Promise<{ karaokeEnabled: boolean }> {
  const res = await fetch("/api/config");
  if (!res.ok) throw new Error("Failed to fetch config");
  return res.json();
}

export async function saveToServer(
  jobId: string,
  subPath: string,
): Promise<{ saved_to: string }> {
  const res = await fetch("/api/save-to-server", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ job_id: jobId, sub_path: subPath }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error ?? "Save to server failed");
  }
  return res.json();
}
