# Xyran AI — Website Handover & Migration Status

## Consolidated Single-Repository Layout
The standalone website repository was consolidated into `website/` inside `Xyran-AI-for-Minecraft-Discord-Svr` while preserving all Firebase Hosting, SEO, and Google Search Console configuration.

- **Permanent Location**: `website/`
- **Firebase Project ID**: `xyran-ai-minecraft` (free Spark plan)
- **Live URL**: https://xyran-ai-minecraft.web.app
- **Verification File Preserved**: `website/public/google33c7edaa40a10d4a.html`

## Build & Deployment Commands
```sh
cd website
npm install
npx tsc --noEmit && npm run lint && npm test
npm run deploy:firebase
```
