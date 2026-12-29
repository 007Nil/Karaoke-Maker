const YOUTUBE_HOSTS = new Set(["youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"]);
const SHORT_HOST = "youtu.be";

export const LINK_HELP = "Paste a link to a single YouTube video or YouTube Music song.";

export interface YouTubeLink {
  id: string;
  /** Clean link without playlist, time or tracking parameters. */
  link: string;
}

export function parseYouTubeLink(input: string): YouTubeLink | null {
  const text = input.trim();
  let url: URL;
  try {
    url = new URL(/^https?:\/\//i.test(text) ? text : `https://${text}`);
  } catch {
    return null;
  }

  const [first, second] = url.pathname.split("/").filter(Boolean);
  let id: string | null | undefined;
  if (url.hostname === SHORT_HOST) {
    id = first;
  } else if (YOUTUBE_HOSTS.has(url.hostname)) {
    if (first === "watch") id = url.searchParams.get("v");
    else if (["shorts", "live", "embed"].includes(first)) id = second;
  }
  if (!id || !/^[A-Za-z0-9_-]{11}$/.test(id)) return null;

  return { id, link: `https://www.youtube.com/watch?v=${id}` };
}
