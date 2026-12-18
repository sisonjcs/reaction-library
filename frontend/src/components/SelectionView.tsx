import { useState } from "react";
import type { ImageItem, Selection } from "../types";
import { imageFileUrl, imageThumbUrl } from "../api";

export default function SelectionView({
  selection,
  onExit,
  onToast,
}: {
  selection: Selection;
  onExit: () => void;
  onToast: (message: string) => void;
}) {
  const [busyId, setBusyId] = useState<number | null>(null);

  async function shareImage(image: ImageItem) {
    setBusyId(image.id);
    try {
      const response = await fetch(imageFileUrl(image.id));
      if (!response.ok) throw new Error("Could not load image");
      const blob = await response.blob();
      const file = new File([blob], `reaction-${image.id}.webp`, { type: blob.type || "image/webp" });
      if (navigator.canShare?.({ files: [file] })) {
        try {
          await navigator.share({ files: [file], title: image.title || "Reaction" });
          return;
        } catch (shareError) {
          if (shareError instanceof DOMException && shareError.name === "AbortError") return;
        }
      }
      window.open(imageFileUrl(image.id), "_blank", "noopener");
      onToast("Opened the image. Use Share → Save Image, or long-press the image and choose Save to Photos.");
    } catch {
      window.open(imageFileUrl(image.id), "_blank", "noopener");
      onToast("Opened the image. Use Share → Save Image, or long-press the image and choose Save to Photos.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="mx-auto min-h-screen max-w-6xl px-4 py-6 pb-24 sm:px-6 lg:px-8">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="eyebrow">Selection {selection.id}</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight">Save to Photos</h1>
          <p className="mt-1 text-sm text-ink/60">
            {selection.images.length} {selection.images.length === 1 ? "image" : "images"} · {new Date(selection.created_at).toLocaleString()}
          </p>
        </div>
        <button onClick={onExit} className="btn-secondary self-start sm:self-auto">
          Back to library
        </button>
      </div>

      <div className="mt-5 rounded-2xl bg-amber-50 p-4 text-sm leading-relaxed text-amber-950 ring-1 ring-amber-900/10">
        <p className="font-semibold">How to save each photo</p>
        <p className="mt-1">
          Use <strong>Share → Save Image</strong>, or open the image and long-press it, then choose <strong>Save to Photos</strong>.
          iOS does not reliably save multiple images to Photos from a web page in one action, so save them one at a time.
        </p>
      </div>

      {selection.images.length === 0 ? (
        <div className="surface mt-6 p-10 text-center">
          <p className="font-medium">This selection has no images.</p>
          <button onClick={onExit} className="btn-secondary mt-4">
            Back to library
          </button>
        </div>
      ) : (
        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {selection.images.map((image) => (
            <div key={image.id} className="surface overflow-hidden">
              <a href={imageFileUrl(image.id)} target="_blank" rel="noreferrer" className="image-shell block aspect-[4/3] overflow-hidden bg-sand">
                <img src={imageThumbUrl(image.id)} alt={image.title || "Reaction photo"} className="h-full w-full object-cover" />
              </a>
              <div className="space-y-2 p-3">
                <p className="line-clamp-2 text-sm font-medium">{image.title || "Untitled image"}</p>
                <div className="flex flex-wrap gap-2">
                  <a href={imageFileUrl(image.id)} target="_blank" rel="noreferrer" className="btn-secondary px-3 py-1.5 text-xs">
                    Open
                  </a>
                  <button onClick={() => shareImage(image)} disabled={busyId === image.id} className="btn-primary px-3 py-1.5 text-xs">
                    {busyId === image.id ? "Opening..." : "Share / Save"}
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <p className="mt-6 text-center text-xs text-ink/40">
        Need the link again? Use “Phone” in the app and copy the selection link.
      </p>
    </div>
  );
}
