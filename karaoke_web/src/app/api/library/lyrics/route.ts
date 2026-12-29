import { NextRequest } from "next/server";
import { proxyJson } from "@/lib/karaokeService";

export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  return proxyJson(`/library/lyrics${req.nextUrl.search}`);
}
