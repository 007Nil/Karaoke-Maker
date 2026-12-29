import React from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { KaraokePlayer } from "@/components/KaraokePlayer";
import { StemPlayer } from "@/lib/stemPlayer";

const player = {
  load: jest.fn(),
  play: jest.fn(async () => void (player.playing = true)),
  pause: jest.fn(() => void (player.playing = false)),
  seek: jest.fn().mockResolvedValue(undefined),
  setMix: jest.fn(),
  dispose: jest.fn(),
  playing: false,
  position: 0,
  duration: 200,
};
jest.mock("@/lib/stemPlayer", () => ({ StemPlayer: jest.fn(() => player) }));

const show = async () => {
  let view!: ReturnType<typeof render>;
  await act(async () => {
    view = render(<KaraokePlayer name="Song" />);
  });
  return view;
};

describe("KaraokePlayer", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    localStorage.clear();
    player.playing = false;
    player.load.mockResolvedValue(undefined);
  });

  it("loads both tracks and plays with the singer off at first", async () => {
    await show();
    expect(player.load).toHaveBeenCalledWith({
      music: "/api/library/track?name=Song&track=music",
      vocals: "/api/library/track?name=Song&track=vocals",
    });
    expect((StemPlayer as jest.Mock).mock.calls[0][0]).toEqual({ music: 100, vocals: 0 });
    expect(screen.getByRole("button", { name: "Pause" })).toBeInTheDocument();
  });

  it("changes volumes live and remembers them for the next song", async () => {
    const { unmount } = await show();
    fireEvent.change(screen.getByLabelText("Singer volume"), { target: { value: "35" } });
    expect(player.setMix).toHaveBeenLastCalledWith({ music: 100, vocals: 35 });
    expect(player.play).toHaveBeenCalledTimes(1);
    unmount();
    expect(player.dispose).toHaveBeenCalled();
    await show();
    expect(screen.getByLabelText("Singer volume")).toHaveValue("35");
  });

  it("ignores damaged saved levels", async () => {
    localStorage.setItem("karaoke.levels", '{"music": 900}');
    await show();
    expect(screen.getByLabelText("Music volume")).toHaveValue("100");
  });

  it("pauses, continues and seeks", async () => {
    await show();
    await act(async () => void fireEvent.click(screen.getByRole("button", { name: "Pause" })));
    expect(player.pause).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Play" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Position"), { target: { value: "50" } });
    expect(player.seek).toHaveBeenCalledWith(50);
  });

  it("offers another try when loading fails", async () => {
    player.load.mockRejectedValueOnce(new Error("x"));
    await show();
    await act(async () => void fireEvent.click(screen.getByRole("button", { name: "Try again" })));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(player.load).toHaveBeenCalledTimes(2);
  });
});
