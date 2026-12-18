import { useEffect, useState } from "react";
import { api } from "../api";
import type { Category } from "../types";
import Modal from "./Modal";

export default function CategoriesPanel({
  open,
  onClose,
  onChange,
}: {
  open: boolean;
  onClose: () => void;
  onChange: () => void;
}) {
  const [categories, setCategories] = useState<Category[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [queries, setQueries] = useState("");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setCategories(await api.categories());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load categories");
    }
  }

  useEffect(() => {
    if (open) {
      setError(null);
      setName("");
      setDescription("");
      setQueries("");
      setEditingId(null);
      void load();
    }
  }, [open]);

  async function add() {
    if (!name.trim()) {
      setError("Give the category a name.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.createCategory({
        name: name.trim(),
        description: description.trim(),
        queries: queries.split("\n").map((entry) => entry.trim()).filter(Boolean),
      });
      setName("");
      setDescription("");
      setQueries("");
      await load();
      onChange();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add category");
    } finally {
      setBusy(false);
    }
  }

  async function saveRename() {
    if (!editingId || !name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const current = categories.find((category) => category.id === editingId);
      if (!current) return;
      await api.updateCategory(editingId, {
        name: name.trim(),
        description: current.description,
        queries: current.queries,
      });
      setEditingId(null);
      await load();
      onChange();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not rename category");
    } finally {
      setBusy(false);
    }
  }

  async function remove(category: Category) {
    if (!window.confirm(`Remove "${category.name}"? Image associations with this category will be removed.`)) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteCategory(category.id);
      await load();
      onChange();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove category");
    } finally {
      setBusy(false);
    }
  }

  if (!open) return null;

  return (
    <Modal title="Reaction categories" onClose={onClose} wide>
      <div className="grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
        <div className="space-y-3">
          <p className="eyebrow">Existing categories</p>
          {categories.map((category) => (
            <div key={category.id} className="flex flex-wrap items-center gap-2 rounded-xl bg-white p-3 ring-1 ring-black/5">
              {editingId === category.id ? (
                <input
                  autoFocus
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  className="field flex-1"
                />
              ) : (
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{category.name}</p>
                  <p className="truncate text-xs text-ink/50">{category.image_count} approved/associated images</p>
                </div>
              )}
              {editingId === category.id ? (
                <>
                  <button onClick={saveRename} disabled={busy} className="btn-secondary px-3 py-1.5 text-xs">
                    Save
                  </button>
                  <button onClick={() => setEditingId(null)} className="btn-ghost px-3 py-1.5 text-xs">
                    Cancel
                  </button>
                </>
              ) : (
                <>
                  <button onClick={() => { setEditingId(category.id); setName(category.name); }} className="btn-ghost px-3 py-1.5 text-xs">
                    Rename
                  </button>
                  <button onClick={() => remove(category)} disabled={busy} className="btn-ghost px-3 py-1.5 text-xs text-red-700">
                    Remove
                  </button>
                </>
              )}
            </div>
          ))}
        </div>

        <div className="space-y-3">
          <p className="eyebrow">{editingId ? "Rename category" : "Add a category"}</p>
          <label className="block">
            <span className="label">Name</span>
            <input className="field" value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Laugh / funny" />
          </label>
          {!editingId && (
            <>
              <label className="block">
                <span className="label">Description</span>
                <textarea className="field min-h-[70px] resize-y" value={description} onChange={(event) => setDescription(event.target.value)} placeholder="What kind of reaction belongs here?" />
              </label>
              <label className="block">
                <span className="label">Search queries, one per line</span>
                <textarea className="field min-h-[110px] resize-y" value={queries} onChange={(event) => setQueries(event.target.value)} placeholder={"funny reaction meme face\nlaughing meme photo"} />
              </label>
            </>
          )}
          <button onClick={editingId ? saveRename : add} disabled={busy} className="btn-primary w-full">
            {busy ? "Working..." : editingId ? "Save changes" : "Add category"}
          </button>
          <p className="text-xs leading-relaxed text-ink/45">
            Categories are multi-label on images. Removing a category removes its tag associations but leaves the images in the library.
          </p>
        </div>
      </div>

      {error && <p className="mt-4 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
    </Modal>
  );
}
