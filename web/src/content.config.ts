import { docsLoader, i18nLoader } from "@astrojs/starlight/loaders";
import { docsSchema, i18nSchema } from "@astrojs/starlight/schema";
import { defineCollection } from "astro:content";
import { file } from "astro/loaders";
import { z } from "astro/zod";

const version = z.strictObject({
  id: z.string(),
  publisher: z.string(),
  version: z.string(),
  title: z.string(),
  description: z.string(),
  core: z.string(),
  status: z.enum(["listed", "withdrawn"]),
  license: z.string(),
  requires: z.array(z.string()),
  permissions: z.record(z.string(), z.string()),
  web: z.boolean(),
  repository: z.url({ protocol: /^https$/ }),
  fork_of: z.url({ protocol: /^https$/ }).nullable(),
  artifact: z.string().nullable(),
});

export const collections = {
  i18n: defineCollection({ loader: i18nLoader(), schema: i18nSchema() }),
  docs: defineCollection({ loader: docsLoader(), schema: docsSchema() }),
  modules: defineCollection({
    loader: file(".generated/modules.json"),
    schema: z.strictObject({ versions: z.array(version).nonempty() }),
  }),
};
