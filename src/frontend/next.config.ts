import type { NextConfig } from "next";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// Static-exportable build:
//   - `output: "export"` writes a fully static site to `out/` so the Tauri
//     desktop shell (and any plain static host) can serve it without a Node
//     server.
//   - `trailingSlash: true` produces `out/<route>/index.html` for every route,
//     which Tauri's asset resolver can find by appending `index.html`.
//   - `images.unoptimized: true` is required by `next/image` under static
//     export because there is no runtime optimizer.
const nextConfig: NextConfig = {
  reactStrictMode: true,
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  turbopack: {
    root: __dirname,
  },
};

export default nextConfig;
