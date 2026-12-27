import type { InferGetStaticPropsType } from "astro";
import { modules } from "../../../catalog";
import { renderCard } from "../../../module-card";

export async function getStaticPaths() {
  return (await modules()).map(({ current }) => ({
    params: { publisher: current.publisher, id: current.id },
    props: { current },
  }));
}

export async function GET({ props }: { props: InferGetStaticPropsType<typeof getStaticPaths> }) {
  const bytes = await renderCard(props.current);
  return new Response(new Uint8Array(bytes), { headers: { "Content-Type": "image/jpeg" } });
}
