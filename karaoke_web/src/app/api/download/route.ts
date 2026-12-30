import { NextRequest, NextResponse } from "next/server";

const MP3_DOWNLOAD_URL = process.env.MP3_DOWNLOAD_URL ?? "http://localhost:8002";

/** Plain MP3 downloads. Karaoke tracks are served by /api/library/audio. */
export async function GET(req: NextRequest) {
  const jobId = req.nextUrl.searchParams.get("job_id");
  if (!jobId) {
    return NextResponse.json({ error: "job_id is required" }, { status: 400 });
  }

  try {
    const upstream = await fetch(`${MP3_DOWNLOAD_URL}/file/${encodeURIComponent(jobId)}`, { cache: "no-store" });
    if (!upstream.ok) {
      const err = await upstream.json().catch(() => ({}));
      return NextResponse.json({ error: err.detail ?? "File not available" }, { status: upstream.status });
    }
    return new NextResponse(upstream.body, {
      headers: {
        "Content-Type": upstream.headers.get("content-type") ?? "audio/mpeg",
        "Content-Disposition":
          upstream.headers.get("content-disposition") ?? `attachment; filename="${jobId}.mp3"`,
      },
    });
  } catch {
    return NextResponse.json({ error: "Internal error" }, { status: 500 });
  }
}
