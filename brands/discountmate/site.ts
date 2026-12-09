/**
 * Every page on DiscountMate: Australian discount codes, each dated from the store's own site, with live
 * "did it work?" reports and a running total of what shoppers say they saved (src/worker/codes.ts).
 * Content lives in data/discountmate/*.json.
 */
import { getSingleton } from '../../src/lib/data';
import { imnRef } from '../../src/lib/imn';
import type { Route } from '../../src/lib/routes';
import type { Pages, Sales, Store, Stores } from './model';

const SITE = 'https://discountmate.com.au';
const SUFFIX = ' | DiscountMate';
/** A store page goes into Google only once it has this many offers on record (no thin pages)... */
const MIN_OFFERS_TO_INDEX = 3;
/** ...or at least one offer plus enough sourced ways to save (Savings Stack) that offers + ways reach this. */
const MIN_WITH_WAYS_TO_INDEX = 4;
export const waysOf = (s: Store) => s.facts.filter((f) => f.way);
export function indexable(s: Store): boolean {
  return s.offers.length >= MIN_OFFERS_TO_INDEX || (s.offers.length >= 1 && s.offers.length + waysOf(s).length >= MIN_WITH_WAYS_TO_INDEX);
}

export interface Verdict { main: string; calc: string | null; also: string | null; next: string | null }
const WAY_ORDER = ['price-match', 'loyalty', 'student', 'subscribe', 'gift-card', 'trade-in', 'app', 'birthday', 'refer', 'sale'];
const KIND_ORDER = { code: 0, signup: 1, sale: 2 } as const;
/** The whole text when it's short, else its first sentence. */
const firstSentence = (t: string) => (t.length <= 170 ? t : (t.match(/^.*?[.!?](\s|$)/)?.[0] ?? t)).trim();
const plainDay = (iso: string) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-AU', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
const shortDay = (iso: string) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-AU', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });
/**
 * "Best way to save right now" for a store page: the strongest live offer, a worked example on a $100 order (only for
 * exact $/% offers, never "up to" ones), the best extra way to save, and the next announced sale. Built only from the
 * store's own data already on the page; no guesses.
 */
export function verdict(s: Store, sales: Sales, today: string): Verdict | null {
  const live = s.offers.filter((o) => o.status === 'live');
  const ways = waysOf(s).slice().sort((a, b) => WAY_ORDER.indexOf(a.way!) - WAY_ORDER.indexOf(b.way!));
  const worth = (o: Store['offers'][number], basket: number) => (!o.value ? 0 : o.value.type === 'amount' ? Math.min(o.value.n, basket) : (basket * o.value.n) / 100);
  const exact = (o: Store['offers'][number]) => !!o.value && !/^up to/i.test(o.title) && o.kind !== 'sale';
  const best = live.slice().sort((a, b) => KIND_ORDER[a.kind] - KIND_ORDER[b.kind] || worth(b, 100) - worth(a, 100))[0];
  let main: string; let calc: string | null = null;
  if (best) {
    const min = best.minSpend ? ` (min spend $${best.minSpend})` : '';
    main = best.kind === 'code' && best.code ? `Use code ${best.code}: ${best.title.toLowerCase()}${min}.`
      : best.kind === 'signup' ? `Sign up on ${s.name}’s site: ${best.title.toLowerCase()}${min}.`
      : `Shop the sale: ${best.title.toLowerCase()}.`;
    if (exact(best)) {
      const basket = Math.max(100, best.minSpend ?? 0);
      const save = Math.round(worth(best, basket) * 100) / 100;
      const first = /first/i.test(best.title) ? ' first' : '';
      if (save > 0) calc = `On a $${basket}${first} order that’s $${save % 1 ? save.toFixed(2) : save} off, so you pay $${(basket - save) % 1 ? (basket - save).toFixed(2) : basket - save}.`;
    }
  } else if (ways.length) {
    main = `No code right now. Your best move: ${ways[0].k.toLowerCase()}. ${firstSentence(ways[0].v)}`;
  } else return null;
  const extra = best ? ways[0] : ways[1];
  const also = extra ? `${extra.k}: ${firstSentence(extra.v)}` : null;
  let next: string | null = null;
  for (const ev of sales.events) {
    const days = (Date.parse(`${ev.date}T00:00:00Z`) - Date.parse(`${today}T00:00:00Z`)) / 86_400_000;
    if (days < -14) continue;
    const row = ev.stores.find((x) => x.store === s.slug);
    if (!row) continue;
    const label = ev.name.replace(/ sales$/, '');
    next = row.status === 'announced' && row.starts
      ? `${label} sale from ${shortDay(row.starts)}${row.ends ? `, ending ${plainDay(row.ends)}` : ''}.`
      : `${s.name} hasn’t announced its ${label} sale yet. We’re checking its site a few times a week.`;
    break;
  }
  return { main, calc, also, next };
}

const month = (iso: string) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-AU', { month: 'long', year: 'numeric', timeZone: 'UTC' });

/** Short summary for listings: the best live offer, or the most useful fact. */
export function headline(s: Store): string {
  const live = s.offers.filter((o) => o.status === 'live');
  const best = live.find((o) => o.kind === 'code') ?? live.find((o) => o.kind === 'signup') ?? live[0];
  const ways = waysOf(s).length;
  return best ? best.title : ways >= 2 ? `No code right now · ${ways} ways to save` : s.facts[0] ? `${s.facts[0].k}: ${s.facts[0].v.charAt(0).toLowerCase()}${s.facts[0].v.slice(1)}` : 'No live offers right now';
}

export function routes(): Route[] {
  const data = getSingleton<Stores>('stores');
  const pages = getSingleton<Pages>('pages');
  const stores = [...data.stores].sort((a, b) => a.name.localeCompare(b.name, 'en', { sensitivity: 'base' }));
  const org = {
    '@context': 'https://schema.org', '@type': 'Organization', '@id': `${SITE}/#org`, name: 'DiscountMate', url: SITE,
    email: 'hello@discountmate.com.au', parentOrganization: imnRef, areaServed: { '@type': 'Country', name: 'Australia' },
  };
  const crumbs = (items: { name: string; path: string }[]) => ({
    '@context': 'https://schema.org', '@type': 'BreadcrumbList',
    itemListElement: items.map((it, i) => ({ '@type': 'ListItem', position: i + 1, name: it.name, item: `${SITE}/${it.path}`.replace(/\/$/, '') })),
  });
  const list = stores.map((s) => ({
    slug: s.slug, name: s.name, category: s.category, href: `/${s.path ?? `${s.slug}-discount-code`}`, headline: headline(s),
    live: s.offers.filter((o) => o.status === 'live').length,
    codes: s.offers.filter((o) => o.status === 'live' && o.kind === 'code').length,
  }));
  const out: Route[] = [];

  out.push({
    path: '',
    template: 'dmHome',
    seo: { title: 'DiscountMate: Australian Discount Codes That Actually Work', rawTitle: true, description: 'Australian discount codes, checked and timestamped. See when each code last worked, copy it in one tap, and see every store’s sale history.' },
    schema: [org, { '@context': 'https://schema.org', '@type': 'WebSite', name: 'DiscountMate', url: SITE }],
    props: { stores: list, checked: data.checked, sales: getSingleton<Sales>('sales').events.map((ev) => ({ href: `/sales/${ev.slug}`, label: `${ev.name.replace(/ sales$/, '')} ${ev.year}: which stores have announced their sales` })) },
  });

  out.push({
    path: 'stores',
    template: 'dmStores',
    seo: { title: 'All Stores: Australian Discount Codes A to Z' + SUFFIX, rawTitle: true, description: `Every Australian store on DiscountMate, A to Z, with its best offer right now. Checked ${month(data.checked)}.` },
    schema: [crumbs([{ name: 'Home', path: '' }, { name: 'Stores', path: 'stores' }])],
    props: { stores: list, checked: data.checked },
  });

  const salesData = getSingleton<Sales>('sales');
  for (const s of stores) {
    const path = s.path ?? `${s.slug}-discount-code`;
    const term = s.term ?? 'discount codes';
    const Term = term.replace(/(^|\s)\S/g, (c) => c.toUpperCase());
    const live = s.offers.filter((o) => o.status === 'live');
    const ways = waysOf(s);
    const when = month(data.checked);
    const faq = [
      { q: `Does ${s.name} have ${term === 'discount codes' ? 'a discount code' : term} right now?`, a: live.length ? `Yes: ${live.map((o) => o.title).join('; ')}. Each offer above shows where we saw it and when.` : ways.length ? `We haven't found a public code or offer for ${s.name} this week, but there are ${ways.length} other ways to save: ${ways.map((f) => f.k).join(', ')}.` : `We haven't found a public code or offer for ${s.name} this week. The store facts below show what else is worth knowing.` },
      ...(ways.length >= 2 ? [{ q: `What are all the ways to save at ${s.name}?`, a: [...live.map((o) => o.title), ...ways.map((f) => `${f.k}: ${f.v}`)].join(' · ') + ` (all from ${s.name}'s own website).` }] : []),
      ...s.facts.filter((f) => !f.way).map((f) => ({ q: `What does ${s.name} say about ${f.k.toLowerCase()}?`, a: `${f.v} (from ${s.name}'s own website).` })),
    ];
    out.push({
      path,
      template: 'dmStore',
      seo: {
        // Keep titles within 65 characters: long store names drop the brand suffix
        title: (() => { const t = `${s.name} ${Term}: Checked ${when}`; return t.length + SUFFIX.length <= 65 ? t + SUFFIX : t; })(),
        rawTitle: true,
        // Keep descriptions within 160 characters: drop the closing line first, then the example offer
        description: live.length
          ? (() => {
              const n = `${s.name}: ${live.length} offer${live.length === 1 ? '' : 's'} seen on the store's own site`;
              const plus = ways.length ? `, plus ${ways.length} more way${ways.length === 1 ? '' : 's'} to save` : '';
              const first = live[0].title.charAt(0).toLowerCase() + live[0].title.slice(1);
              const full = `${n}, including ${first}${plus}.`;
              return [`${full} See when each code last worked.`, full, `${n}${plus}. See when each code last worked.`].find((d) => d.length <= 160) ?? `${n}${plus}.`;
            })()
          : `${s.name} ${term}: none live this week${ways.length ? `, but ${ways.length} other ways to save` : ''}. Store facts and the full code history, checked ${when}.`,
      },
      noindex: !indexable(s),
      lastmod: data.checked,
      schema: [
        crumbs([{ name: 'Home', path: '' }, { name: 'Stores', path: 'stores' }, { name: s.name, path }]),
        { '@context': 'https://schema.org', '@type': 'FAQPage', mainEntity: faq.map((f) => ({ '@type': 'Question', name: f.q, acceptedAnswer: { '@type': 'Answer', text: f.a } })) },
      ],
      props: { store: s, term, faq, checked: data.checked, verdict: verdict(s, salesData, data.checked), others: list.filter((o) => o.slug !== s.slug).slice(0, 6) },
    });
  }

  out.push({
    path: 'still-working',
    template: 'dmStill',
    seo: { title: 'Codes That Still Work After Their End Date' + SUFFIX, rawTitle: true, description: 'Australian discount codes past their stated end date that shoppers say still work. Updated live from shopper reports.' },
    schema: [crumbs([{ name: 'Home', path: '' }, { name: 'Still working', path: 'still-working' }])],
    props: { stores: stores.map((s) => ({ slug: s.slug, name: s.name, href: `/${s.path ?? `${s.slug}-discount-code`}`, offers: s.offers.filter((o) => o.kind === 'code').map((o) => ({ id: o.id, code: o.code, title: o.title, ends: o.ends })) })) },
  });

  const sales = getSingleton<Sales>('sales');
  const storeHref = new Map(stores.map((s) => [s.slug, `/${s.path ?? `${s.slug}-discount-code`}`]));
  for (const ev of sales.events) {
    const path = `sales/${ev.slug}`;
    const announced = ev.stores.filter((x) => x.status === 'announced');
    const title = `${ev.name} ${ev.year}: dates and which stores have announced`;
    out.push({
      path,
      template: 'dmSale',
      seo: {
        title: `${ev.name.replace(/ sales$/, '')} Sales ${ev.year} Australia: Store Dates` + SUFFIX,
        rawTitle: true,
        description: `${ev.name} ${ev.year} in Australia: ${announced.length} stores have announced dates so far (${announced.map((x) => x.name).join(', ')}). Every date from the store's own site, checked ${month(ev.checked)}.`,
      },
      schema: [crumbs([{ name: 'Home', path: '' }, { name: ev.name, path }])],
      props: {
        event: ev,
        title,
        stores: ev.stores.map((x) => ({ ...x, href: x.store ? storeHref.get(x.store) ?? null : null })),
      },
    });
  }

  for (const slug of ['about', 'contact', 'how-we-check-codes', 'how-we-make-money', 'privacy-policy'] as const) {
    const p = pages[slug];
    out.push({
      path: slug,
      template: 'dmPage',
      seo: { title: (p.seoTitle ?? p.title) + SUFFIX, rawTitle: true, description: p.description },
      schema: [crumbs([{ name: 'Home', path: '' }, { name: p.title, path: slug }])],
      props: { title: p.title, paragraphs: p.paragraphs },
    });
  }
  return out;
}
