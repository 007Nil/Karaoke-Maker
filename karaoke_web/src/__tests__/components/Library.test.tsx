import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import LibraryPage from "@/app/library/page";

jest.mock("@/components/KaraokePlayer", () => ({
  KaraokePlayer: ({ name }: { name: string }) => <div>playing {name}</div>,
}));
jest.mock("@/lib/api", () => ({
  getLibrary: jest.fn(),
  getLyrics: jest.fn(),
  getSettings: jest.fn(),
  setFolder: jest.fn(),
}));
import { getLibrary, getLyrics, getSettings, setFolder } from "@/lib/api";

const settings = {
  folder: "",
  base_path: "/home/me/Karaoke",
  folder_path: "/home/me/Karaoke",
  folders: ["Party"],
  writable: true,
};

describe("LibraryPage", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    window.history.replaceState(null, "", "/library");
    (getSettings as jest.Mock).mockResolvedValue(settings);
    (getLibrary as jest.Mock).mockResolvedValue({
      folder_path: settings.folder_path,
      songs: [{ name: "First", saved_at: 2 }, { name: "Second", saved_at: 1 }],
    });
    (getLyrics as jest.Mock).mockResolvedValue({ lyrics: "" });
  });

  it("plays a song and shows its lyrics", async () => {
    (getLyrics as jest.Mock).mockResolvedValue({ lyrics: "line one\nline two" });
    render(<LibraryPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Second" }));
    expect(screen.getByText("playing Second")).toBeInTheDocument();
    expect(await screen.findByText(/line one/)).toBeInTheDocument();
    expect(getLyrics).toHaveBeenCalledWith("Second");
  });

  it("links to Google when there are no lyrics", async () => {
    render(<LibraryPage />);
    fireEvent.click(await screen.findByRole("button", { name: "First" }));
    expect(await screen.findByText(/no lyrics found/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /google/i })).toHaveAttribute(
      "href",
      "https://www.google.com/search?q=First%20lyrics"
    );
  });

  it("already links to Google while the lookup is running", async () => {
    (getLyrics as jest.Mock).mockReturnValue(new Promise(() => {}));
    render(<LibraryPage />);
    fireEvent.click(await screen.findByRole("button", { name: "First" }));
    expect(screen.getByText(/looking for lyrics/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /google/i })).toBeInTheDocument();
  });

  it("opens the song from the link", async () => {
    window.history.replaceState(null, "", "/library?song=Second");
    render(<LibraryPage />);
    expect(await screen.findByText("playing Second")).toBeInTheDocument();
  });

  it("explains when the linked song is in another folder", async () => {
    window.history.replaceState(null, "", "/library?song=Gone");
    render(<LibraryPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent('"Gone" is not in the folder');
  });

  it("changes the save folder and reloads", async () => {
    (setFolder as jest.Mock).mockResolvedValue({ ...settings, folder: "Party" });
    render(<LibraryPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Change" }));
    fireEvent.click(screen.getByRole("button", { name: "Party" }));
    await waitFor(() => expect(getLibrary).toHaveBeenCalledTimes(2));
    expect(setFolder).toHaveBeenCalledWith("Party");
  });

  it("shows why a folder was refused", async () => {
    (setFolder as jest.Mock).mockRejectedValue(new Error("The folder must be inside /home/me/Karaoke"));
    render(<LibraryPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Change" }));
    fireEvent.change(screen.getByLabelText("Folder name"), { target: { value: "/etc" } });
    fireEvent.click(screen.getByRole("button", { name: "Use folder" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("must be inside");
  });
});
