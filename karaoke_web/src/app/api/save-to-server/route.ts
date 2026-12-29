import { NextRequest, NextResponse } from "next/server";

const MP3_DOWNLOAD_URL = process.env.MP3_DOWNLOAD_URL ?? "http://localhost:8002";

/** Save a plain MP3 on the server. Karaoke songs are saved automatically. */
export async function POST(req: NextRequest) {
  const body = await req.json().catch(() => null);
  if (!body?.job_id || body.sub_path === undefined) {
    return NextResponse.json({ error: "Missing job_id or sub_path" }, { status: 400 });
  }

  try {
    const res = await fetch(`${MP3_DOWNLOAD_URL}/save/${encodeURIComponent(body.job_id)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sub_path: body.sub_path }),
    });
    const data = await res.json().catch(() => ({ error: "Invalid response from service" }));
    if (!res.ok) {
      return NextResponse.json({ error: data.detail ?? data.error ?? "Save failed" }, { status: res.status });
    }
    return NextResponse.json(data);
  } catch {
    return NextResponse.json({ error: "Could not reach service" }, { status: 502 });
  }
}
