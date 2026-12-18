export type ImageStatus = "pending_review" | "approved" | "rejected" | "error";

export type Tag = {
  id: number;
  name: string;
  kind: string;
  score: number | null;
  source: string;
};

export type ImageItem = {
  id: number;
  filename: string;
  thumb_path: string | null;
  source_provider: string;
  source_url: string | null;
  page_url: string | null;
  title: string | null;
  license: string | null;
  attribution: string | null;
  width: number | null;
  height: number | null;
  format: string | null;
  bytes: number | null;
  content_hash: string;
  phash: string | null;
  caption: string | null;
  safety: string | null;
  is_demo: boolean;
  discovered_at: string;
  status: ImageStatus;
  error: string | null;
  vision_source: string | null;
  created_at: string;
  tags: Tag[];
  thumb_url: string;
  file_url: string;
};

export type Category = {
  id: number;
  name: string;
  description: string;
  queries: string[];
  position: number;
  image_count: number;
};

export type Job = {
  id: number;
  type: string;
  status: string;
  options: Record<string, unknown>;
  stats: Record<string, number>;
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
};

export type Provider = {
  id: number;
  name: string;
  kind: string;
  enabled: boolean;
  config: Record<string, unknown>;
  created_at: string;
};

export type Selection = {
  id: number;
  created_at: string;
  target: string;
  sent_at: string | null;
  images: ImageItem[];
};

export type Settings = {
  vision_provider: string;
  providers: Provider[];
  counts: Record<string, number>;
  data_dir: string;
  image_dir: string;
  thumb_dir: string;
  max_image_bytes: number;
  min_side: number;
};
