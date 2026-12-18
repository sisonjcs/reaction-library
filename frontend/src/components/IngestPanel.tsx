import type { Job } from "../types";
import Modal from "./Modal";

export default function IngestPanel({
  open,
  onClose,
  onStart,
  job,
  busy,
}: {
  open: boolean;
  onClose: () => void;
  onStart: () => void;
  job: Job | null;
  busy: boolean;
}) {
  if (!open) return null;
  const running = job?.status === "running" || job?.status === "queued" || busy;

  return (
    <Modal title="Discover reaction photos" onClose={onClose} wide>
      <div className="space-y-5">
        <p className="text-sm leading-relaxed text-ink/65">
          Search the connected sources for the starter reaction categories. Results are downloaded, checked, deduplicated,
          and analyzed locally before they reach review. Nothing is approved automatically.
        </p>

        <div className="grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl bg-white p-4 ring-1 ring-black/5">
            <p className="eyebrow">Categories</p>
            <p className="mt-2 text-2xl font-semibold">10</p>
            <p className="mt-1 text-xs text-ink/50">Editable reaction buckets</p>
          </div>
          <div className="rounded-xl bg-white p-4 ring-1 ring-black/5">
            <p className="eyebrow">Sources</p>
            <p className="mt-2 text-2xl font-semibold">2</p>
            <p className="mt-1 text-xs text-ink/50">Openverse and offline demo seeds</p>
          </div>
          <div className="rounded-xl bg-white p-4 ring-1 ring-black/5">
            <p className="eyebrow">First pass</p>
            <p className="mt-2 text-2xl font-semibold">240</p>
            <p className="mt-1 text-xs text-ink/50">Maximum new candidates</p>
          </div>
        </div>

        {job && (
          <div className="rounded-xl bg-white p-4 ring-1 ring-black/5">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="font-medium">Job {job.id}</p>
                <p className="mt-1 text-sm text-ink/60">
                  {job.status === "completed"
                    ? "Finished"
                    : job.status === "failed"
                      ? "Failed"
                      : "Running"}
                </p>
              </div>
              <span
                className={`rounded-full px-3 py-1 text-xs font-semibold ${
                  job.status === "completed"
                    ? "bg-emerald-100 text-emerald-800"
                    : job.status === "failed"
                      ? "bg-red-100 text-red-800"
                      : "bg-amber-100 text-amber-900"
                }`}
              >
                {job.status}
              </span>
            </div>
            {job.stats && Object.keys(job.stats).length > 0 && (
              <div className="mt-3 grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
                <Stat label="Found" value={job.stats.found ?? 0} />
                <Stat label="Added" value={job.stats.added ?? 0} />
                <Stat label="Duplicates" value={job.stats.skipped_duplicate ?? 0} />
                <Stat label="Errors" value={job.stats.errors ?? 0} />
              </div>
            )}
            {job.error && <p className="mt-3 text-sm text-red-700">{job.error}</p>}
          </div>
        )}

        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <button onClick={onClose} className="btn-secondary" disabled={running}>
            Close
          </button>
          <button onClick={onStart} className="btn-primary" disabled={running}>
            {running ? "Discovery running..." : "Start discovery"}
          </button>
        </div>
      </div>
    </Modal>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg bg-paper px-3 py-2">
      <p className="text-xs text-ink/45">{label}</p>
      <p className="text-lg font-semibold">{value}</p>
    </div>
  );
}
