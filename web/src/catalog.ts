import { getCollection } from "astro:content";

import snapshot from "../.generated/snapshot.json";

export async function modules() {
  if (!snapshot.releases.length) return [];
  const entries = await getCollection("modules");
  return entries
    .map(({ id, data }) => {
      const versions = data.versions;
      const available = versions.filter((item) => item.status === "listed");
      const current = available[0] ?? versions[0];
      return {
        id,
        versions,
        available,
        current,
        url: `/${current.publisher}/${id}/`,
      };
    })
    .sort(
      (a, b) =>
        a.current.status.localeCompare(b.current.status) ||
        a.current.title.localeCompare(b.current.title, "cs"),
    );
}
