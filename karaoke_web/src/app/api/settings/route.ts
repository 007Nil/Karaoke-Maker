import { NextRequest, NextResponse } from "next/server";
import { proxyJson, putJson } from "@/lib/karaokeService";

export const dynamic = "force-dynamic";

export async function GET() {
  return proxyJson("/settings");
}

export async function PUT(req: NextRequest) {
  const body = await req.json().catch(() => null);
  if (typeof body?.folder !== "string") {
    return NextResponse.json({ error: "folder is required" }, { status: 400 });
  }
  return putJson("/settings", { folder: body.folder });
}
