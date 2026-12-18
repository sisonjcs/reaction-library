import type { Category, ImageItem, Job, Provider, Selection, Settings } from "./types";

const token = new URLSearchParams(window.location.search).get("token") || "";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) headers.set("X-Token", token);
  const response = await fetch(`/api${path}`, { ...options, headers });
  if (response.status === 401) {
    throw new Error("This session needs a fresh link. Open the URL from the launcher.");
  }
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const payload = await response.json();
      if (payload?.detail) detail = payload.detail;
    } catch {
      // Keep the status-based message.
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<unknown>("/health"),
  categories: () => request<Category[]>("/categories"),
  createCategory: (payload: { name: string; description: string; queries: string[] }) =>
    request<Category>("/categories", { method: "POST", body: JSON.stringify(payload) }),
  updateCategory: (id: number, payload: { name: string; description: string; queries: string[] }) =>
    request<Category>(`/categories/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteCategory: (id: number) => request<{ ok: boolean }>(`/categories/${id}`, { method: "DELETE" }),
  images: (params: { status: string; q?: string; category?: string; limit?: number; offset?: number }) => {
    const search = new URLSearchParams({ status: params.status });
    if (params.q) search.set("q", params.q);
    if (params.category) search.set("category", params.category);
    if (params.limit) search.set("limit", String(params.limit));
    if (params.offset) search.set("offset", String(params.offset));
    return request<{ items: ImageItem[]; total: number }>(`/images?${search.toString()}`);
  },
  image: (id: number) => request<ImageItem>(`/images/${id}`),
  approve: (id: number) => request<ImageItem>(`/images/${id}/approve`, { method: "POST" }),
  reject: (id: number) => request<ImageItem>(`/images/${id}/reject`, { method: "POST" }),
  updateTags: (id: number, payload: { add?: string[]; remove?: string[] }) =>
    request<ImageItem>(`/images/${id}/tags`, { method: "PATCH", body: JSON.stringify(payload) }),
  jobs: () => request<Job[]>("/jobs"),
  startIngest: (payload: { per_query?: number; max_new?: number; category_ids?: number[]; provider_ids?: number[] }) =>
    request<Job>("/ingest", { method: "POST", body: JSON.stringify(payload) }),
  job: (id: number) => request<Job>(`/jobs/${id}`),
  createSelection: (imageIds: number[]) =>
    request<{ id: number; token: string; image_ids: number[] }>("/selections", {
      method: "POST",
      body: JSON.stringify({ image_ids: imageIds }),
    }),
  selection: (id: number) => request<Selection>(`/selections/${id}`),
  settings: () => request<Settings>("/settings"),
};

export function imageThumbUrl(id: number): string {
  return `/api/images/${id}/thumb${token ? `?token=${encodeURIComponent(token)}` : ""}`;
}

export function imageFileUrl(id: number): string {
  return `/api/images/${id}/file${token ? `?token=${encodeURIComponent(token)}` : ""}`;
}

export function phoneUrl(selectionId?: number): string {
  const base = `${window.location.origin}/?token=${encodeURIComponent(token)}`;
  return selectionId ? `${base}&selection=${selectionId}` : base;
}
