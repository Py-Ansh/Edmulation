import os from "os";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

function getLocalDevOrigins() {
  const hosts = new Set(["localhost", "127.0.0.1", "0.0.0.0"]);
  const nets = os.networkInterfaces();

  for (const entries of Object.values(nets)) {
    for (const entry of entries || []) {
      if (entry.family === "IPv4" && entry.address) {
        hosts.add(entry.address);
      }
    }
  }

  return [...hosts];
}

/** @type {import('next').NextConfig} */
const nextConfig = {
  /* config options here */
  allowedDevOrigins: getLocalDevOrigins(),
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    root: __dirname,
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
      "*.html": {
        type: "raw",
      },
    },
  },
};

export default nextConfig;
