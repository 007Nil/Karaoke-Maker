import { NextRequest, NextResponse } from "next/server";
import { KARAOKE_URL } from "@/lib/karaokeService";

export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  try {
    const upstream = await fetch(`${KARAOKE_URL}/library/track${req.nextUrl.search}`, {
      cache: "no-store",
      signal: req.signal,
    });
    if (!upstream.ok) {
      return NextResponse.json({ error: "Song not found" }, { status: upstream.status });
    }
    const headers = new Headers({ "Content-Type": "audio/mpeg" });
    const length = upstream.headers.get("content-length");
    if (length) headers.set("Content-Length", length);
    return new NextResponse(upstream.body, { headers });
  } catch {
    return NextResponse.json({ error: "Could not reach the karaoke service" }, { status: 502 });
  }
}
