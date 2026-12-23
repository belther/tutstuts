import { defineConfig } from "cf/config";

export default defineConfig({
  worker: {
    name: "tutstuts",
    compatibilityDate: "2026-12-22",
    assets: {
      htmlHandling: "auto-trailing-slash",
      notFoundHandling: "404-page",
    },
    domains: ["tutstuts.com.br", "www.tutstuts.com.br"],
  },
});
