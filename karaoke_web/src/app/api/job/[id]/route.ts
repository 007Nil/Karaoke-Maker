import { NextRequest } from "next/server";
import { proxyJson } from "@/lib/karaokeService";

export async function GET(_req: NextRequest, { params }: { params: { id: string } }) {
  return proxyJson(`/status/${encodeURIComponent(params.id)}`);
}
