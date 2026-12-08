import { defineBrand } from '../../src/lib/brand-schema';
import townData from '../../data/vic/towns.json';

// Footer "Popular towns" on every page: the 24 most-searched published towns (towns.json volume), so each
// gets a sitewide internal link (most sat at position 80–95 in Search Console, Dec 2026).
const TOWN_LIST = ((Array.isArray(townData) ? townData : (townData as any).towns) as any[]);
const popularTowns = TOWN_LIST.filter((t) => t.published && t.kind !== 'suburb')
  .sort((a, b) => (b.volume ?? 0) - (a.volume ?? 0)).slice(0, 24)
  .sort((a, b) => a.name.localeCompare(b.name))
  .map((t) => ({ label: t.name, href: `/${t.slug}` }));

export default defineBrand({
  slug: 'vic',
  name: 'Vic Tours',
  domain: 'victours.com.au',
  launched: true, // live on victours.com.au since 20 Oct 2026

  theme: 'roadtrip',
  // Australian road signage: highway-sign green for places, tourist-sign brown for things to do.
  colors: { brand: '#00653B', accent: '#8A4B26' },
  fonts: { display: 'Overpass', body: 'Source Serif 4' },
  logo: { src: '/logo-mark.svg', alt: '', width: 34, height: 34 },
  favicon: '/favicon.png',
  verify: { 'commission-factory-verification': '63364874a5f44ce9b5877f4ae51960a7', 'impact-site-verification': '93038550-a229-43bb-a100-676b897e1414' },
  shareImage: '/share.png', // default og:image; town, region, trip and collection pages use a town photo

  nav: [
    { label: 'Towns', href: '/towns' },
    { label: 'Weekends', href: '/weekends' },
    { label: 'Road trips', href: '/road-trips' },
    { label: 'Day trips', href: '/day-trips' },
  ],
  footer: [
    { label: 'About', href: '/about' },
    { label: 'How we build our guides', href: '/how-we-build-our-guides' },
    { label: 'Contact', href: '/contact' },
    { label: 'Privacy', href: '/privacy-policy' },
    { label: 'Affiliate disclosure', href: '/affiliate-disclosure' },
  ],
  footerGroups: [{ title: 'Popular towns', links: popularTowns }],
  footerNote:
    'Place details come from OpenStreetMap (© OpenStreetMap contributors, ODbL) and can change. Check opening hours with the venue before you go.',

  seo: {
    titleSuffix: ' | Vic Tours',
    defaultDescription: 'Where to stay, eat and what to do in Victoria’s towns and Melbourne’s neighbourhoods, town by town.',
  },

  data: { source: 'snapshot' },
  forms: [],
  analytics: { ga4Id: 'G-4FYB501KJ1' }, // same property as the old victours.com.au site
  ads: { skimlinksId: '312452X1801045' }, // Skimlinks publisher ID (approved 7 Nov 2026). Leaves direct deals (rel=sponsored) alone.
  payments: { enabled: false },
});
