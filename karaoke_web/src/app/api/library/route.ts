import { proxyJson } from "@/lib/karaokeService";

export const dynamic = "force-dynamic";

export async function GET() {
  return proxyJson("/library");
}
