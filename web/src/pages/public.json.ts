import snapshot from "../../.generated/snapshot.json?raw";

export function GET() {
  return new Response(snapshot, {
    headers: { "Content-Type": "application/json" },
  });
}
