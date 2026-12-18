import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { api } from "./api";
import CategoriesPanel from "./components/CategoriesPanel";
import DetailPanel from "./components/DetailPanel";
import ImageCard from "./components/ImageCard";
import IngestPanel from "./components/IngestPanel";
import PhonePanel from "./components/PhonePanel";
import SelectionView from "./components/SelectionView";
import type { Category, ImageItem, Job, Selection, Settings } from "./types";

type View = "library" | "review" | "settings" | "selection";

const initialSelectionId = Number(new URLSearchParams(window.location.search).get("selection") || 0);
const hasToken = Boolean(new URLSearchParams(window.location.search).get("token"));

export default function App() {
  const [view, setView] = useState<View>(initialSelectionId > 0 ? "selection" : "library");
  const [categories, setCategories] = useState<Category[]>([]);
  const [images, setImages] = useState<ImageItem[]>([]);
  const [review, setReview] = useState<ImageItem[]>([]);
  const [total, setTotal] = useState(0);
  const [reviewTotal, setReviewTotal] = useState(0);
  const [query, setQuery] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [settings, setSettings] = useState<Settings | null>(null);
  const [detail, setDetail] = useState<ImageItem | null>(null);
  const [selection, setSelection] = useState<Selection | null>(null);
  const [selectionId, setSelectionId] = useState<number | null>(initialSelectionId > 0 ? initialSelectionId : null);
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
  const [activeJob, setActiveJob] = useState<Job | null>(null);
  const [startingIngest, setStartingIngest] = useState(false);
  const [ingestOpen, setIngestOpen] = useState(false);
  const [categoriesOpen, setCategoriesOpen] = useState(false);
  const [phoneOpen, setPhoneOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const toastTimer = useRef<number | null>(null);

  function showToast(message: string) {
    setToast(message);
    if (toastTimer.current) window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(null), 4500);
  }

  useEffect(() => {
    return () => {
      if (toastTimer.current) window.clearTimeout(toastTimer.current);
    };
  }, []);

  useEffect(() => {
    if (!hasToken) return;
    setLoading(true);
    setError(null);
    void (async () => {
      try {
        const [nextCategories, nextSettings] = await Promise.all([api.categories(), api.settings()]);
        setCategories(nextCategories);
        setSettings(nextSettings);
        if (initialSelectionId > 0) {
          const nextSelection = await api.selection(initialSelectionId);
          setSelection(nextSelection);
          setSelectionId(nextSelection.id);
          setView("selection");
        } else {
          const [library, pending] = await Promise.all([
            api.images({ status: "approved", limit: 48 }),
            api.images({ status: "pending_review", limit: 200 }),
          ]);
          setImages(library.items);
          setTotal(library.total);
          setReview(pending.items);
          setReviewTotal(pending.total);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load the library.");
      } finally {
        setLoading(false);
      }
    })();
  }, [hasToken]);

  useEffect(() => {
    if (!hasToken || view !== "library" || initialSelectionId > 0) return;
    const timer = window.setTimeout(async () => {
      try {
        const data = await api.images({
          status: "approved",
          q: query || undefined,
          category: categoryFilter || undefined,
          limit: 48,
        });
        setImages(data.items);
        setTotal(data.total);
        setError(null);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load images.");
      }
    }, 220);
    return () => window.clearTimeout(timer);
  }, [view, query, categoryFilter, hasToken]);

  async function refreshReview() {
    try {
      const data = await api.images({ status: "pending_review", limit: 200 });
      setReview(data.items);
      setReviewTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not refresh review.");
    }
  }

  async function handleStartIngest() {
    setStartingIngest(true);
    setActiveJob(null);
    setError(null);
    try {
      const job = await api.startIngest({ per_query: 12, max_new: 240 });
      setActiveJob(job);
      const jobId = job.id;
      const poll = async () => {
        try {
          const updated = await api.job(jobId);
          setActiveJob(updated);
          if (updated.status === "queued" || updated.status === "running") {
            window.setTimeout(poll, 1500);
            return;
          }
          setStartingIngest(false);
          await refreshReview();
          if (updated.status === "completed") {
            const added = updated.stats.added ?? 0;
            showToast(
              added > 0
                ? `Discovery finished: ${added} new ${added === 1 ? "candidate" : "candidates"} added.`
                : "Discovery finished: no new candidates.",
            );
          } else {
            showToast(`Discovery failed: ${updated.error || "unknown error"}`);
          }
        } catch (err) {
          setStartingIngest(false);
          showToast(err instanceof Error ? err.message : "Could not read job status.");
        }
      };
      poll();
    } catch (err) {
      setStartingIngest(false);
      setError(err instanceof Error ? err.message : "Could not start discovery.");
    }
  }

  async function approve(imageId: number) {
    try {
      await api.approve(imageId);
      setReview((current) => current.filter((image) => image.id !== imageId));
      setDetail((current) => (current?.id === imageId ? null : current));
      showToast("Approved.");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not approve image.");
    }
  }

  async function reject(imageId: number) {
    try {
      await api.reject(imageId);
      setReview((current) => current.filter((image) => image.id !== imageId));
      setDetail((current) => (current?.id === imageId ? null : current));
      showToast("Rejected.");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not reject image.");
    }
  }

  function toggleSelect(id: number) {
    setSelectedIds((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function clearSelection() {
    setSelectedIds(new Set());
  }

  async function sendSelection() {
    if (selectedIds.size === 0) return;
    try {
      const created = await api.createSelection([...selectedIds]);
      const full = await api.selection(created.id);
      setSelection(full);
      setSelectionId(full.id);
      setSelectedIds(new Set());
      const url = new URL(window.location.href);
      url.searchParams.set("selection", String(full.id));
      window.history.replaceState({}, "", url.toString());
      setView("selection");
      showToast("Selection ready. Open it on the iPhone to save the photos.");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not create selection.");
    }
  }

  function exitSelection() {
    setSelection(null);
    setSelectionId(null);
    setSelectedIds(new Set());
    const url = new URL(window.location.href);
    url.searchParams.delete("selection");
    window.history.replaceState({}, "", url.toString());
    setView("library");
    void api.images({ status: "approved", limit: 48 }).then((data) => {
      setImages(data.items);
      setTotal(data.total);
    }).catch(() => undefined);
  }

  async function updateTags(updated: ImageItem) {
    setDetail(updated);
    setReview((current) => current.map((image) => (image.id === updated.id ? updated : image)));
  }

  if (!hasToken) {
    return (
      <div className="grid min-h-screen place-items-center px-5">
        <div className="surface max-w-md p-6">
          <p className="eyebrow">Reaction Library</p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight">Open the app from its launcher link</h1>
          <p className="mt-2 text-sm leading-relaxed text-ink/60">
            The local server uses a token to keep the library private on your network. Run start.ps1 and use the PC or phone
            URL it prints. If you already have a link, open it fully rather than copying only the domain.
          </p>
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="grid min-h-screen place-items-center px-5">
        <div className="w-full max-w-sm">
          <div className="h-8 w-44 animate-pulse rounded-full bg-black/10" />
          <div className="mt-4 h-4 w-full animate-pulse rounded bg-black/10" />
          <div className="mt-2 h-4 w-2/3 animate-pulse rounded bg-black/10" />
          <div className="mt-6 grid grid-cols-2 gap-3">
            <div className="h-24 animate-pulse rounded-2xl bg-black/10" />
            <div className="h-24 animate-pulse rounded-2xl bg-black/10" />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen pb-20 lg:pb-0">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-64 flex-col border-r border-black/5 bg-white/70 p-5 lg:flex">
        <div className="flex items-center gap-3">
          <div className="grid h-10 w-10 place-items-center rounded-2xl bg-ink text-sm font-semibold text-paper">RL</div>
          <div>
            <p className="text-sm font-semibold tracking-tight">Reaction Library</p>
            <p className="text-xs text-ink/45">Local curation</p>
          </div>
        </div>
        <nav className="mt-8 space-y-1">
          <NavButton active={view === "library"} onClick={() => setView("library")}>Library</NavButton>
          <NavButton active={view === "review"} onClick={() => setView("review")} badge={reviewTotal}>
            Review
          </NavButton>
          <NavButton active={view === "settings"} onClick={() => setView("settings")}>
            Settings
          </NavButton>
        </nav>
        <div className="mt-auto rounded-2xl bg-paper p-4">
          <p className="text-sm font-medium">Local and private</p>
          <p className="mt-1 text-xs leading-relaxed text-ink/50">
            Images stay on this computer. The phone only receives the selections you choose.
          </p>
        </div>
      </aside>

      <div className="lg:pl-64">
        <header className="sticky top-0 z-30 border-b border-black/5 bg-paper/90 backdrop-blur lg:hidden">
          <div className="flex items-center justify-between gap-3 px-4 py-3">
            <div className="flex items-center gap-2">
              <div className="grid h-9 w-9 place-items-center rounded-xl bg-ink text-xs font-semibold text-paper">RL</div>
              <p className="text-sm font-semibold tracking-tight">Reaction Library</p>
            </div>
            <div className="flex gap-1">
              <button onClick={() => setPhoneOpen(true)} className="btn-ghost h-9 px-3 text-xs">
                Phone
              </button>
              <button onClick={() => setCategoriesOpen(true)} className="btn-ghost h-9 px-3 text-xs">
                Categories
              </button>
            </div>
          </div>
        </header>

        <main className="mx-auto max-w-7xl px-4 py-5 sm:px-6 lg:px-8 lg:py-8">
          {error && (
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-red-50 px-4 py-3 text-sm text-red-800 ring-1 ring-red-900/10">
              <span>{error}</span>
              <button onClick={() => setError(null)} className="btn-ghost px-3 py-1 text-xs">
                Dismiss
              </button>
            </div>
          )}

          {view === "library" && (
            <>
              <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
                <div>
                  <p className="eyebrow">Library</p>
                  <h1 className="mt-1 text-3xl font-semibold tracking-tight sm:text-4xl">Reaction photos</h1>
                  <p className="mt-1 text-sm text-ink/55">
                    {total} approved {total === 1 ? "photo" : "photos"}
                    {reviewTotal > 0 ? ` · ${reviewTotal} waiting for review` : ""}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button onClick={() => setCategoriesOpen(true)} className="btn-secondary">
                    Categories
                  </button>
                  <button onClick={() => setIngestOpen(true)} className="btn-primary">
                    Ingest
                  </button>
                </div>
              </div>

              <div className="mb-4 flex flex-col gap-2 sm:flex-row">
                <input
                  className="field flex-1"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Search captions, tags, or sources..."
                  aria-label="Search library"
                />
                <select
                  className="field sm:w-64"
                  value={categoryFilter}
                  onChange={(event) => setCategoryFilter(event.target.value)}
                  aria-label="Filter by category"
                >
                  <option value="">All categories</option>
                  {categories.map((category) => (
                    <option key={category.id} value={category.name}>
                      {category.name}
                    </option>
                  ))}
                </select>
              </div>

              {images.length === 0 ? (
                <div className="surface px-6 py-16 text-center">
                  <div className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-paper text-xl">◎</div>
                  <h2 className="mt-4 text-lg font-semibold">{query || categoryFilter ? "No matching photos" : "Your library is empty"}</h2>
                  <p className="mx-auto mt-1 max-w-md text-sm text-ink/55">
                    {query || categoryFilter
                      ? "Try a different search or clear the filters."
                      : "Run discovery to collect reaction photos, then review the candidates before they enter the library."}
                  </p>
                  <div className="mt-5 flex justify-center gap-2">
                    {query || categoryFilter ? (
                      <button
                        className="btn-secondary"
                        onClick={() => {
                          setQuery("");
                          setCategoryFilter("");
                        }}
                      >
                        Clear filters
                      </button>
                    ) : (
                      <button onClick={() => setIngestOpen(true)} className="btn-primary">
                        Start ingestion
                      </button>
                    )}
                  </div>
                </div>
              ) : (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                  {images.map((image) => (
                    <ImageCard
                      key={image.id}
                      image={image}
                      selected={selectedIds.has(image.id)}
                      onOpen={() => setDetail(image)}
                      onToggleSelect={() => toggleSelect(image.id)}
                    />
                  ))}
                </div>
              )}

              {selectedIds.size > 0 && (
                <div className="fixed inset-x-3 bottom-4 z-40 mx-auto max-w-2xl rounded-2xl bg-ink p-3 text-white shadow-soft sm:inset-x-auto sm:right-6">
                  <div className="flex items-center justify-between gap-3">
                    <p className="text-sm">
                      <span className="font-semibold">{selectedIds.size}</span> selected
                    </p>
                    <div className="flex gap-2">
                      <button onClick={clearSelection} className="rounded-full px-3 py-2 text-xs font-medium text-white/70 hover:bg-white/10">
                        Clear
                      </button>
                      <button
                        onClick={sendSelection}
                        disabled={selectedIds.size === 0}
                        className="rounded-full bg-paper px-4 py-2 text-xs font-semibold text-ink"
                      >
                        Send / Save selection
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </>
          )}

          {view === "review" && (
            <>
              <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
                <div>
                  <p className="eyebrow">Review</p>
                  <h1 className="mt-1 text-3xl font-semibold tracking-tight sm:text-4xl">Before they enter the library</h1>
                  <p className="mt-1 text-sm text-ink/55">
                    {reviewTotal} pending {reviewTotal === 1 ? "candidate" : "candidates"}. Approve only what you want to keep.
                  </p>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => setCategoriesOpen(true)} className="btn-secondary">
                    Categories
                  </button>
                  <button onClick={() => setIngestOpen(true)} className="btn-primary">
                    New ingestion
                  </button>
                </div>
              </div>

              {review.length === 0 ? (
                <div className="surface px-6 py-16 text-center">
                  <p className="text-lg font-semibold">Nothing waiting for review</p>
                  <p className="mx-auto mt-1 max-w-md text-sm text-ink/55">
                    New candidates appear here after discovery. You can also start a new ingestion.
                  </p>
                  <button onClick={() => setIngestOpen(true)} className="btn-primary mt-5">
                    Start ingestion
                  </button>
                </div>
              ) : (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                  {review.map((image) => (
                    <ImageCard
                      key={image.id}
                      image={image}
                      onOpen={() => setDetail(image)}
                      actions={
                        <>
                          <button onClick={() => approve(image.id)} className="btn-primary px-3 py-1.5 text-xs">
                            Approve
                          </button>
                          <button onClick={() => reject(image.id)} className="btn-danger px-3 py-1.5 text-xs">
                            Reject
                          </button>
                        </>
                      }
                    />
                  ))}
                </div>
              )}
            </>
          )}

          {view === "settings" && (
            <div>
              <div className="mb-5">
                <p className="eyebrow">Settings</p>
                <h1 className="mt-1 text-3xl font-semibold tracking-tight sm:text-4xl">Library and local setup</h1>
                <p className="mt-1 text-sm text-ink/55">
                  Counts, sources, and the paths used by the local app.
                </p>
              </div>

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Stat label="Approved" value={settings?.counts.approved ?? 0} />
                <Stat label="Pending review" value={settings?.counts.pending_review ?? 0} />
                <Stat label="Rejected" value={settings?.counts.rejected ?? 0} />
                <Stat label="Errors" value={settings?.counts.errors ?? 0} />
              </div>

              <div className="surface mt-4 p-5">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <h2 className="font-semibold">Vision provider</h2>
                    <p className="mt-1 text-sm text-ink/60">
                      Current: <span className="font-medium text-ink">{settings?.vision_provider ?? "—"}</span>. Set VISION_PROVIDER=transformers
                      to enable local captioning and CLIP embeddings; otherwise the app uses the built-in heuristic fallback.
                    </p>
                  </div>
                  <button onClick={() => setPhoneOpen(true)} className="btn-secondary shrink-0">
                    Phone link
                  </button>
                </div>
              </div>

              <div className="surface mt-4 overflow-hidden">
                <div className="border-b border-black/5 px-5 py-4">
                  <h2 className="font-semibold">Providers</h2>
                </div>
                <div className="divide-y divide-black/5">
                  {(settings?.providers ?? []).map((provider) => (
                    <div key={provider.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 text-sm">
                      <div>
                        <p className="font-medium">{provider.name}</p>
                        <p className="text-xs text-ink/50">{provider.kind}</p>
                      </div>
                      <span className={`rounded-full px-2 py-1 text-xs font-medium ${provider.enabled ? "bg-emerald-100 text-emerald-800" : "bg-black/5 text-ink/45"}`}>
                        {provider.enabled ? "Enabled" : "Disabled"}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="surface mt-4 p-5">
                <h2 className="font-semibold">Storage</h2>
                <div className="mt-2 grid gap-1 text-xs text-ink/60 sm:grid-cols-2">
                  <p className="break-all">Data: {settings?.data_dir ?? "—"}</p>
                  <p className="break-all">Images: {settings?.image_dir ?? "—"}</p>
                  <p className="break-all">Thumbs: {settings?.thumb_dir ?? "—"}</p>
                  <p>Min side: {settings?.min_side ?? 512}px</p>
                </div>
              </div>

              <div className="mt-4 flex flex-wrap gap-2">
                <button onClick={() => setCategoriesOpen(true)} className="btn-secondary">
                  Manage categories
                </button>
                <button onClick={() => setIngestOpen(true)} className="btn-primary">
                  New ingestion
                </button>
              </div>
            </div>
          )}

          {view === "selection" && selection && (
            <SelectionView selection={selection} onExit={exitSelection} onToast={showToast} />
          )}
        </main>

        <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-black/5 bg-white/95 backdrop-blur lg:hidden">
          <div className="grid grid-cols-3">
            <MobileNav active={view === "library" || view === "selection"} onClick={() => exitSelection()}>
              Library
            </MobileNav>
            <MobileNav active={view === "review"} onClick={() => setView("review")} badge={reviewTotal}>
              Review
            </MobileNav>
            <MobileNav active={view === "settings"} onClick={() => setView("settings")}>
              Settings
            </MobileNav>
          </div>
        </nav>
      </div>

      <IngestPanel open={ingestOpen} onClose={() => setIngestOpen(false)} onStart={handleStartIngest} job={activeJob} busy={startingIngest} />
      <CategoriesPanel open={categoriesOpen} onClose={() => setCategoriesOpen(false)} onChange={() => { void loadCategories(); void loadSettings(); }} />
      <PhonePanel open={phoneOpen} onClose={() => setPhoneOpen(false)} selectionId={selectionId} />

      {detail && (
        <DetailPanel
          image={detail}
          onClose={() => setDetail(null)}
          onApprove={approve}
          onReject={reject}
          onSelect={(id) => toggleSelect(id)}
          selected={selectedIds.has(detail.id)}
          onTagsChanged={updateTags}
        />
      )}

      {toast && (
        <div className="fixed bottom-24 left-1/2 z-[60] w-[calc(100%-2rem)] max-w-md -translate-x-1/2 rounded-full bg-ink px-4 py-3 text-center text-sm text-white shadow-soft lg:bottom-6">
          {toast}
        </div>
      )}
    </div>
  );

  async function loadCategories() {
    try {
      setCategories(await api.categories());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load categories.");
    }
  }

  async function loadSettings() {
    try {
      setSettings(await api.settings());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load settings.");
    }
  }
}

function NavButton({
  active,
  onClick,
  children,
  badge,
}: {
  active: boolean;
  onClick: () => void;
  children: ReactNode;
  badge?: number;
}) {
  return (
    <button
      onClick={onClick}
      className={`flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition ${
        active ? "bg-ink text-white" : "text-ink/70 hover:bg-black/5"
      }`}
    >
      {children}
      {badge ? <span className={`rounded-full px-2 py-0.5 text-xs ${active ? "bg-white/20 text-white" : "bg-black/10 text-ink/60"}`}>{badge}</span> : null}
    </button>
  );
}

function MobileNav({
  active,
  onClick,
  children,
  badge,
}: {
  active: boolean;
  onClick: () => void;
  children: ReactNode;
  badge?: number;
}) {
  return (
    <button
      onClick={onClick}
      className={`flex flex-col items-center justify-center gap-0.5 py-3 text-[11px] font-medium ${
        active ? "text-ink" : "text-ink/45"
      }`}
    >
      {children}
      {badge ? <span className="rounded-full bg-ink/10 px-2 text-[10px] font-semibold text-ink/70">{badge}</span> : null}
    </button>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="surface p-4">
      <p className="eyebrow">{label}</p>
      <p className="mt-2 text-3xl font-semibold tracking-tight">{value}</p>
    </div>
  );
}
