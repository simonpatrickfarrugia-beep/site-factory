import { defineBrand } from '../../src/lib/brand-schema';

export default defineBrand({
  slug: 'discountmate',
  // AU discount codes site, promoted 1 Dec 2026 (project doc DISCOUNT-CODES.md). Domain not bought yet.
  name: 'DiscountMate',
  domain: 'discountmate.com.au',
  launched: true, // live on discountmate.com.au from 1 Dec 2026 (store pages stay noindex until they have 3+ offers)

  theme: 'receipt',
  // Eucalypt green (trust, "checked") on a cool leaf-white; wattle yellow only on the code itself, like a price sticker.
  colors: { brand: '#1F4D3A', accent: '#F2C230' },
  // Gabarito: chunky, friendly headlines with an Aussie-shopfront feel. Atkinson Hyperlegible: built for reading
  // codes letter by letter on a phone at checkout (0/O and 1/l/I are distinct).
  fonts: { display: 'Gabarito', body: 'Atkinson Hyperlegible' },
  logo: { src: '/logo-mark.svg', alt: '', width: 30, height: 30 },
  wordmark: 'DiscountMate',
  favicon: '/favicon.svg',
  shareImage: '/share.png', // default og:image: logo + tagline, no dated figures so it never goes stale (auto-fix, 3 Dec 2026)

  nav: [
    { label: 'Stores', href: '/stores' },
    { label: 'Still working', href: '/still-working' },
    { label: 'Sunday list', href: '/#signup' },
  ],
  footer: [
    { label: 'How we check codes', href: '/how-we-check-codes' },
    { label: 'How we make money', href: '/how-we-make-money' },
    { label: 'About', href: '/about' },
    { label: 'Contact', href: '/contact' },
    { label: 'Privacy', href: '/privacy-policy' },
  ],
  footerNote: 'DiscountMate is run by Independent Media Network Pty Ltd, Melbourne. Some store links may earn us a commission; it never changes which codes we show or the order they appear in.',

  seo: {
    titleSuffix: ' | DiscountMate',
    defaultDescription: 'Australian discount codes, checked and timestamped. See when each code last worked, copy it in one tap, and see every store’s sale history.',
  },

  data: { source: 'snapshot' },
  forms: [],
  analytics: { ga4Id: 'G-ZV7EP77DRH' }, // GA4 property "DiscountMate" 566468474 (1 Dec 2026)
  payments: { enabled: false },
});
