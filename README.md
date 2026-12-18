# Reaction Library

Personal desktop web app for collecting reaction photos, tagging them locally, reviewing them, and saving selected photos to an iPhone Photos library. Built to the plan in `reaction-photo-library-plan.md`.

## Confirmed v1 design
- Desktop host on this Windows PC; phone runs the same responsive web app in Safari.
- iPhone 14; same Wi-Fi only. Remote/away-from-home access is a later option via tunnel.
- Photos only (JPEG/PNG/WEBP converted to WebP); no background removal or sticker generation in v1.
- Mixed allowed sources: Openverse/free image APIs plus offline demo seeds. Pinterest only through official/authorized access. No scraping.
- Personal use only. Licenses/attribution are stored per image. Do not upload or redistribute the collection.
- Free to run: local open-source/heuristic vision models; no paid service required.
- UI: FastAPI backend + SQLite + React/TypeScript/Vite + Tailwind, responsive for PC and iPhone.

## Run it
Requirements: Python 3.11+, Node.js 18+, network access for package install/build.

1. Open `reaction-library` in PowerShell.
2. Install backend Python packages:
   ```powershell
   python -m pip install -r backend\requirements.txt
   ```
   Optional local vision models (better captions/tags/embeddings):
   ```powershell
   python -m pip install -r backend\requirements-ai.txt
   $env:VISION_PROVIDER="transformers"
   ```
3. Generate offline demo seeds once (optional but makes the app usable immediately):
   ```powershell
   python -m backend.make_seeds
   ```
4. Build and start:
   ```powershell
   .\start.ps1
   ```
   - On first run it builds `frontend/dist` and starts the local backend.
   - It prints PC and phone URLs, opens the PC URL, and keeps running.
   - Keep this window open while using the app.

5. On the iPhone, open the printed phone URL on the same Wi-Fi. It opens the same library UI. You can browse/search, approve/reject candidates, select photos, and save them one at a time via Share → Save Image (or long-press → Save to Photos).

## Workflow
- **Discovery:** `Ingest` queries allowed sources for the starter categories, downloads valid images, deduplicates them, runs local vision tagging, and puts candidates in Review. Nothing is approved automatically.
- **Review:** Open Review. Approve images you want; reject the rest. Approved images enter the Library.
- **Library:** Search/filter by category, tag, caption, or source. Select photos and use **Send / Save selection**. This creates a phone link/QR. Open it on the iPhone to view and save the selected images individually.
- **Phone direct use:** Open the app URL on the iPhone and use the full library UI directly; no PC step required for browsing/saving.

## Stack
- Backend: Python 3.11, FastAPI/Starlette/Uvicorn, SQLite, Pillow, NumPy.
- Frontend: React + TypeScript + Vite, Tailwind CSS.
- Local vision: heuristic fallback by default; optional `transformers` + CLIP/BLIP via `requirements-ai.txt`.
- Files under `data/`: `library.db`, `images/`, `thumbs/`, `token`. Back up by copying `data/` together.

## Source and copyright policy
- Providers implement `search(query, limit)` and return page URL, image URL, title, license, creator/attribution when available.
- v1 uses Openverse and offline demo seeds. Add real licensed sources only after confirming their terms permit your personal use.
- No scraping, no paywall bypass, no robots.txt bypass. Every stored image records provider, source URL/page URL, license, and attribution.
- Personal use only. Sending a photo to your own phone via chat apps is your responsibility; this tool does not integrate with messaging apps.

## Limitations / out of scope v1
- No Pinterest scraping or unofficial API access.
- No native iOS app, app-store distribution, cloud sync, or public hosting.
- No animated stickers/GIFs, background removal, sticker export, image editing, or cropping.
- No continuous scheduled crawling or automatic approval.
- No direct send to WhatsApp/iMessage/Telegram; output is saved to Photos.
- Token is LAN-only and not production-grade web auth. Do not expose the port publicly or share the URL/token.

## Later options
- Sticker generation from photos, GIF/sticker sources, Giphy/Tenor.
- Scheduled refresh and semantic search improvements.
- Tunnel for away-from-home use plus proper sessions/login for web deployment.
- More categories/sources as needed.
