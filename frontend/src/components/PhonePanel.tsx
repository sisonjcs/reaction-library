import { useEffect, useState } from "react";
import QRCode from "qrcode";
import { phoneUrl } from "../api";
import Modal from "./Modal";

export default function PhonePanel({
  open,
  onClose,
  selectionId,
}: {
  open: boolean;
  onClose: () => void;
  selectionId?: number | null;
}) {
  const [url, setUrl] = useState(() => phoneUrl(selectionId ?? undefined));
  const [qr, setQr] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    const next = phoneUrl(selectionId ?? undefined);
    setUrl(next);
    QRCode.toDataURL(next, { width: 360, margin: 2 })
      .then(setQr)
      .catch(() => setQr(null));
    setStatus(null);
  }, [open, selectionId]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setStatus("Link copied.");
    } catch {
      setStatus("Copy failed. Select the link manually.");
    }
  }

  if (!open) return null;

  return (
    <Modal title="Open on iPhone" onClose={onClose}>
      <div className="space-y-4">
        <p className="text-sm leading-relaxed text-ink/65">
          On the same Wi-Fi, open this link or scan the code. The app is served from this computer; keep it running.
        </p>

        <div className="flex flex-col items-center gap-3 rounded-xl bg-white p-4 ring-1 ring-black/5 sm:flex-row sm:items-start">
          <div className="shrink-0 rounded-lg bg-white p-2 ring-1 ring-black/10">
            {qr ? <img src={qr} alt="QR code for the Reaction Library" className="h-44 w-44" /> : <p className="h-44 w-44 text-xs text-red-600">QR unavailable</p>}
          </div>
          <div className="min-w-0 flex-1">
            <p className="label">Phone link</p>
            <p className="break-all rounded-lg bg-paper px-3 py-2 text-xs text-ink/70">{url}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button onClick={copy} className="btn-secondary px-3 py-2 text-xs">
                Copy link
              </button>
              <a href={url} target="_blank" rel="noreferrer" className="btn-secondary px-3 py-2 text-xs">
                Open link
              </a>
            </div>
          </div>
        </div>

        {selectionId ? (
          <div className="rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-950 ring-1 ring-amber-900/10">
            This link opens selection {selectionId}. On the iPhone, open each image and use Share → Save Image, or long-press the image and choose Save to Photos.
          </div>
        ) : (
          <p className="text-xs leading-relaxed text-ink/50">
            Without a selection, the phone opens the full library. You can browse, search, review, and save directly from the phone.
          </p>
        )}

        {status && <p className="text-sm text-emerald-700">{status}</p>}
      </div>
    </Modal>
  );
}
