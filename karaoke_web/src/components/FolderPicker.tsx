"use client";

import { FormEvent, useState } from "react";
import { Check, Copy, Folder } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { setFolder } from "@/lib/api";
import type { Settings } from "@/lib/types";

interface FolderPickerProps {
  settings: Settings;
  onChanged: (settings: Settings) => void;
}

export function FolderPicker({ settings, onChanged }: FolderPickerProps) {
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [copied, setCopied] = useState(false);

  async function choose(folder: string) {
    setSaving(true);
    setError(null);
    try {
      onChanged(await setFolder(folder));
      setEditing(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The folder could not be changed.");
    } finally {
      setSaving(false);
    }
  }

  async function copyPath() {
    try {
      await navigator.clipboard.writeText(settings.folder_path);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard needs localhost or HTTPS; the path is still visible to select
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void choose(value);
  }

  return (
    <section className="rounded-md border border-border bg-card p-4 space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Folder className="h-4 w-4 text-primary shrink-0" />
        <span className="text-sm text-muted-foreground">Songs are saved in</span>
        <code className="text-sm break-all">{settings.folder_path}</code>
        <Button variant="ghost" size="sm" onClick={copyPath} aria-label="Copy folder path">
          {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            setValue(settings.folder);
            setError(null);
            setEditing((open) => !open);
          }}
        >
          {editing ? "Cancel" : "Change"}
        </Button>
      </div>

      {!settings.writable && (
        <p role="alert" className="text-sm text-destructive">
          This folder cannot be written to, so new songs cannot be saved.
        </p>
      )}

      {editing && (
        <form onSubmit={handleSubmit} className="space-y-3">
          <div className="flex flex-wrap gap-2">
            {["", ...settings.folders].map((folder) => (
              <Button
                key={folder}
                type="button"
                size="sm"
                variant={folder === settings.folder ? "secondary" : "outline"}
                disabled={saving}
                onClick={() => choose(folder)}
              >
                {folder || "Main folder"}
              </Button>
            ))}
          </div>
          <div className="flex gap-2">
            <Input
              value={value}
              onChange={(e) => setValue(e.target.value)}
              placeholder="Or type a folder, for example Party/2026"
              aria-label="Folder name"
              disabled={saving}
            />
            <Button type="submit" disabled={saving}>
              Use folder
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">
            Any folder inside {settings.base_path}. New folders are created. Existing songs are not moved.
          </p>
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
        </form>
      )}
    </section>
  );
}
