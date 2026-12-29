import { NextResponse } from "next/server";

// Without this, Next.js would bake in the value from build time
export const dynamic = "force-dynamic";

export async function GET() {
  return NextResponse.json({ karaokeEnabled: process.env.KARAOKE_ENABLED !== "false" });
}
