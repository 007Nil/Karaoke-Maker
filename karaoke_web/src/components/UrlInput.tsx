"use client";

import { FormEvent, useState } from "react";
import { Link2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { LINK_HELP, parseYouTubeLink } from "@/lib/youtube";

interface UrlInputProps {
  onSubmit: (url: string) => void;
  isLoading?: boolean;
}

export function UrlInput({ onSubmit, isLoading = false }: UrlInputProps) {
  const [url, setUrl] = useState("");
  const [invalid, setInvalid] = useState(false);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const parsed = parseYouTubeLink(url);
    setInvalid(!parsed);
    if (parsed) onSubmit(parsed.link);
  }

  return (
    <form onSubmit={handleSubmit} className="w-full max-w-2xl space-y-2">
      <div className="flex gap-2">
        <Input
          placeholder="Paste a YouTube or YouTube Music link…"
          value={url}
          onChange={(e) => {
            setUrl(e.target.value);
            setInvalid(false);
          }}
          disabled={isLoading}
          className="h-11 text-base"
          aria-label="YouTube link"
          aria-invalid={invalid}
        />
        <Button type="submit" size="lg" className="h-11" disabled={isLoading || !url.trim()}>
          <Link2 className="h-4 w-4" />
          {isLoading ? "Loading…" : "Load"}
        </Button>
      </div>
      {invalid && (
        <p role="alert" className="text-sm text-destructive">
          {LINK_HELP}
        </p>
      )}
    </form>
  );
}
