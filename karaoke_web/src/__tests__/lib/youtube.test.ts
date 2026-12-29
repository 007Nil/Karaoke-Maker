import { parseYouTubeLink } from "@/lib/youtube";

const ID = "dQw4w9WgXcQ";

describe("parseYouTubeLink", () => {
  it.each([
    `https://www.youtube.com/watch?v=${ID}`,
    `http://youtube.com/watch?v=${ID}`,
    `https://m.youtube.com/watch?v=${ID}&t=42s`,
    `  youtube.com/watch?v=${ID}  `,
    `https://youtu.be/${ID}?si=abc`,
    `https://music.youtube.com/watch?v=${ID}&list=RD1&si=x`,
    `https://www.youtube.com/shorts/${ID}`,
    `https://www.youtube.com/live/${ID}`,
    `https://www.youtube.com/embed/${ID}`,
    `https://www.youtube.com/watch?v=${ID}&list=PL123&index=2`,
  ])("accepts %s", (url) => {
    expect(parseYouTubeLink(url)).toEqual({
      id: ID,
      link: `https://www.youtube.com/watch?v=${ID}`,
    });
  });

  it.each([
    "",
    "some song name",
    ID,
    "https://www.youtube.com/playlist?list=PL123",
    "https://music.youtube.com/playlist?list=PL123",
    "https://www.youtube.com/@channel",
    "https://www.youtube.com/watch?v=short",
    `https://youtube.com.evil.com/watch?v=${ID}`,
    `https://evil.com/watch?v=${ID}`,
    `javascript:alert("${ID}")`,
  ])("rejects %s", (url) => {
    expect(parseYouTubeLink(url)).toBeNull();
  });
});
