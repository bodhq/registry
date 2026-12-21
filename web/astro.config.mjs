import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://registry.bodhq.cz",
  output: "static",
  devToolbar: { enabled: false },
  build: { inlineStylesheets: "never" },
});
