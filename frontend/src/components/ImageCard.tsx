import type { ReactNode } from "react";
import type { ImageItem } from "../types";
import { imageThumbUrl } from "../api";

export default function ImageCard({
  image,
  selected = false,
  onOpen,
  onToggleSelect,
  actions,
}: {
  image: ImageItem;
  selected?: boolean;
  onOpen: () => void;
  onToggleSelect?: () => void;
  actions?: ReactNode;
}) {
  return (
    <div className="group surface relative overflow-hidden transition hover:-translate-y-0.5 hover:shadow-lg">
      <button onClick={onOpen} className="block w-full text-left">
        <div className="image-shell relative aspect-[4/3] overflow-hidden bg-sand">
          <img
            src={imageThumbUrl(image.id)}
            alt={image.title || "Reaction photo"}
            loading="lazy"
            className="h-full w-full object-cover transition duration-500 group-hover:scale-[1.03]"
          />
          {image.is_demo && (
            <span className="absolute left-2 top-2 rounded-full bg-ink/80 px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-white">
              Demo
            </span>
          )}
          {image.status === "pending_review" && (
            <span className="absolute right-2 top-2 rounded-full bg-amber-300 px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-ink">
              Review
            </span>
          )}
        </div>
        <div className="p-3">
          <p className="line-clamp-2 text-sm font-medium leading-snug">{image.title || "Untitled image"}</p>
          <div className="mt-2 flex flex-wrap gap-1">
            {image.tags.slice(0, 3).map((tag) => (
              <span key={`${tag.id}-${tag.name}`} className="rounded-full bg-black/5 px-2 py-1 text-[10px] font-medium text-ink/60">
                {tag.name}
              </span>
            ))}
          </div>
        </div>
      </button>
      {onToggleSelect && (
        <button
          onClick={onToggleSelect}
          className={`absolute right-2 bottom-2 z-10 rounded-full border px-3 py-1.5 text-xs font-semibold shadow-sm ${
            selected ? "border-ink bg-ink text-white" : "border-black/10 bg-white/90 text-ink"
          }`}
        >
          {selected ? "Selected" : "Select"}
        </button>
      )}
      {actions && <div className="flex flex-wrap gap-2 border-t border-black/5 px-3 py-2.5">{actions}</div>}
    </div>
  );
}
