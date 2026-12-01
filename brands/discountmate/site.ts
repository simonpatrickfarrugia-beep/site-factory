/**
 * Every page on DiscountMate: Australian discount codes, each dated from the store's own site, with live
 * "did it work?" reports and a running total of what shoppers say they saved (src/worker/codes.ts).
 * Content lives in data/discountmate/*.json.
 */
import { getSingleton } from '../../src/lib/data';
import { imnRef } from '../../src/lib/imn';
import type { Route } from '../../src/lib/routes';
import type { Pages, Store, Stores } from './model';

const SITE = 'https://discountmate.com.au';
const SUFFIX = ' | DiscountMate';
/** A store page goes into Google only once it has this many offers on record (no thin pages). */
const MIN_OFFERS_TO_INDEX = 3;

const month = (iso: string) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-AU', { month: 'long', year: 'numeric', timeZone: 'UTC' });

/** Short summary for listings: the best live offer, or the most useful fact. */
export function headline(s: Store): string {
  const live = s.offers.filter((o) => o.status === 'live');
  const best = live.find((o) => o.kind === 'code') ?? live.find((o) => o.kind === 'signup') ?? live[0];
  return best ? best.title : s.facts[0] ? `${s.facts[0].k}: ${s.facts[0].v.charAt(0).toLowerCase()}${s.facts[0].v.slice(1)}` : 'No live offers right now';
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
    props: { stores: list, checked: data.checked },
  });

  out.push({
    path: 'stores',
    template: 'dmStores',
    seo: { title: 'All Stores: Australian Discount Codes A to Z' + SUFFIX, rawTitle: true, description: `Every Australian store on DiscountMate, A to Z, with its best offer right now. Checked ${month(data.checked)}.` },
    schema: [crumbs([{ name: 'Home', path: '' }, { name: 'Stores', path: 'stores' }])],
    props: { stores: list, checked: data.checked },
  });

  for (const s of stores) {
    const path = s.path ?? `${s.slug}-discount-code`;
    const term = s.term ?? 'discount codes';
    const Term = term.replace(/(^|\s)\S/g, (c) => c.toUpperCase());
    const live = s.offers.filter((o) => o.status === 'live');
    const when = month(data.checked);
    const faq = [
      { q: `Does ${s.name} have ${term === 'discount codes' ? 'a discount code' : term} right now?`, a: live.length ? `Yes: ${live.map((o) => o.title).join('; ')}. Each offer above shows where we saw it and when.` : `We haven't found a public code or offer for ${s.name} this week. The store facts below show the other ways to save.` },
      ...s.facts.map((f) => ({ q: `What does ${s.name} say about ${f.k.toLowerCase()}?`, a: `${f.v} (from ${s.name}'s own website).` })),
    ];
    out.push({
      path,
      template: 'dmStore',
      seo: {
        title: `${s.name} ${Term}: Checked ${when}${SUFFIX}`,
        rawTitle: true,
        description: live.length
          ? `${s.name}: ${live.length} offer${live.length === 1 ? '' : 's'} seen on the store's own site, including ${live[0].title.toLowerCase()}. See when each code last worked.`
          : `${s.name} ${term}: none live this week. Store facts, the ways to save and the full code history, checked ${when}.`,
      },
      noindex: s.offers.length < MIN_OFFERS_TO_INDEX,
      lastmod: data.checked,
      schema: [
        crumbs([{ name: 'Home', path: '' }, { name: 'Stores', path: 'stores' }, { name: s.name, path }]),
        { '@context': 'https://schema.org', '@type': 'FAQPage', mainEntity: faq.map((f) => ({ '@type': 'Question', name: f.q, acceptedAnswer: { '@type': 'Answer', text: f.a } })) },
      ],
      props: { store: s, term, faq, checked: data.checked, others: list.filter((o) => o.slug !== s.slug).slice(0, 6) },
    });
  }

  out.push({
    path: 'still-working',
    template: 'dmStill',
    seo: { title: 'Codes That Still Work After Their End Date' + SUFFIX, rawTitle: true, description: 'Australian discount codes past their stated end date that shoppers say still work. Updated live from shopper reports.' },
    schema: [crumbs([{ name: 'Home', path: '' }, { name: 'Still working', path: 'still-working' }])],
    props: { stores: stores.map((s) => ({ slug: s.slug, name: s.name, href: `/${s.path ?? `${s.slug}-discount-code`}`, offers: s.offers.filter((o) => o.kind === 'code').map((o) => ({ id: o.id, code: o.code, title: o.title, ends: o.ends })) })) },
  });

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
