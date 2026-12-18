import { useEffect, useState } from "react";
import { api, imageFileUrl } from "../api";
import type { ImageItem } from "../types";
import Modal from "./Modal";

function formatBytes(value: number | null) {
  if (!value) return "—";
  const units = ["B", "KB", "MB", "GB"];
  let size = value;
  let unit = 0;
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024;
    unit += 1;
  }
  return `${size.toFixed(unit === 0 ? 0 : 1)} ${units[unit]}`;
}

export default function DetailPanel({
  image,
  onClose,
  onApprove,
  onReject,
  onSelect,
  selected,
  onTagsChanged,
}: {
  image: ImageItem;
  onClose: () => void;
  onApprove: (id: number) => Promise<void>;
  onReject: (id: number) => Promise<void>;
  onSelect: (id: number) => void;
  selected: boolean;
  onTagsChanged: (image: ImageItem) => void;
}) {
  const [current, setCurrent] = useState(image);
  const [newTag, setNewTag] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setCurrent(image);
    setError(null);
    setNewTag("");
  }, [image]);

  async function addTag() {
    if (!newTag.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await api.updateTags(current.id, { add: [newTag.trim()] });
      setCurrent(updated);
      onTagsChanged(updated);
      setNewTag("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add tag");
    } finally {
      setBusy(false);
    }
  }

  async function removeTag(name: string) {
    setBusy(true);
    setError(null);
    try {
      const updated = await api.updateTags(current.id, { remove: [name] });
      setCurrent(updated);
      onTagsChanged(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove tag");
    } finally {
      setBusy(false);
    }
  }

  const pending = current.status === "pending_review";

  return (
    <Modal title="Image details" onClose={onClose} wide>
      <div className="grid gap-5 sm:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <div>
          <div className="image-shell overflow-hidden rounded-xl bg-sand">
            <img src={imageFileUrl(current.id)} alt={current.title || "Reaction photo"} className="max-h-[520px] w-full object-cover" />
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <a href={imageFileUrl(current.id)} target="_blank" rel="noreferrer" className="btn-secondary px-3 py-2 text-xs">
              Open full image
            </a>
            {pending ? (
              <button onClick={() => onApprove(current.id)} disabled={busy} className="btn-primary px-3 py-2 text-xs">
                Approve
              </button>
            ) : current.status === "approved" ? (
              <button onClick={() => onSelect(current.id)} disabled={busy} className={`px-3 py-2 text-xs ${selected ? "btn-primary" : "btn-secondary"}`}>
                {selected ? "Selected" : "Select"}
              </button>
            ) : null}
            <button onClick={onClose} className="btn-ghost px-3 py-2 text-xs">
              Close
            </button>
          </div>
        </div>

        <div className="min-w-0 space-y-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-xl font-semibold leading-tight">{current.title || "Untitled image"}</h3>
              {current.is_demo && <span className="rounded-full bg-ink/80 px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-white">Demo</span>}
              {current.status === "pending_review" && <span className="rounded-full bg-amber-300 px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-ink">Review</span>}
              {current.status === "error" && <span className="rounded-full bg-red-100 px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-red-800">Error</span>}
            </div>
            {current.caption && <p className="mt-2 text-sm leading-relaxed text-ink/65">{current.caption}</p>}
          </div>

          <div className="grid grid-cols-2 gap-2 text-xs">
            <Info label="Source" value={current.source_provider} />
            <Info label="Status" value={current.status} />
            <Info label="Dimensions" value={current.width && current.height ? `${current.width} × ${current.height}` : "—"} />
            <Info label="File" value={formatBytes(current.bytes)} />
            <Info label="Vision" value={current.vision_source || "—"} />
            <Info label="Safety" value={current.safety || "—"} />
          </div>

          {current.error && <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{current.error}</p>}
          {current.safety === "review" && <p className="rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-900">This image was flagged for manual review.</p>}

          <div>
            <p className="label">Tags</p>
            <div className="flex flex-wrap gap-1.5">
              {current.tags.map((tag) => (
                <span key={`${tag.id}-${tag.name}`} className="inline-flex items-center gap-1 rounded-full bg-black/5 py-1 pl-2.5 pr-1 text-xs text-ink/70">
                  {tag.name}
                  <button
                    onClick={() => removeTag(tag.name)}
                    disabled={busy}
                    className="flex h-5 w-5 items-center justify-center rounded-full text-ink/40 hover:bg-black/10 hover:text-ink"
                    aria-label={`Remove tag ${tag.name}`}
                  >
                    ×
                  </button>
                </span>
              ))}
              {current.tags.length === 0 && <span className="text-xs text-ink/40">No tags yet.</span>}
            </div>
            <div className="mt-2 flex gap-2">
              <input
                className="field"
                value={newTag}
                onChange={(event) => setNewTag(event.target.value)}
                placeholder="Add a tag"
                onKeyDown={(event) => {
                  if (event.key === "Enter") void addTag();
                }}
              />
              <button onClick={addTag} disabled={busy || !newTag.trim()} className="btn-secondary shrink-0 px-3">
                Add
              </button>
            </div>
          </div>

          <div className="rounded-xl bg-paper p-3 text-xs leading-relaxed text-ink/60">
            <p className="font-semibold text-ink/80">Provenance</p>
            <p className="mt-1">License: {current.license || "unknown"}</p>
            {current.attribution && <p className="mt-1">Attribution: {current.attribution}</p>}
            {current.page_url && (
              <p className="mt-1 break-all">
                Source: <span className="underline">{current.page_url}</span>
              </p>
            )}
          </div>
        </div>
      </div>
    </Modal>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-paper px-3 py-2">
      <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-ink/40">{label}</p>
      <p className="mt-1 truncate font-medium text-ink/80">{value}</p>
    </div>
  );
}
