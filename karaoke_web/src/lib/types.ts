export interface VideoInfo {
  id: string;
  title: string;
  link: string;
  thumbnailUrl: string;
  channelName: string;
}

/** Volume levels in percent, 0-100. */
export interface Mix {
  music: number;
  vocals: number;
}

export interface Song {
  name: string;
  saved_at: number;
}

export interface Library {
  folder_path: string;
  songs: Song[];
}

export interface Settings {
  folder: string;
  base_path: string;
  folder_path: string;
  folders: string[];
  writable: boolean;
}

export type JobStatus =
  | "queued"
  | "downloading"
  | "extracting"
  | "separating"
  | "encoding"
  | "done"
  | "error";

export interface JobStatusResponse {
  job_id: string;
  status: JobStatus;
  progress_message: string;
  error: string | null;
  library_name?: string | null;
}
