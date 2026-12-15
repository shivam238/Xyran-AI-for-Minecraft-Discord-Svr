## Website Architecture (`website/`)
- Uses TanStack Start + React Router file routes (`src/routes/`) with shared header/footer in `src/routes/__root.tsx`.
- Product constants, FAQ items, and simulated demo scenarios live in `src/data/product.ts`; canonical URL and JSON-LD schema live in `src/data/site.ts`.
- Interactive demos are frontend-only simulations with explicit Player Vision consent; never collect API keys or tokens in the website.
- Semantic `oklch` design tokens live in `src/styles.css`; local assets live in `public/images/` and `public/favicon.svg`.
- GitHub release downloads and metadata come from `releases/latest` via React Query with graceful fallback.
- Static Firebase Hosting builds use `vite.firebase.config.ts`, deploying `.output/public/` to project `xyran-ai-minecraft` (`https://xyran-ai-minecraft.web.app`).
