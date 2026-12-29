import Link from "next/link";
import { Library, Music2 } from "lucide-react";

export function AppHeader() {
  return (
    <header className="border-b border-border bg-card/50 backdrop-blur-sm sticky top-0 z-10">
      <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between gap-3">
        <Link href="/" className="flex items-center gap-3">
          <Music2 className="h-6 w-6 text-primary shrink-0" />
          <span className="font-bold text-lg tracking-tight">Karaoke Maker</span>
        </Link>
        <Link
          href="/library"
          className="flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground"
        >
          <Library className="h-4 w-4" />
          Library
        </Link>
      </div>
    </header>
  );
}
