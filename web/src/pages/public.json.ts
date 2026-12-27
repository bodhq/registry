import { preview } from "../../.generated/mode.json";
import snapshot from "../../.generated/snapshot.json?raw";

export function GET() {
  return new Response(preview ? JSON.stringify({ preview: true }) : snapshot, {
    headers: { "Content-Type": "application/json" },
  });
}
