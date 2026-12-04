import { defineConfig, loadEnv } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "VITE_");
  return {
    plugins: [vue()],
    base: env.VITE_BASE_PATH || "/",
    server: { proxy: { "/api": "http://127.0.0.1:8000" } },
    build: {
      sourcemap: false,
      outDir: env.VITE_DEMO_MODE === "true" ? "dist-demo" : "dist",
    },
  };
});
