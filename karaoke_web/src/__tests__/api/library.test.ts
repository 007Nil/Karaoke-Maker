/** @jest-environment node */
import { NextRequest } from "next/server";
import { GET as getLyrics } from "@/app/api/library/lyrics/route";
import { GET as getTrack } from "@/app/api/library/audio/route";
import { GET as getJob } from "@/app/api/job/[id]/route";
import { PUT as putSettings } from "@/app/api/settings/route";

const mockFetch = jest.fn();
global.fetch = mockFetch;

const request = (path: string, init?: { method?: string; body?: string; headers?: Record<string, string> }) =>
  new NextRequest(`http://localhost:3000${path}`, init);

describe("karaoke service routes", () => {
  beforeEach(() => mockFetch.mockReset());

  it("passes the full job status on", async () => {
    const status = { status: "done", library_name: "S" };
    mockFetch.mockResolvedValue({ ok: true, json: async () => status });
    const res = await getJob(request("/api/job/1"), { params: { id: "1" } });
    expect(await res.json()).toEqual(status);
    expect(mockFetch.mock.calls[0][1].cache).toBe("no-store");
  });

  it("passes tracks and lyrics on with the exact song name", async () => {
    mockFetch.mockResolvedValue({ ok: true, body: null, headers: new Headers({ "content-length": "0" }) });
    const track = await getTrack(request("/api/library/audio?name=a%26b&track=vocals"));
    expect(mockFetch.mock.calls[0][0]).toMatch(/\/library\/track\?name=a%26b&track=vocals$/);
    expect(track.headers.get("content-type")).toBe("audio/mpeg");

    mockFetch.mockResolvedValue({ ok: true, json: async () => ({ lyrics: "la" }) });
    const lyrics = await getLyrics(request("/api/library/lyrics?name=a%26b"));
    expect(mockFetch.mock.calls[1][0]).toMatch(/\/library\/lyrics\?name=a%26b$/);
    expect(await lyrics.json()).toEqual({ lyrics: "la" });
  });

  it("returns 404 for an unknown song", async () => {
    mockFetch.mockResolvedValue({ ok: false, status: 404 });
    expect((await getTrack(request("/api/library/audio?name=x&track=music"))).status).toBe(404);
  });

  it("handles an unreachable service and bad input", async () => {
    mockFetch.mockRejectedValue(new Error("down"));
    const put = (body: string) => putSettings(request("/api/settings", { method: "PUT", body }));
    expect((await put(JSON.stringify({ folder: "x" }))).status).toBe(502);
    expect((await put("{}")).status).toBe(400);
  });
});
