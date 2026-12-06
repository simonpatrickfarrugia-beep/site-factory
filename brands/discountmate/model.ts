/** Content model for DiscountMate. Mirrors data/discountmate/*.json. */
/** Kinds of "ways to save" beyond codes (the Savings Stack). A fact without `way` is "good to know" (shipping, returns, fees). */
export type Way = 'price-match' | 'loyalty' | 'birthday' | 'student' | 'app' | 'subscribe' | 'refer' | 'sale' | 'trade-in' | 'gift-card';
export interface Fact {
  k: string; v: string; source: string;
  /** Set when this fact is a way to pay less at the store. */
  way?: Way;
  /** Date (YYYY-MM-DD) we last read it on the store's page, if recorded. */
  checked?: string;
}
/** kind: code = a code to copy · signup = the store emails you a code when you join · sale = prices already cut, no code. */
export interface Offer {
  id: string;
  kind: 'code' | 'signup' | 'sale';
  code: string | null;
  title: string;
  value: { type: 'amount' | 'percent'; n: number } | null;
  minSpend: number | null;
  terms: string;
  /** The store's own page where we saw it. */
  source: string;
  firstSeen: string;
  lastSeen: string;
  /** End date the store states, if any. */
  ends: string | null;
  status: 'live' | 'ended';
}
export interface Store {
  slug: string; name: string; url: string; category: string;
  /** Page URL without slashes. Default `<slug>-discount-code`; food uses how people search, e.g. `dominos-vouchers`. */
  path?: string;
  /** What the page calls the offers in its title and heading: "discount codes" (default), "vouchers", "deals", "promo codes". */
  term?: string;
  facts: Fact[]; offers: Offer[]; history: { date: string; text: string }[];
}
export interface Stores { checked: string; note: string; stores: Store[] }
export interface TextPage { title: string; seoTitle?: string; description: string; paragraphs: string[] }
export type Pages = Record<'about' | 'contact' | 'how-we-check-codes' | 'how-we-make-money' | 'privacy-policy', TextPage>;

/** A sale event page (/sales/<slug>), e.g. Boxing Day. Data: data/discountmate/sales.json. */
export interface SaleStore {
  name: string;
  /** DiscountMate store slug, when the store has a page here. */
  store?: string;
  url: string;
  /** announced = the store's own page gives a date; waiting = not announced yet (re-checked by the worker). */
  status: 'announced' | 'waiting';
  starts: string | null;
  ends: string | null;
  detail: string | null;
  source: string;
  checked: string;
}
export interface SaleEvent {
  slug: string; name: string; year: number; date: string; checked: string;
  facts: { k: string; v: string; source: string }[];
  stores: SaleStore[];
}
export interface Sales { events: SaleEvent[] }
