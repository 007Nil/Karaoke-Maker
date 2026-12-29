import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { VideoCard } from "@/components/VideoCard";
import type { VideoInfo } from "@/lib/types";

// Mock next/image
jest.mock("next/image", () => ({
  __esModule: true,
  // eslint-disable-next-line @next/next/no-img-element, jsx-a11y/alt-text
  default: (props: React.ImgHTMLAttributes<HTMLImageElement>) => <img {...props} />,
}));

// Mock api functions
jest.mock("@/lib/api", () => ({
  startMp3Download: jest.fn(),
  startKaraoke: jest.fn(),
}));

import { startMp3Download, startKaraoke } from "@/lib/api";

const mockVideo: VideoInfo = {
  id: "abc123",
  title: "Test Song Title",
  link: "https://www.youtube.com/watch?v=abc123",
  thumbnailUrl: "https://i.ytimg.com/vi/abc123/hqdefault.jpg",
  channelName: "Test Channel",
};

describe("VideoCard", () => {
  beforeEach(() => jest.clearAllMocks());

  it("renders video title and channel", () => {
    render(<VideoCard video={mockVideo} />);
    expect(screen.getByText("Test Song Title")).toBeInTheDocument();
    expect(screen.getByText("Test Channel")).toBeInTheDocument();
  });

  it("renders MP3 and Karaoke buttons", () => {
    render(<VideoCard video={mockVideo} />);
    expect(screen.getByRole("button", { name: /mp3/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /karaoke/i })).toBeInTheDocument();
  });

  it("calls startMp3Download when MP3 button clicked", async () => {
    (startMp3Download as jest.Mock).mockResolvedValue({ job_id: "mp3_job_1" });
    render(<VideoCard video={mockVideo} />);
    fireEvent.click(screen.getByRole("button", { name: /mp3/i }));
    await waitFor(() => {
      expect(startMp3Download).toHaveBeenCalledWith(mockVideo.link, mockVideo.title);
    });
  });

  it("calls startKaraoke and opens modal when Karaoke button clicked", async () => {
    (startKaraoke as jest.Mock).mockResolvedValue({ job_id: "kar_job_1" });
    render(<VideoCard video={mockVideo} />);
    fireEvent.click(screen.getByRole("button", { name: /karaoke/i }));
    await waitFor(() => {
      expect(startKaraoke).toHaveBeenCalledWith(mockVideo.link);
      expect(screen.getByText(/karaoke generation/i)).toBeInTheDocument();
    });
  });

  it("shows why a karaoke job could not start", async () => {
    (startKaraoke as jest.Mock).mockRejectedValue(new Error("Cannot write to /x"));
    render(<VideoCard video={mockVideo} />);
    fireEvent.click(screen.getByRole("button", { name: /karaoke/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Cannot write to /x");
  });
});
