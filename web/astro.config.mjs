import starlight from "@astrojs/starlight";
import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://registry.bodhq.cz",
  output: "static",
  devToolbar: { enabled: false },
  build: { inlineStylesheets: "never" },
  vite: {
    css: {
      postcss: {
        plugins: [
          {
            postcssPlugin: "bod-token-aliases",
            AtRule: {
              theme(rule) {
                // stejne jako v dokumentaci pouzivame tokeny i bez tailwindu
                rule.replaceWith({ selector: ":root", nodes: rule.nodes });
              },
              layer(rule) {
                if (
                  rule.params === "components" &&
                  rule.source?.input.file?.endsWith("/bod/buttons.css")
                ) {
                  rule.replaceWith(rule.nodes);
                }
              },
            },
          },
        ],
      },
    },
  },
  integrations: [
    starlight({
      title: "Registr bod",
      defaultLocale: "root",
      locales: { root: { label: "Čeština", lang: "cs" } },
      favicon: "/assets/favicon.svg",
      pagefind: false,
      credits: false,
      pagination: false,
      disable404Route: true,
      sidebar: [
        { label: "Katalog modulů", link: "/" },
        { label: "Pro autory", link: "/authors/" },
      ],
      customCss: ["./src/vendor/bod/docs.css", "./src/site.css"],
      components: {
        SiteTitle: "./src/components/SiteTitle.astro",
        SocialIcons: "./src/components/SocialIcons.astro",
        Footer: "./src/components/Footer.astro",
        Hero: "./src/components/Hero.astro",
      },
      head: [
        { tag: "meta", attrs: { name: "referrer", content: "no-referrer" } },
      ],
    }),
  ],
});
