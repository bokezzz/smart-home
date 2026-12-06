import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const np3dStaticRoot = path.resolve(__dirname, "../frontend-library/custom_components/neonplan3d/frontend");
const np3dPresetsRoot = path.resolve(__dirname, "../frontend-library/preview");
const ALLOWED_PRESETS = new Set(["apartment-140.js", "sample-homes.js", "demo-data.js", "demo-packs.js"]);

const MIME_BY_EXT = {
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".woff2": "font/woff2",
  ".woff": "font/woff",
};

function serveDirMiddleware(urlPrefix, rootDir, allowFileFilter = null) {
  return (req, res, next) => {
    if (!req.url || !req.url.startsWith(urlPrefix)) return next();
    const cleanRel = decodeURIComponent(req.url.slice(urlPrefix.length).split("?")[0]).replace(/^\/+/, "");
    if (!cleanRel || cleanRel.includes("..")) return next();
    if (allowFileFilter && !allowFileFilter(cleanRel)) return next();

    const filePath = path.resolve(rootDir, cleanRel);
    if (!filePath.startsWith(rootDir) || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
      return next();
    }
    const ext = path.extname(filePath).toLowerCase();
    res.setHeader("Content-Type", MIME_BY_EXT[ext] || "application/octet-stream");
    res.setHeader("Cache-Control", "no-store, no-cache, must-revalidate");
    fs.createReadStream(filePath).pipe(res);
  };
}

function neonplanAssetsPlugin() {
  return {
    name: "neonplan3d-static-bridge",
    configureServer(server) {
      server.middlewares.use(serveDirMiddleware("/neonplan3d/", np3dStaticRoot));
      server.middlewares.use(
        serveDirMiddleware("/neonplan3d-presets/", np3dPresetsRoot, (rel) => ALLOWED_PRESETS.has(rel))
      );
    },
    closeBundle() {
      const outDir = path.resolve(__dirname, "dist");
      if (fs.existsSync(np3dStaticRoot)) {
        fs.cpSync(np3dStaticRoot, path.join(outDir, "neonplan3d"), { recursive: true });
      }
      const outPresets = path.join(outDir, "neonplan3d-presets");
      fs.mkdirSync(outPresets, { recursive: true });
      for (const fname of ALLOWED_PRESETS) {
        const src = path.join(np3dPresetsRoot, fname);
        if (fs.existsSync(src)) fs.copyFileSync(src, path.join(outPresets, fname));
      }
    },
  };
}

const apiTarget = process.env.VITE_API_TARGET || "http://127.0.0.1:8000";
const wsTarget = apiTarget.replace(/^http/, "ws");

export default defineConfig({
  plugins: [react(), neonplanAssetsPlugin()],
  build: {
    rollupOptions: {
      external: [/^\/neonplan3d/],
    },
  },
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: {
      "/api": {
        target: apiTarget,
        changeOrigin: true,
      },
      "/ws": {
        target: wsTarget,
        ws: true,
        changeOrigin: true,
      },
    },
  },
});
