/**
 * Site modules: each brand's list of pages. Kept separate from brands/index.ts
 * because site modules read data snapshots, which only works inside the build.
 */
import type { Route } from '../src/lib/routes';
import { routes as trailers } from './trailers/site';
import { routes as vic } from './vic/site';
import { routes as communityHelpCo } from './community-help-co/site';
import { routes as shortlisted } from './shortlisted/site';
import { routes as tradeAdmin } from './trade-admin/site';
import { routes as paycalc } from './paycalc/site';
import { routes as simonSaysTravel } from './simon-says-travel/site';
import { routes as backyardWild } from './backyard-wild/site';
import { routes as imn } from './imn/site';
import { routes as discountmate } from './discountmate/site';

export const sites: Record<string, () => Route[]> = {
  trailers,
  vic,
  'community-help-co': communityHelpCo,
  shortlisted,
  'trade-admin': tradeAdmin,
  paycalc,
  'simon-says-travel': simonSaysTravel,
  'backyard-wild': backyardWild,
  imn,
  discountmate,
};
