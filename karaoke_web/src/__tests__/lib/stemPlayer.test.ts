import { StemPlayer } from "@/lib/stemPlayer";

const context = { currentTime: 0 };
const sources: { start: jest.Mock; stop: jest.Mock; onended: (() => void) | null }[] = [];
const gains: { value: number; setTargetAtTime: jest.Mock }[] = [];

beforeEach(async () => {
  context.currentTime = 0;
  sources.length = 0;
  gains.length = 0;
  global.fetch = jest.fn().mockResolvedValue({ ok: true, arrayBuffer: async () => new ArrayBuffer(0) });
  (global as unknown as { AudioContext: unknown }).AudioContext = jest.fn(() =>
    Object.assign(context, {
      destination: {},
      createGain: () => {
        const gain = { value: 1, setTargetAtTime: jest.fn() };
        gains.push(gain);
        return { connect: jest.fn(), gain };
      },
      createBufferSource: () => {
        const source = { connect: jest.fn(), disconnect: jest.fn(), start: jest.fn(), stop: jest.fn(), onended: null };
        sources.push(source);
        return source;
      },
      decodeAudioData: async () => ({ duration: 100 }),
      resume: () => Promise.resolve(),
    })
  );
});

async function create(onEnded = jest.fn()) {
  const player = new StemPlayer({ music: 80, vocals: 0 }, onEnded);
  await player.load({ music: "/m", vocals: "/v" });
  return player;
}

it("starts at the given levels and changes them while playing", async () => {
  const player = await create();
  expect(gains.map((gain) => gain.value)).toEqual([0.8, 0]);
  await player.play();
  player.setMix({ music: 80, vocals: 50 });
  expect(gains[1].setTargetAtTime).toHaveBeenCalledWith(0.5, expect.any(Number), expect.any(Number));
  expect(sources).toHaveLength(2); // the song was not restarted
});

it("starts both tracks at the same moment and continues after a pause", async () => {
  const player = await create();
  await player.play();
  expect(sources[0].start.mock.calls).toEqual(sources[1].start.mock.calls);
  context.currentTime = 10.05;
  player.pause();
  expect(player.position).toBeCloseTo(10);
  context.currentTime = 60;
  await player.play();
  expect(sources[2].start.mock.calls[0][1]).toBeCloseTo(10);
});

it("never plays two copies after quick seeks or clicks", async () => {
  const player = await create();
  await player.play();
  await Promise.all([player.seek(5), player.seek(9)]);
  await Promise.all([player.play(), player.play()]);
  const running = sources.filter((source) => source.stop.mock.calls.length === 0);
  expect(running).toHaveLength(2);
  running.forEach((source) => expect(source.start).toHaveBeenCalledWith(expect.any(Number), 9));
});

it("does not start when seeking while paused, and returns to the start at the end", async () => {
  const onEnded = jest.fn();
  const player = await create(onEnded);
  await player.seek(30);
  expect(player.playing).toBe(false);
  expect(player.position).toBe(30);
  await player.play();
  sources[0].onended?.();
  expect(onEnded).toHaveBeenCalled();
  expect(player.position).toBe(0);
});
