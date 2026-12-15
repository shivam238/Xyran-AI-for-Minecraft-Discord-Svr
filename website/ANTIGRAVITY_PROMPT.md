# Current Status & Maintenance

The Xyran AI — Minecraft Community Edition website now lives permanently inside `website/` of `Xyran-AI-for-Minecraft-Discord-Svr` and deploys to Firebase Hosting (`xyran-ai-minecraft` → https://xyran-ai-minecraft.web.app).

- Source routes (`/` `[index.tsx]`, `/download`, `/guide`, `/privacy`) are prerendered into `.output/public/` via `npm run build:firebase` (`vite.firebase.config.ts`).
- `npm run deploy:firebase` builds static HTML, `sitemap.xml`, `robots.txt`, `404.html`, and the preserved Google Search Console verification file (`google33c7edaa40a10d4a.html`), then deploys to Firebase Hosting.
- All visual assets live in `public/images/` (`hero-world.webp`, `vision-house.webp`, `night-village.webp`, `sunset-vista.webp`, and sanitized `installer-*.png`).
