import React from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { UrlInput } from "@/components/UrlInput";

describe("UrlInput", () => {
  it("submits a clean link", async () => {
    const onSubmit = jest.fn();
    render(<UrlInput onSubmit={onSubmit} />);
    await userEvent.type(screen.getByLabelText("YouTube link"), "youtu.be/dQw4w9WgXcQ?si=x{Enter}");
    expect(onSubmit).toHaveBeenCalledWith("https://www.youtube.com/watch?v=dQw4w9WgXcQ");
  });

  it("explains what to paste when the link is wrong", async () => {
    const onSubmit = jest.fn();
    render(<UrlInput onSubmit={onSubmit} />);
    await userEvent.type(screen.getByLabelText("YouTube link"), "some song{Enter}");
    expect(onSubmit).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent(/single YouTube video/);
  });

  it("is disabled while loading", () => {
    render(<UrlInput onSubmit={jest.fn()} isLoading />);
    expect(screen.getByLabelText("YouTube link")).toBeDisabled();
    expect(screen.getByRole("button")).toBeDisabled();
  });
});
