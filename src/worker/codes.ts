/**
 * DiscountMate live layer (brands with CODES="1"): shopper reports on whether a code worked, the "Still works"
 * badge, and the running total of what shoppers say they saved. Table `code_reports` (workers/forms/migrations/0015_codes.sql).
 *
 *   GET  /api/codes[?store=<slug>]  { ok, codes: { "<store>/<offer>": { worked7, failed7, lastWorked, lastFailed, still } } }
 *   POST /api/codes/report          { store, offer, worked: boolean, saved?: number, voter }  (one per device per code per day)
 *   GET  /api/codes/savings         { ok, total, reports }: sum of dollars shoppers reported saving
 *
 * "Still works": the store's stated end date has passed, 2+ "worked" reports in the last 14 days, and no "didn't work"
 * since the last one that worked. Only offers that exist in data/discountmate/stores.json can be reported.
 */
import STORES from '../../data/discountmate/stores.json';

export interface CodesEnv { DB: D1Database; BRAND: string; CODES?: string }
type Offer = { id: string; ends: string | null; status: string };
const OFFERS = new Map<string, Offer>();
for (const s of (STORES as { stores: { slug: string; offers: Offer[] }[] }).stores) for (const o of s.offers) OFFERS.set(`${s.slug}/${o.id}`, o);

const VOTER = /^[0-9a-f-]{36}$/;
const json = (body: unknown, status = 200, cache = 'no-store') => Response.json(body, { status, headers: { 'cache-control': cache } });

async function netHash(request: Request, brand: string): Promise<string> {
  const ip = request.headers.get('cf-connecting-ip') ?? '';
  const prefix = ip.includes(':') ? ip.split(':').slice(0, 3).join(':') : ip.split('.').slice(0, 3).join('.');
  const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(`${brand}|${prefix}`));
  return [...new Uint8Array(d)].slice(0, 8).map((b) => b.toString(16).padStart(2, '0')).join('');
}

async function list(env: CodesEnv, store: string | null) {
  const since14 = new Date(Date.now() - 14 * 864e5).toISOString();
  const since7 = new Date(Date.now() - 7 * 864e5).toISOString();
  const rows = await env.DB.prepare(
    `SELECT store, offer,
       SUM(CASE WHEN worked = 1 AND created_at > ?1 THEN 1 ELSE 0 END) AS worked7,
       SUM(CASE WHEN worked = 0 AND created_at > ?1 THEN 1 ELSE 0 END) AS failed7,
       SUM(CASE WHEN worked = 1 AND created_at > ?2 THEN 1 ELSE 0 END) AS worked14,
       MAX(CASE WHEN worked = 1 THEN created_at END) AS lastWorked,
       MAX(CASE WHEN worked = 0 THEN created_at END) AS lastFailed
     FROM code_reports WHERE brand = ?3 AND (?4 IS NULL OR store = ?4) AND created_at > ?2 GROUP BY store, offer`,
  ).bind(since7, since14, env.BRAND, store).all<{ store: string; offer: string; worked7: number; failed7: number; worked14: number; lastWorked: string | null; lastFailed: string | null }>();
  const today = new Date().toISOString().slice(0, 10);
  const codes: Record<string, unknown> = {};
  for (const r of rows.results ?? []) {
    const key = `${r.store}/${r.offer}`;
    const o = OFFERS.get(key);
    const pastEnd = !!o?.ends && o.ends < today;
    const still = pastEnd && r.worked14 >= 2 && !!r.lastWorked && (!r.lastFailed || r.lastFailed < r.lastWorked);
    codes[key] = { worked7: r.worked7, failed7: r.failed7, lastWorked: r.lastWorked, lastFailed: r.lastFailed, still };
  }
  return codes;
}

export async function codes(request: Request, env: CodesEnv, path: string): Promise<Response> {
  try {
    if (path === '/api/codes' && request.method === 'GET') {
      const store = new URL(request.url).searchParams.get('store');
      if (store !== null && !/^[a-z0-9-]{1,60}$/.test(store)) return json({ ok: false, message: 'Unknown store' }, 400);
      return json({ ok: true, codes: await list(env, store) }, 200, 'public, max-age=60');
    }
    if (path === '/api/codes/savings' && request.method === 'GET') {
      const r = await env.DB.prepare('SELECT COALESCE(SUM(saved), 0) AS total, COUNT(saved) AS reports FROM code_reports WHERE brand = ? AND worked = 1 AND saved > 0')
        .bind(env.BRAND).first<{ total: number; reports: number }>();
      return json({ ok: true, total: Math.round((r?.total ?? 0) * 100) / 100, reports: r?.reports ?? 0 }, 200, 'public, max-age=300');
    }
    if (path === '/api/codes/report') {
      if (request.method !== 'POST') return new Response('Method not allowed', { status: 405, headers: { allow: 'POST' } });
      let b: Record<string, unknown> = {};
      try { b = (await request.json()) as Record<string, unknown>; } catch { /* handled below */ }
      const store = String(b.store ?? ''); const offer = String(b.offer ?? ''); const voter = String(b.voter ?? '');
      const o = OFFERS.get(`${store}/${offer}`);
      if (!o) return json({ ok: false, message: "We couldn't find that offer." }, 400);
      if (!VOTER.test(voter)) return json({ ok: false, message: 'Reports need browser storage switched on.' }, 400);
      const worked = b.worked === true;
      const n = Number(b.saved);
      const saved = worked && Number.isFinite(n) && n > 0 ? Math.min(2000, Math.round(n * 100) / 100) : null;
      const net = await netHash(request, env.BRAND);
      const recent = await env.DB.prepare('SELECT COUNT(*) AS n FROM code_reports WHERE net = ? AND created_at > ?')
        .bind(net, new Date(Date.now() - 3600e3).toISOString()).first<{ n: number }>();
      if ((recent?.n ?? 0) >= 30) return json({ ok: false, message: 'Lots of reports from your network just now. Try again in an hour.' }, 429);
      await env.DB.prepare(
        `INSERT INTO code_reports (brand, store, offer, voter, day, worked, saved, net) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
         ON CONFLICT (brand, store, offer, voter, day) DO UPDATE SET worked = excluded.worked, saved = excluded.saved, created_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')`,
      ).bind(env.BRAND, store, offer, voter, new Date().toISOString().slice(0, 10), worked ? 1 : 0, saved, net).run();
      return json({ ok: true, message: worked ? (saved ? `Thanks! We've added your $${saved.toLocaleString('en-AU')} to the savings total.` : 'Thanks! That helps the next shopper.') : "Thanks for telling us. We'll recheck this one." });
    }
    return json({ ok: false, message: 'Not found' }, 404);
  } catch (e) {
    console.error('codes failed', e);
    return json({ ok: false, message: 'Something went wrong. Please try again.' }, 500);
  }
}
