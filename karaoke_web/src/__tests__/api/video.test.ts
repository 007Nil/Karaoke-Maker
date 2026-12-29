/** @jest-environment node */
import { NextRequest } from "next/server";
import { GET } from "@/app/api/video/route";

const ID = "dQw4w9WgXcQ";
const mockFetch = jest.fn();
global.fetch = mockFetch;

const get = (url: string) =>
  GET(new NextRequest(`http://localhost:3000/api/video?url=${encodeURIComponent(url)}`));

describe("GET /api/video", () => {
  beforeEach(() => mockFetch.mockReset());

  it("returns video details and only contacts YouTube", async () => {
    mockFetch.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ title: "Song", author_name: "Artist", thumbnail_url: "https://t/x.jpg" }),
    });
    const res = await get(`https://music.youtube.com/watch?v=${ID}&list=abc`);
    expect(await res.json()).toEqual({
      id: ID,
      link: `https://www.youtube.com/watch?v=${ID}`,
      title: "Song",
      channelName: "Artist",
      thumbnailUrl: "https://t/x.jpg",
    });
    expect(mockFetch.mock.calls[0][0]).toBe(
      `https://www.youtube.com/oembed?format=json&url=${encodeURIComponent(`https://www.youtube.com/watch?v=${ID}`)}`
    );
  });

  it("rejects other links without contacting anything", async () => {
    expect((await get("https://evil.com/x")).status).toBe(400);
    expect(mockFetch).not.toHaveBeenCalled();
  });

  it.each([400, 404])("returns 404 when YouTube answers %s", async (status) => {
    mockFetch.mockResolvedValue({ ok: false, status });
    expect((await get(`https://youtu.be/${ID}`)).status).toBe(404);
  });

  it("falls back to basic details when the lookup fails", async () => {
    for (const setup of [
      () => mockFetch.mockResolvedValue({ ok: false, status: 401 }),
      () => mockFetch.mockRejectedValue(new Error("timeout")),
    ]) {
      setup();
      const res = await get(`https://youtu.be/${ID}`);
      expect(res.status).toBe(200);
      expect((await res.json()).title).toContain(ID);
    }
  });
});
