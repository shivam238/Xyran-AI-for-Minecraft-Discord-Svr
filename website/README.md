# Xyran AI — Official Website (`website/`)

Official marketing, interactive demo, installation guide, download, and privacy site for **Xyran AI — Minecraft Community Edition**.

- **Live Website**: https://xyran-ai-minecraft.web.app
- **Firebase Project ID**: `xyran-ai-minecraft`
- **Main Product Repository**: https://github.com/shivam238/Xyran-AI-for-Minecraft-Discord-Svr

## Tech Stack
- React 19 + TypeScript + Vite
- TanStack Start + TanStack Router + TanStack Query
- Motion + Lucide icons + Tailwind CSS (`oklch` design tokens in `src/styles.css`)
- Static prerendering for Firebase Hosting via `vite.firebase.config.ts`

## Local Development

```sh
cd website
npm install
npm run dev
```

## Testing, Lint & Typecheck

```sh
cd website
npx tsc --noEmit
npm run lint
npm test
```

## Production Build & Firebase Hosting Deploy

```sh
cd website
npm run build:firebase
firebase deploy --only hosting --project xyran-ai-minecraft
```

Shortcut:

```sh
cd website && npm run deploy:firebase
```

All SEO assets (`public/sitemap.xml`, `public/robots.txt`, `public/404.html`, and Google Search Console verification `public/google33c7edaa40a10d4a.html`) are bundled automatically into `.output/public/`.
