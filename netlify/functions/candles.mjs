// "Light a candle": counts the candles lit on the website this week.
// Each candle is stored as its own tiny entry (no personal information, no IP address),
// so two people lighting a candle at the same moment are both counted.
import { getStore } from "@netlify/blobs";

function weekKey(d = new Date()) {
  // Week starts on Monday (UTC).
  const day = (d.getUTCDay() + 6) % 7;
  const monday = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() - day));
  return monday.toISOString().slice(0, 10);
}

async function count(store, week) {
  let n = 0;
  for await (const page of store.list({ prefix: week + "/", paginate: true })) n += page.blobs.length;
  return n;
}

export default async (req) => {
  const store = getStore({ name: "candles", consistency: "strong" });
  const week = weekKey();
  if (req.method === "POST") {
    const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
    await store.set(`${week}/${id}`, "1");
  } else if (req.method !== "GET") {
    return new Response("Method not allowed", { status: 405 });
  }
  const n = await count(store, week);
  return Response.json({ week, count: n }, { headers: { "Cache-Control": "no-store" } });
};

export const config = { path: "/api/candles" };
