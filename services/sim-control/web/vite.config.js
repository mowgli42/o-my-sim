import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

export default defineConfig({
  plugins: [svelte()],
  server: {
    host: "0.0.0.0",
    port: 8090,
    proxy: {
      "/api": {
        target: process.env.VITE_API_URL || "http://localhost:8004",
        changeOrigin: true,
      },
    },
  },
  preview: {
    host: "0.0.0.0",
    port: 8090,
    proxy: {
      "/api": {
        target: process.env.VITE_API_URL || "http://localhost:8004",
        changeOrigin: true,
      },
    },
  },
});
