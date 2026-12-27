import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import sharp from "sharp";

type Label = { title: string; publisher: string; id: string };
const template = readFileSync("src/cards/module.jpg");
const fontfile = resolve("public/fonts/plus-jakarta-sans.ttf");
const identity = createHash("sha256").update(template).update(readFileSync(fontfile));

export function cardPath({ title, publisher, id }: Label) {
  const version = identity.copy().update(JSON.stringify([title, publisher, id])).digest("hex").slice(0, 12);
  return `/${publisher}/${id}/card.jpg?v=${version}`;
}

// Text vydavatele je prostý text. Pango jinak interpretuje značky uvnitř názvu.
async function line(value: string, size: number, center: number) {
  const text = value.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
  const { data, info } = await sharp({
    text: { text: `<span foreground="#ffffff">${text}</span>`, fontfile, font: `Plus Jakarta Sans Bold ${size}`, rgba: true },
  }).resize({ width: 900, height: 136, fit: "inside", withoutEnlargement: true }).png().toBuffer({ resolveWithObject: true });
  return { input: data, left: Math.round((1200 - info.width) / 2), top: Math.round(center - info.height / 2) };
}

export async function renderCard({ title, publisher, id }: Label) {
  const layers = await Promise.all([line(title, 98, 316), line(`${publisher}/${id}`, 44, 443)]);
  return sharp(template).composite(layers).jpeg({ quality: 95 }).toBuffer();
}
