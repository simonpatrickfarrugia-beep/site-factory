/** Content model for DiscountMate. Mirrors data/discountmate/*.json. */
export interface Fact { k: string; v: string; source: string }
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
