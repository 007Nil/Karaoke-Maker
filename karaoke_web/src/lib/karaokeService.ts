import { NextResponse } from "next/server";

export const KARAOKE_URL = process.env.KARAOKE_URL ?? "http://localhost:8003";

/** Call the karaoke service and pass its JSON on, with errors as `{ error }`. */
export async function proxyJson(path: string, init?: RequestInit): Promise<NextResponse> {
  try {
    const upstream = await fetch(`${KARAOKE_URL}${path}`, { cache: "no-store", ...init });
    const data = await upstream.json();
    if (!upstream.ok) {
      const error = typeof data?.detail === "string" ? data.detail : "The request was not accepted";
      return NextResponse.json({ error }, { status: upstream.status });
    }
    return NextResponse.json(data);
  } catch {
    return NextResponse.json({ error: "Could not reach the karaoke service" }, { status: 502 });
  }
}

export async function putJson(path: string, body: unknown): Promise<NextResponse> {
  return proxyJson(path, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}
