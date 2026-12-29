import { NextRequest, NextResponse } from "next/server";
import type { VideoInfo } from "@/lib/types";
import { LINK_HELP, parseYouTubeLink } from "@/lib/youtube";

export async function GET(req: NextRequest) {
  const parsed = parseYouTubeLink(req.nextUrl.searchParams.get("url") ?? "");
  if (!parsed) {
    return NextResponse.json({ error: LINK_HELP }, { status: 400 });
  }

  // Used when YouTube gives no details, so a failed preview never blocks a job
  const info: VideoInfo = {
    ...parsed,
    title: `YouTube video ${parsed.id}`,
    channelName: "",
    thumbnailUrl: `https://i.ytimg.com/vi/${parsed.id}/hqdefault.jpg`,
  };

  try {
    const watchUrl = `https://www.youtube.com/watch?v=${parsed.id}`;
    const res = await fetch(
      `https://www.youtube.com/oembed?format=json&url=${encodeURIComponent(watchUrl)}`,
      { cache: "no-store", signal: AbortSignal.timeout(5000) }
    );
    if (res.status === 400 || res.status === 404) {
      return NextResponse.json({ error: "This video was not found on YouTube." }, { status: 404 });
    }
    if (res.ok) {
      const data = await res.json();
      info.title = data.title || info.title;
      info.channelName = data.author_name || "";
      info.thumbnailUrl = data.thumbnail_url || info.thumbnailUrl;
    }
  } catch {
    // Timeout or network problem: keep the fallback details
  }
  return NextResponse.json(info);
}
