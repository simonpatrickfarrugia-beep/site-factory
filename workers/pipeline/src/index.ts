/**
 * Trailer pipeline Worker for movietrailer.channel (replaces the Make scenarios).
 *
 * Runs on Cron Triggers (see wrangler.jsonc). Each run reads the site's data
 * files from GitHub, does its job, and commits the result as one commit.
 * A commit that changes movies.json rebuilds and deploys the site.
 *
 * Manual run (handy for testing from a phone):
 *   https://trailer-pipeline.<account>.workers.dev/run/intake?key=RUN_KEY&dry=1
 *   jobs: intake | enrich | recheck | demand | catalogue | collections ;  dry=1 shows what would change without committing.
 */
import { media } from './media';
import { enrich, intake, maxYear, recheck, type QueueItem, type Movie, type Result, type State } from './jobs';
import { commitFiles, readFiles, StaleError, type Repo } from './github';
import { channelFeed, omdbById, omdbFind, omdbLookup, omdbYearsForTitle, brainstormNiches, brainstormStats, judgeNiche, pickCategories, setAnthropicWorkspace, suggestCandidates, writeCollectionCopy, writeCopy } from './sources';
import { buildCollections, minFilmsFor, winnable, MIN_OPENNESS, PERSON_MIN_FILMS, type Idea, type MovieCollection } from './collections';
import { siteCheck, type SiteCheckRequest } from './sitecheck';
import { ga4Batch, googleAccessToken, inspectUrl, searchAnalytics, youtubeSearch, type Ga4Row, type UrlInspection } from './google';
/** GA4's earliest allowed date: "all time" reports start here and simply return nothing before a site existed. */
const ALL_TIME_START = '2015-08-14';
import { buildStats, buildTraffic } from './stats';
import { calibrate, estimateMoney, moneyReport, type Measured, nicheReport, scoreNiche, type AffiliateCatalog, type Niche } from './niches';
import { buildDemandReport } from './demand';
import { pickTrailer, sameFilmTitle } from './titles';
import { buildCatalogue, type Candidate } from './catalogue';
import { buildTravelData, upsertArchive, type ArchiveMonth, type TravelTerms } from './travel';
import { cleanKeyword, domainTraffic, easyKeywords, keywordDifficulty, keywordIdeas, searchVolumes, serpTop10, type SerpResult } from './dataforseo';
import { MARKETS, PROMOTE, discoverReport, domainFree, measure, qualifies, type Discovered } from './discover';
import { COMPETITION_VERSION, competitionReport, pickKeywords, rootDomain, scoreCompetition, type Competition } from './competition';

export interface Env {
  /** Fine-grained GitHub token: Contents read & write on the site-factory repo only. */
  GITHUB_TOKEN: string;
  OMDB_API_KEY: string;
  ANTHROPIC_API_KEY: string;
  /** Google Cloud API key with YouTube Data API v3 enabled (finds trailers for back-catalogue films). */
  YOUTUBE_API_KEY?: string;
  /** Google service account JSON key; the account is added as a user on the Search Console property. */
  GSC_SERVICE_ACCOUNT?: string;
  /** DataForSEO API login and password (Dashboard → API Access). Search volumes for catalogue candidates. */
  DATAFORSEO_LOGIN?: string;
  DATAFORSEO_PASSWORD?: string;
  /** Any long random string; needed for the manual /run URL. */
  RUN_KEY?: string;
  /** R2 bucket trailer-films: free classic movies (uploads only; the site Worker serves them). */
  FILMS?: R2Bucket;
  REPO: string; // "owner/name"
  BRANCH: string;
  CHANNELS: string; // JSON array of YouTube channel IDs
  ANTHROPIC_MODEL: string;
  ANTHROPIC_WORKSPACE_ID?: string; // only needed when the API key isn't scoped to a workspace
  ENRICH_LIMIT: string;
  RECHECK_LIMIT: string;
  GSC_SITE: string; // Search Console property: sc-domain:movietrailer.channel (Domain property) or a URL-prefix property
  NICHES_PER_RUN?: string; // ideas scored per niche-finder run
  DISCOVER_PER_RUN?: string; // ideas proposed and screened per weekly discovery run (default 15, max 25)
  COMPETITION_PER_RUN?: string;
  COLLCHECK_PER_RUN?: string; // collection ideas checked per collcheck run
  STATS_SITES?: string; // JSON list of { name, path, ga4, gsc } for the dashboards
  GA4_PROPERTY?: string; // GA4 property ID (number) for the dashboard stats
  INDEXNOW_KEY?: string; // public key; brands/<slug>/public/<key>.txt holds the same value
  SITE_HOST?: string; // e.g. www.movietrailer.channel
  MIN_AGE_YEARS: string; // only films at least this old are added ("0" = no cutoff)
  AVAILABLE_AFTER_DAYS?: string; // publish only films out at least this many days (rentable/streamable)
  CATALOGUE_REFILL_BELOW?: string; // top up candidates when fewer than this are waiting
  CATALOGUE_REFILL_COUNT?: string; // films Claude suggests per top-up
  CATALOGUE_PER_RUN: string; // candidates queued per weekly run
  CATALOGUE_MIN_VOLUME: string; // ignore candidates with fewer monthly searches
  DATAFORSEO_LOCATION: string; // Google Ads location code, e.g. 2036 = Australia
  DATAFORSEO_LOCATION_NAME: string;
  COLLECTIONS_PER_RUN: string; // new collection pages per monthly run
  COLLECTION_MIN_FILMS: string;
  COLLECTION_MIN_VOLUME: string;
  /** KV namespace holding the last runs of each job (read by the daily health check via /status). */
  STATUS?: KVNamespace;
}

type Job = 'intake' | 'enrich' | 'recheck' | 'demand' | 'catalogue' | 'collections' | 'stats' | 'niches' | 'towns' | 'keywords' | 'competition' | 'collcheck' | 'ratings' | 'discover' | 'travel' | 'indexcheck' | 'indexcheck-vic' | 'indexcheck-paycalc';

/**
 * Workers Free allows 5 cron schedules per ACCOUNT, so the pipeline uses two (see wrangler.jsonc)
 * and picks the job from the UTC hour and day. One job per run keeps each run inside the 50-call budget.
 */
const INTAKE_CRON = '0 */12 * * *';
const DAILY_CRON = '0 18-21 * * *'; // fires 18:00, 19:00, 20:00, 21:00 UTC (05:00–08:00 Melbourne, AEDT)
const CATALOGUE_DAYS = [1, 8, 15, 22, 29]; // ~weekly

function jobFor(cron: string, at: Date): Job | null {
  if (cron === INTAKE_CRON) return 'intake';
  if (cron !== DAILY_CRON) throw new Error(`Unknown cron "${cron}"`);
  const hour = at.getUTCHours();
  const day = at.getUTCDate();
  if (hour === 18) {
    if (day <= 4) return day === 1 ? 'recheck' : day === 2 ? 'demand' : day === 3 ? 'collections' : 'ratings'; // 05:00 Melbourne on the 2nd / 3rd / 4th / 5th
    // Weekly niche cycle (05:00 Melbourne): Sunday discover → Monday score → Tuesday competition check.
    // In the first days of a month the monthly jobs win and that step waits a week (each job works through its backlog).
    const wd = at.getUTCDay(); // 6 = Saturday UTC = Sunday morning Melbourne
    return wd === 6 ? 'discover' : wd === 0 ? 'niches' : wd === 1 ? 'competition' : null;
  }
  if (hour === 19) return 'stats'; // 06:00 Melbourne, every day: fresh numbers for the morning dashboard (/hq/traffic) and the 08:41 report
  if (hour === 20) return CATALOGUE_DAYS.includes(day) ? 'catalogue' : day === 2 ? 'collcheck' : day === 5 ? 'travel' : null; // 07:00 Melbourne (collcheck on the 3rd, before collections on the 4th)
  if (hour === 21) return 'enrich'; // daily, 08:00 Melbourne (moved from 06:00 on 29 Oct 2026 so stats run first)
  return null;
}

const MOVIES = 'data/trailers/movies.json';
const QUEUE = 'data/trailers/queue.json';
const COLLECTIONS = 'data/trailers/collections.json';
const CANDIDATES = 'data/trailers/candidates.json';
const CATALOGUE_REPORT = 'reports/trailers/catalogue.md';
const IDEAS = 'data/trailers/collection-ideas.json';
const COLLECTIONS_REPORT = 'reports/trailers/collections.md';
const COLLCHECK_REPORT = 'reports/trailers/collection-competition.md';
const STATS = 'data/trailers/stats.json';
const NICHES = 'hq/niches.json';
const VIC_TOWNS = 'data/vic/towns.json';
const KEYWORDS = 'hq/keywords.json';
const KEYWORDS_REPORT = 'hq/reports/keywords.md';
const VIC_TOWNS_REPORT = 'reports/vic/towns.md';
const NICHES_REPORT = 'hq/reports/niches.md';
const DISCOVER = 'hq/discover.json';
const DISCOVER_REPORT = 'hq/reports/discover.md';
const COMPETITION_REPORT = 'hq/reports/competition.md';
const FINANCE = 'hq/finance.json';
const TRAVEL_TERMS = 'data/simon-says-travel/terms.json';
const TRAVEL_DATA = 'data/simon-says-travel/trends.json';
const TRAVEL_ARCHIVE = 'data/simon-says-travel/archive.json';
/** Only affiliate-link clicks count toward the click rate (not website, map, call or JustWatch clicks). */
const AFFILIATE_CTA = new Set(['prime', 'disc', 'book_stay', 'book_tour', 'book_car']);
const statsPaths = (env: Env) => (JSON.parse(env.STATS_SITES || '[]') as { path: string }[]).map((s) => s.path);
const AFFILIATES = 'hq/affiliate-programs.json';

/** Workers free plan allows 50 outgoing calls per run; GitHub reads/commit use up to 8. */
const CALL_BUDGET = 50 - 9;

export default {
  async scheduled(event: ScheduledController, env: Env, ctx: ExecutionContext) {
    const job = jobFor(event.cron, new Date(event.scheduledTime));
    if (!job) return; // nothing scheduled in this slot today
    ctx.waitUntil(tracked(job, env, false, 'schedule').then((out) => console.log(JSON.stringify({ ...out, report: undefined }))).catch((e) => console.error(e)));
  },

  async fetch(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);
    const m = url.pathname.match(/^\/run\/(intake|enrich|recheck|demand|catalogue|collections|stats|niches|competition|collcheck|towns|keywords|ratings|discover|travel|indexcheck|indexcheck-vic|indexcheck-paycalc)$/);
    if (url.pathname === '/status') {
      if (!env.RUN_KEY || url.searchParams.get('key') !== env.RUN_KEY) return new Response('Forbidden\n', { status: 403 });
      const status = (await env.STATUS?.get('runs', 'json')) ?? {};
      return Response.json(status, { headers: { 'cache-control': 'no-store' } });
    }
    // Read-only keyword volume lookup for chat sessions: /lookup/volumes?key=…&kw=a|b|c&loc=2840 (US). ~US$0.09 per call.
    if (url.pathname === '/lookup/volumes') {
      if (!env.RUN_KEY || url.searchParams.get('key') !== env.RUN_KEY) return new Response('Forbidden\n', { status: 403 });
      if (!env.DATAFORSEO_LOGIN || !env.DATAFORSEO_PASSWORD) return Response.json({ error: 'DataForSEO not configured' }, { status: 500 });
      const kws = (url.searchParams.get('kw') ?? '').split('|').map((k) => k.trim()).filter(Boolean).slice(0, 1000);
      if (!kws.length) return Response.json({ error: 'no keywords' }, { status: 400 });
      const vols = await searchVolumes(env.DATAFORSEO_LOGIN, env.DATAFORSEO_PASSWORD, kws, Number(url.searchParams.get('loc') ?? 2840));
      return Response.json({ volumes: Object.fromEntries(kws.map((k) => [k, vols.get(cleanKeyword(k)) ?? null])) }, { headers: { 'cache-control': 'no-store' } });
    }
    // Site check (scripts/sitecheck/run.py): Google top 10 per search + index status per page. Read-only, ~US$0.002 per search.
    if (url.pathname === '/sitecheck' && req.method === 'POST') {
      if (!env.RUN_KEY || url.searchParams.get('key') !== env.RUN_KEY) return new Response('Forbidden\n', { status: 403 });
      try {
        return Response.json(await siteCheck(env, (await req.json()) as SiteCheckRequest), { headers: { 'cache-control': 'no-store' } });
      } catch (e) {
        return Response.json({ error: (e as Error).message }, { status: 500 });
      }
    }
    // Film uploads for the free classic movies (see ./media.ts).
    if (url.pathname.startsWith('/media/')) {
      if (!env.RUN_KEY || url.searchParams.get('key') !== env.RUN_KEY) return new Response('Forbidden\n', { status: 403 });
      return media(req, url, env.FILMS);
    }
    if (!m) return new Response('Trailer pipeline. Runs on a schedule.\n', { status: url.pathname === '/' ? 200 : 404 });
    if (!env.RUN_KEY || url.searchParams.get('key') !== env.RUN_KEY) return new Response('Forbidden\n', { status: 403 });
    try {
      const out = await tracked(m[1] as Job, env, url.searchParams.get('dry') === '1', 'manual');
      // The demand report reads better as text than inside JSON.
      if (out.report && url.searchParams.get('format') !== 'json')
        return new Response(out.report, { headers: { 'content-type': 'text/markdown; charset=utf-8', 'cache-control': 'no-store' } });
      return Response.json(out, { headers: { 'cache-control': 'no-store' } });
    } catch (e) {
      return Response.json({ error: (e as Error).message }, { status: 500 });
    }
  },
};

/** One stored line per run: when, how it was started, ok or not, and a short summary. */
interface RunRecord { at: string; via: 'schedule' | 'manual'; ok: boolean; summary: string }
async function record(env: Env, job: Job, rec: RunRecord) {
  if (!env.STATUS) return;
  try {
    const all = ((await env.STATUS.get('runs', 'json')) ?? {}) as Record<string, RunRecord[]>;
    all[job] = [rec, ...(all[job] ?? [])].slice(0, 5);
    await env.STATUS.put('runs', JSON.stringify(all));
  } catch (e) {
    console.error('status write failed', e);
  }
}
async function tracked(job: Job, env: Env, dryRun: boolean, via: 'schedule' | 'manual') {
  const at = new Date().toISOString();
  try {
    const out = await run(job, env, dryRun);
    if (!dryRun) await record(env, job, { at, via, ok: true, summary: (out.log ?? []).join(' | ').slice(0, 300) });
    return out;
  } catch (e) {
    if (!dryRun) await record(env, job, { at, via, ok: false, summary: (e as Error).message.slice(0, 300) });
    throw e;
  }
}

const NEEDS: Record<Job, (keyof Env)[]> = {
  intake: ['GITHUB_TOKEN'],
  ratings: ['GITHUB_TOKEN', 'OMDB_API_KEY'],
  enrich: ['GITHUB_TOKEN', 'OMDB_API_KEY', 'ANTHROPIC_API_KEY'],
  recheck: ['GITHUB_TOKEN', 'OMDB_API_KEY', 'ANTHROPIC_API_KEY'],
  demand: ['GITHUB_TOKEN', 'GSC_SERVICE_ACCOUNT'],
  catalogue: ['GITHUB_TOKEN'],
  collections: ['GITHUB_TOKEN', 'ANTHROPIC_API_KEY'],
  stats: ['GITHUB_TOKEN', 'GSC_SERVICE_ACCOUNT'],
  niches: ['GITHUB_TOKEN', 'DATAFORSEO_LOGIN', 'DATAFORSEO_PASSWORD', 'ANTHROPIC_API_KEY'],
  towns: ['GITHUB_TOKEN', 'DATAFORSEO_LOGIN', 'DATAFORSEO_PASSWORD'],
  keywords: ['GITHUB_TOKEN', 'DATAFORSEO_LOGIN', 'DATAFORSEO_PASSWORD'],
  competition: ['GITHUB_TOKEN', 'DATAFORSEO_LOGIN', 'DATAFORSEO_PASSWORD'],
  discover: ['GITHUB_TOKEN', 'DATAFORSEO_LOGIN', 'DATAFORSEO_PASSWORD', 'ANTHROPIC_API_KEY'],
  collcheck: ['GITHUB_TOKEN', 'DATAFORSEO_LOGIN', 'DATAFORSEO_PASSWORD'],
  travel: ['GITHUB_TOKEN', 'DATAFORSEO_LOGIN', 'DATAFORSEO_PASSWORD'],
  indexcheck: ['GITHUB_TOKEN', 'GSC_SERVICE_ACCOUNT'],
  'indexcheck-vic': ['GITHUB_TOKEN', 'GSC_SERVICE_ACCOUNT'],
  'indexcheck-paycalc': ['GITHUB_TOKEN', 'GSC_SERVICE_ACCOUNT'],
};

export async function run(job: Job, env: Env, dryRun: boolean) {
  for (const k of NEEDS[job]) if (!env[k]) throw new Error(`Secret ${k} is not set`);
  setAnthropicWorkspace(env.ANTHROPIC_WORKSPACE_ID);
  const [owner, name] = env.REPO.split('/');
  const repo: Repo = { token: env.GITHUB_TOKEN, owner, name, branch: env.BRANCH };

  const files =
    job === 'travel'
      ? [TRAVEL_TERMS, TRAVEL_ARCHIVE]
      : job === 'indexcheck'
      ? [VIC_TOWNS]
      : job === 'indexcheck-vic' || job === 'indexcheck-paycalc'
      ? [] // only the branch sha: keeps the 50-call budget for inspections
      : job === 'keywords'
      ? [KEYWORDS]
      : job === 'towns'
      ? [VIC_TOWNS]
      : job === 'niches'
      ? [NICHES, AFFILIATES, FINANCE, ...statsPaths(env)]
      : job === 'competition'
      ? [NICHES, AFFILIATES]
      : job === 'discover'
      ? [NICHES, DISCOVER]
      : job === 'collcheck'
      ? [IDEAS]
      : job === 'stats'
      ? [] // statsJob only needs the branch sha; reading files cost 3 of the 50 calls (7 sites broke it on 17 Nov)
      :
    job === 'demand' || job === 'collections'
      ? [MOVIES, COLLECTIONS, ...(job === 'collections' ? [IDEAS] : [])]
      : job === 'catalogue'
        ? [MOVIES, QUEUE, CANDIDATES]
        : [MOVIES, QUEUE];
  const snap = await readFiles(repo, files);
  const now = new Date();
  const minAgeYears = Number(env.MIN_AGE_YEARS ?? '10') || 0;

  if (job === 'ratings') return ratingsJob(env, repo, snap, now, dryRun);
  if (job === 'demand') return demand(env, repo, snap, now, dryRun, maxYear({ now, minAgeYears }));
  if (job === 'catalogue') return catalogue(env, repo, snap, now, dryRun, maxYear({ now, minAgeYears }));
  if (job === 'stats') return statsJob(env, repo, snap, now, dryRun);
  if (job === 'niches') return nichesJob(env, repo, snap, now, dryRun);
  if (job === 'competition') return competitionJob(env, repo, snap, now, dryRun);
  if (job === 'discover') return discoverJob(env, repo, snap, now, dryRun);
  if (job === 'collcheck') return collcheckJob(env, repo, snap, now, dryRun);
  if (job === 'towns') return townsJob(env, repo, snap, now, dryRun);
  if (job === 'keywords') return keywordsJob(env, repo, snap, now, dryRun);
  if (job === 'travel') return travelJob(env, repo, snap, now, dryRun);
  if (job === 'indexcheck' || job === 'indexcheck-vic' || job === 'indexcheck-paycalc') return indexCheckJob(env, repo, snap, now, dryRun, job);
  if (job === 'collections') return collectionsJob(env, repo, snap, now, dryRun, maxYear({ now, minAgeYears }));

  const state: State = {
    movies: JSON.parse(snap.files[MOVIES]) as Movie[],
    queue: snap.files[QUEUE] ? (JSON.parse(snap.files[QUEUE]) as QueueItem[]) : [],
  };

  const budget = { left: CALL_BUDGET };
  const svc = {
    feed: channelFeed,
    // Fallback search costs up to 2 extra calls; keep 3 in reserve for the item's trailer search and Claude copy.
    omdb: async (t: string, y: number | null, imdbId?: string | null) =>
      (imdbId ? await omdbById(env.OMDB_API_KEY, imdbId) : null) ??
      omdbFind(env.OMDB_API_KEY, t, y, sameFilmTitle, () => (budget.left > 3 ? (budget.left--, true) : false)),
    sameTitle: (t: string) => omdbYearsForTitle(env.OMDB_API_KEY, t),
    copy: (m: Parameters<typeof writeCopy>[2]) => writeCopy(env.ANTHROPIC_API_KEY, env.ANTHROPIC_MODEL, m),
    trailer: async (title: string, year: string | null) => {
      if (!env.YOUTUBE_API_KEY) throw new Error('Secret YOUTUBE_API_KEY is not set');
      const hit = pickTrailer(await youtubeSearch(env.YOUTUBE_API_KEY, `${title} ${year ?? ''} official trailer`), title, year);
      return hit ? { youtubeId: hit.youtubeId, title: hit.title } : null;
    },
    budget,
    now,
    minAgeYears,
    availableAfterDays: Number(env.AVAILABLE_AFTER_DAYS ?? '90') || 0,
  };

  let result: Result;
  if (job === 'intake') result = await intake(state, JSON.parse(env.CHANNELS) as string[], svc);
  else if (job === 'enrich') result = await enrich(state, svc, Number(env.ENRICH_LIMIT) || 15);
  else result = await recheck(state, svc, Number(env.RECHECK_LIMIT) || 20);

  const changes: Record<string, string> = {};
  if (result.moviesChanged) changes[MOVIES] = JSON.stringify(state.movies, null, 1) + '\n';
  if (result.queueChanged) changes[QUEUE] = JSON.stringify(state.queue, null, 1) + '\n';

  const commit = await save(repo, snap.sha, changes, commitMessage(job, result), dryRun, result.log);
  return { job, dryRun, commit, ...result, callsLeft: svc.budget.left, report: undefined as string | undefined };
}

type Snap = { sha: string; files: Record<string, string> };

async function collectionsJob(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean, newest: number | null) {
  const login = env.DATAFORSEO_LOGIN;
  const password = env.DATAFORSEO_PASSWORD;
  const out = await buildCollections(
    JSON.parse(snap.files[MOVIES]) as Movie[],
    JSON.parse(snap.files[COLLECTIONS]) as MovieCollection[],
    snap.files[IDEAS] ? (JSON.parse(snap.files[IDEAS]) as Idea[]) : [],
    {
      now,
      perRun: Number(env.COLLECTIONS_PER_RUN) || 3,
      minFilms: Number(env.COLLECTION_MIN_FILMS) || 6,
      minFilmsForIdea: 3,
      minVolume: Number(env.COLLECTION_MIN_VOLUME) || 100,
      location: env.DATAFORSEO_LOCATION_NAME || 'United States',
      volumes: login && password ? (kw) => searchVolumes(login, password, kw, Number(env.DATAFORSEO_LOCATION) || 2840) : null,
      copy: (name, films) => writeCollectionCopy(env.ANTHROPIC_API_KEY, env.ANTHROPIC_MODEL, name, films),
      budget: { left: CALL_BUDGET },
      maxYear: newest,
    },
  );
  const changes: Record<string, string> = { [COLLECTIONS_REPORT]: out.report };
  if (out.changed) changes[IDEAS] = JSON.stringify(out.ideas, null, 1) + '\n';
  if (out.created.length) changes[COLLECTIONS] = JSON.stringify(out.collections, null, 1) + '\n';
  // New collection pages change the site, so those commits run CI; report-only commits skip it.
  const title = out.created.length ? `Pipeline: add ${out.created.length} collection page(s)` : `Pipeline (collections): update ideas [skip ci]`;
  const commit = await save(repo, snap.sha, changes, `${title}\n\n${out.log.join('\n')}`, dryRun, out.log);
  return {
    job: 'collections' as const,
    dryRun,
    commit,
    log: out.log,
    added: out.created,
    queued: [] as string[],
    moviesChanged: false,
    queueChanged: false,
    callsLeft: null,
    report: out.report,
  };
}

async function catalogue(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean, newest: number | null) {
  const login = env.DATAFORSEO_LOGIN;
  const password = env.DATAFORSEO_PASSWORD;
  const out = await buildCatalogue(
    snap.files[CANDIDATES] ? (JSON.parse(snap.files[CANDIDATES]) as Candidate[]) : [],
    JSON.parse(snap.files[MOVIES]) as Movie[],
    snap.files[QUEUE] ? (JSON.parse(snap.files[QUEUE]) as QueueItem[]) : [],
    {
      maxYear: newest,
      perRun: Number(env.CATALOGUE_PER_RUN) || 10,
      minVolume: Number(env.CATALOGUE_MIN_VOLUME) || 0,
      now,
      location: env.DATAFORSEO_LOCATION_NAME || 'United States',
      volumes:
        login && password ? (kw) => searchVolumes(login, password, kw, Number(env.DATAFORSEO_LOCATION) || 2840) : null,
      suggest: env.ANTHROPIC_API_KEY
        ? (themes, known, count) => suggestCandidates(env.ANTHROPIC_API_KEY, env.ANTHROPIC_MODEL, themes, known, count)
        : null,
      refillBelow: Number(env.CATALOGUE_REFILL_BELOW ?? '50') || 0,
      refillCount: Number(env.CATALOGUE_REFILL_COUNT ?? '60') || 60,
    },
  );
  const changes: Record<string, string> = { [CATALOGUE_REPORT]: out.report };
  if (out.changed) {
    changes[CANDIDATES] = JSON.stringify(out.candidates, null, 1) + '\n';
    changes[QUEUE] = JSON.stringify(out.queue, null, 1) + '\n';
  }
  const commit = await save(repo, snap.sha, changes, `Pipeline (catalogue): ${out.log[0]} [skip ci]\n\n${out.log.join('\n')}`, dryRun, out.log);
  return {
    job: 'catalogue' as const,
    dryRun,
    commit,
    log: out.log,
    added: [] as string[],
    queued: out.queued,
    moviesChanged: false,
    queueChanged: out.changed,
    callsLeft: null,
    report: out.report,
  };
}

async function demand(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean, newest: number | null) {
  // Search Console data lags about 2 days; use the last 28 complete days.
  const day = (offset: number) => new Date(now.getTime() - offset * 86400000).toISOString().slice(0, 10);
  const start = day(30);
  const end = day(3);
  const token = await googleAccessToken(env.GSC_SERVICE_ACCOUNT!, 'https://www.googleapis.com/auth/webmasters.readonly');
  const [queries, pageQueries] = await Promise.all([
    searchAnalytics(token, env.GSC_SITE, start, end, ['query']),
    searchAnalytics(token, env.GSC_SITE, start, end, ['query', 'page']),
  ]);
  const report = buildDemandReport({
    site: env.GSC_SITE.replace(/\/$/, ''),
    start,
    end,
    queries,
    pageQueries,
    movies: JSON.parse(snap.files[MOVIES]),
    collections: JSON.parse(snap.files[COLLECTIONS]),
  }, { maxYear: newest });
  const path = `reports/trailers/demand-${end.slice(0, 7)}.md`;
  const log = [
    `Demand: ${queries.length} searches analysed; ${report.films.length} film ideas, ${report.themes.filter((t) => !t.existing).length} new collection ideas. Saved to ${path}.`,
  ];
  const commit = await save(repo, snap.sha, { [path]: report.markdown }, `Pipeline: demand report ${start} to ${end} [skip ci]\n\n${log[0]}`, dryRun, log);
  return {
    job: 'demand' as const,
    dryRun,
    commit,
    log,
    added: [] as string[],
    queued: [] as string[],
    moviesChanged: false,
    queueChanged: false,
    callsLeft: null,
    report: report.markdown,
  };
}

/**
 * Refresh IMDb scores from OMDb. Films imported from Webflow carry rounded scores (8 instead of 8.2), and the film
 * pages quote the score. Each film is checked once (ratingCheckedAt); after that the monthly run refreshes the oldest.
 */
async function ratingsJob(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean) {
  const movies = JSON.parse(snap.files[MOVIES]) as (Movie & { ratingCheckedAt?: string })[];
  // Films missing facts (director, cast, runtime, score) go first: their pages are thin until OMDb fills them in.
  const gaps = (m: Movie) => !m.director || !m.cast.filter((c) => c !== 'N/A').length || !m.runtimeMinutes || m.imdbRating === null;
  const due = [...movies]
    .sort((a, b) => Number(gaps(b)) - Number(gaps(a)) || (a.ratingCheckedAt ?? '').localeCompare(b.ratingCheckedAt ?? ''))
    .slice(0, 18);
  // Workers allow 50 subrequests per run (the job failed with "Too many subrequests" on 5 Dec 2026 at 40 films + 40 extra
  // calls). 18 films + 14 extra OMDb calls + the GitHub read/write stay well under it; the job runs monthly and catches up.
  let filled = 0, extra = 14;
  let changed = 0, checked = 0;
  const notes: string[] = [];
  for (const m of due) {
    let found;
    try {
      // Films with gaps get the fuller search (t= misses many classics); at most 14 extra calls a run.
      found = gaps(m)
        ? await omdbFind(env.OMDB_API_KEY, m.name, Number(m.year) || null, sameFilmTitle, () => (extra > 0 ? (extra--, true) : false))
        : await omdbLookup(env.OMDB_API_KEY, m.name, Number(m.year) || null);
    } catch (e) {
      notes.push(`OMDb failed for "${m.name}": ${(e as Error).message}`);
      if (/limit/i.test((e as Error).message)) break;
      continue;
    }
    checked++;
    m.ratingCheckedAt = now.toISOString();
    const r = Number(found?.imdbRating);
    // A jump of more than 1.5 points usually means OMDb matched a different film with the same title: flag, don't save.
    if (found && Number.isFinite(r) && m.imdbRating !== null && Math.abs(r - m.imdbRating) > 1.5) {
      notes.push(`CHECK ${m.name}: OMDb says ${r}, we have ${m.imdbRating}; not changed`);
      continue;
    }
    // A different director means OMDb matched another film with the same title and year (6 Dec 2026: a podcast episode
    // called "The Evil Dead" and a 2002 "Hero" by another director): flag it and save nothing from it.
    const dir = found && found.Director && found.Director !== 'N/A' ? found.Director : null;
    if (found && dir && m.director && !dir.includes(m.director.split(',')[0].trim())) {
      notes.push(`CHECK ${m.name} (${m.year}): director is ${m.director}, OMDb says ${dir}; nothing saved`);
      continue;
    }
    // Fill only empty facts, and only when OMDb has the same title and exact year (never overwrite what we hold).
    if (found && String(found.Year).slice(0, 4) === String(m.year) && sameFilmTitle(m.name, found.Title)) {
      const na = (v: string | undefined) => (!v || v === 'N/A' ? null : v);
      const got: string[] = [];
      const cast = (na(found.Actors) ?? '').split(',').map((s) => s.trim()).filter(Boolean);
      const runtime = parseInt(found.Runtime, 10);
      if (!m.director && na(found.Director)) (m.director = na(found.Director)), got.push('director');
      if (!m.cast.filter((c) => c !== 'N/A').length && cast.length) (m.cast = cast), got.push('cast');
      if (!m.runtimeMinutes && Number.isFinite(runtime) && runtime > 0) (m.runtimeMinutes = runtime), got.push('runtime');
      if ((!m.synopsis || m.synopsis === 'N/A') && na(found.Plot)) (m.synopsis = na(found.Plot)), got.push('plot');
      if ((!m.boxOffice || m.boxOffice === 'N/A') && na(found.BoxOffice)) (m.boxOffice = na(found.BoxOffice)), got.push('box office');
      if (got.length) {
        notes.push(`${m.name}: added ${got.join(', ')}`);
        m.updated = now.toISOString();
        filled++;
      }
    }
    if (found && String(found.Year).slice(0, 4) === String(m.year) && Number.isFinite(r) && r > 0 && r !== m.imdbRating) {
      notes.push(`${m.name}: ${m.imdbRating ?? '-'} → ${r}`);
      m.imdbRating = r;
      changed++;
    }
  }
  const left = movies.filter((m) => !m.ratingCheckedAt).length;
  const log = [`Ratings: checked ${checked}, updated ${changed}, facts added to ${filled}; ${left} never checked.`, ...notes.slice(0, 20)];
  const commit = checked
    ? await save(repo, snap.sha, { [MOVIES]: JSON.stringify(movies, null, 1) + '\n' }, changed || filled ? `Pipeline: IMDb scores refreshed (${changed} changed, facts added to ${filled})` : 'Pipeline: IMDb scores checked [skip ci]', dryRun, log)
    : null;
  return { job: 'ratings' as const, dryRun, commit, log, added: [] as string[], queued: [] as string[], moviesChanged: changed + filled > 0, queueChanged: false, callsLeft: null, report: undefined as string | undefined };
}

/** Sites whose dashboards the daily `stats` job refreshes (STATS_SITES in wrangler.jsonc). */
interface StatsSite {
  name: string;
  path: string; // e.g. data/vic/stats.json
  ga4?: string; // GA4 property ID (number); the service account must be a Viewer
  gsc?: string; // Search Console property, e.g. sc-domain:victours.com.au
}
const statsSites = (env: Env): StatsSite[] => {
  try {
    const list = JSON.parse(env.STATS_SITES ?? '') as StatsSite[];
    if (Array.isArray(list) && list.length) return list;
  } catch {
    /* fall back to the trailer site */
  }
  return [{ name: 'trailers', path: STATS, ga4: env.GA4_PROPERTY, gsc: env.GSC_SITE }];
};

async function statsJob(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean) {
  const day = (n: number) => new Date(now.getTime() - n * 86400000).toISOString().slice(0, 10);
  const period = { start: day(28), end: day(1) };
  const gscPeriod = { start: day(30), end: day(3) }; // Search Console lags ~3 days
  const log: string[] = [];
  const changes: Record<string, string> = {};
  let email = 'the service account';
  try {
    email = (JSON.parse(env.GSC_SERVICE_ACCOUNT!) as { client_email: string }).client_email;
  } catch {
    /* keep the generic name */
  }
  // One token for both APIs (scopes are space-separated): saves a call.
  const token = await googleAccessToken(
    env.GSC_SERVICE_ACCOUNT!,
    'https://www.googleapis.com/auth/analytics.readonly https://www.googleapis.com/auth/webmasters.readonly',
  ).catch(() => null);
  const gaToken = token;
  const gscToken = token;

  // Call budget: Workers Free allows 50 outbound calls per run. Fixed cost: Google token 1 + branch read 1 + commit 4.
  // Each site costs 3 GA4 batches + 3 Search Console calls. Sites that don't fit keep yesterday's file and,
  // because the order rotates daily, go first on a later run.
  let budget = 50 - 6 - 1; // 1 spare
  const all = statsSites(env);
  const start = Math.floor(now.getTime() / 86400000) % all.length;
  const ordered = [...all.slice(start), ...all.slice(0, start)];
  const skipped: string[] = [];

  for (const site of ordered) {
    const cost = ((site.ga4 ?? '').trim() && gaToken ? 3 : 0) + (site.gsc && gscToken ? 3 : 0);
    if (cost > budget) {
      skipped.push(site.name);
      continue;
    }
    budget -= cost;
    const notes: string[] = [];
    let ga4: Parameters<typeof buildStats>[0]['ga4'] = null;
    const property = (site.ga4 ?? '').trim();
    if (property && gaToken) {
      try {
        const cur = [{ startDate: period.start, endDate: period.end }];
        // Two batched calls per site (Workers Free allows 50 outbound requests per run; 6 sites x 7 single calls broke it on 5 Nov).
        const [pages, prevPages, events, daily, dailyEvents] = await ga4Batch(gaToken, property, [
          { dateRanges: cur, dimensions: ['pagePath'], metrics: ['screenPageViews', 'activeUsers'] },
          { dateRanges: [{ startDate: day(56), endDate: day(29) }], dimensions: ['pagePath'], metrics: ['screenPageViews'] },
          { dateRanges: cur, dimensions: ['pagePath', 'eventName'], metrics: ['eventCount'], eventPrefix: 'cta_' },
          { dateRanges: cur, dimensions: ['date'], metrics: ['screenPageViews'] },
          { dateRanges: cur, dimensions: ['date', 'eventName'], metrics: ['eventCount'], eventPrefix: 'cta_' },
        ]);
        // All time (since GA4 started for the site) and last 7 days vs the 7 before, by page: for the dashboard's period filter.
        const all = [{ startDate: ALL_TIME_START, endDate: period.end }];
        const [allPages, allEvents, allDaily, allDailyEvents, weekPages] = await ga4Batch(gaToken, property, [
          { dateRanges: all, dimensions: ['pagePath'], metrics: ['screenPageViews', 'activeUsers'] },
          { dateRanges: all, dimensions: ['pagePath', 'eventName'], metrics: ['eventCount'], eventPrefix: 'cta_' },
          { dateRanges: all, dimensions: ['date'], metrics: ['screenPageViews'] },
          { dateRanges: all, dimensions: ['date', 'eventName'], metrics: ['eventCount'], eventPrefix: 'cta_' },
          { dateRanges: [{ startDate: day(7), endDate: day(1) }, { startDate: day(14), endDate: day(8) }], dimensions: ['pagePath'], metrics: ['screenPageViews'] },
        ]).catch((e) => {
          log.push(`${site.name} GA4 all-time failed: ${(e as Error).message}`);
          return [[], [], [], [], []] as Ga4Row[][];
        });
        ga4 = { pages, prevPages, events, daily, dailyEvents, allPages, allEvents, allDaily, allDailyEvents, weekPages };
        log.push(`${site.name} GA4: ${pages.length} page(s), ${events.reduce((t, r) => t + r.mets[0], 0)} CTA click(s).`);
      } catch (e) {
        notes.push(`GA4 not read: ${(e as Error).message}. Is ${email} a Viewer on property ${property}?`);
        log.push(`${site.name} GA4 failed: ${(e as Error).message}`);
      }
    } else {
      notes.push(`GA4 not connected yet: add ${email} as a Viewer on the GA4 property, then set its ID in STATS_SITES.`);
    }

    let gsc: Parameters<typeof buildStats>[0]['gsc'] = null;
    if (site.gsc && gscToken) {
      try {
        gsc = { pageQueries: await searchAnalytics(gscToken, site.gsc, gscPeriod.start, gscPeriod.end, ['page', 'query'], 25000) };
        // Page-only totals: page+query rows leave out searches Google anonymises, undercounting pages seen in Google.
        gsc.pages = await searchAnalytics(gscToken, site.gsc, gscPeriod.start, gscPeriod.end, ['page'], 25000).catch(() => []);
        // Daily totals for the morning dashboard's trend line (one extra call per site; Search Console is free).
        gsc.daily = await searchAnalytics(gscToken, site.gsc, gscPeriod.start, gscPeriod.end, ['date'], 100).catch(() => []);
        log.push(`${site.name} Search Console: ${gsc.pageQueries.length} row(s).`);
      } catch (e) {
        notes.push(`Search Console not read: ${(e as Error).message}. Is ${email} a user on ${site.gsc}?`);
        log.push(`${site.name} Search Console failed: ${(e as Error).message}`);
      }
    }
    const stats = buildStats({ now, period: ga4 ? period : null, gscPeriod: gsc ? gscPeriod : null, notes, ga4, gsc });
    // Where visits come from: one more batched GA4 call per site (sources, outside referrer pages, sources by day).
    if (ga4 && property && gaToken) {
      try {
        const cur = [{ startDate: period.start, endDate: period.end }];
        const [ch, refs, byDay] = await ga4Batch(gaToken, property, [
          { dateRanges: cur, dimensions: ['sessionSource', 'sessionMedium'], metrics: ['sessions'] },
          { dateRanges: cur, dimensions: ['pageReferrer'], metrics: ['screenPageViews'] },
          { dateRanges: [{ startDate: day(14), endDate: period.end }], dimensions: ['date', 'sessionSource', 'sessionMedium'], metrics: ['sessions'] },
        ]);
        const host = (site.gsc ?? '').replace(/^sc-domain:/, '').replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '');
        stats.traffic = buildTraffic(host || '-', ch, refs, byDay, day(14));
        log.push(`${site.name} sources: ${stats.traffic.channels.slice(0, 3).map((c) => `${c.source}/${c.medium} ${c.sessions}`).join(', ')}`);
      } catch (e) {
        log.push(`${site.name} GA4 sources failed: ${(e as Error).message}`);
      }
    }
    changes[site.path] = JSON.stringify(stats, null, 1) + '\n';
    log.unshift(`${site.name}: ${stats.totals.views} views, ${Object.values(stats.totals.cta).reduce((x, y) => x + y, 0)} CTA clicks, ${stats.totals.gscClicks} Google clicks.`);
  }
  if (skipped.length) log.push(`Skipped (50-call limit, kept yesterday's numbers): ${skipped.join(', ')}. The daily rotation puts them first soon.`);
  const commit = await save(repo, snap.sha, changes, `Pipeline: refresh dashboard stats\n\n${log.join('\n')}`, dryRun, log);
  return { job: 'stats' as const, dryRun, commit, log, added: [] as string[], queued: [] as string[], moviesChanged: false, queueChanged: false, callsLeft: null, report: undefined as string | undefined };
}

/**
 * Weekly niche discovery (Sundays 05:00 Melbourne, or on demand): Claude proposes ideas, one cheap
 * DataForSEO Labs call per idea screens for searches with real volume and low SEO difficulty,
 * and the best few go into hq/niches.json for full scoring. See discover.ts.
 */
async function discoverJob(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean) {
  const niches = JSON.parse(snap.files[NICHES] || '[]') as Niche[];
  const history = JSON.parse(snap.files[DISCOVER] || '[]') as Discovered[];
  const week = now.toISOString().slice(0, 10);
  const log: string[] = [];
  // Cloudflare Free allows 50 outgoing calls per run: 1 Claude + 1 per idea + up to 18 domain checks + ~8 GitHub.
  const count = Math.min(20, Number(env.DISCOVER_PER_RUN) || 15);
  const avoid = [...new Set([...niches.map((x) => x.idea), ...history.map((d) => d.idea)])].slice(-250);
  const liked = niches.filter((x) => (x.score?.overall ?? 0) >= 65).map((x) => x.idea);
  const ideas = await brainstormNiches(env.ANTHROPIC_API_KEY, env.ANTHROPIC_MODEL, count, avoid, liked);
  log.push(`Claude proposed ${brainstormStats.proposed}; dropped ${brainstormStats.adsOnly} ads-only and ${brainstormStats.invalid} incomplete.${brainstormStats.proposed ? '' : ` Reply: ${brainstormStats.sample}`}`);
  const seen = new Set(avoid.map((a) => a.toLowerCase()));
  let cost = 0;
  const fresh: Discovered[] = [];
  for (const c of ideas) {
    if (seen.has(c.idea.toLowerCase())) continue;
    seen.add(c.idea.toLowerCase());
    const d: Discovered = { week, idea: c.idea, market: c.market, seeds: c.seeds, terms: c.terms, why: c.why, money: c.money, domains: c.domains.map((name) => ({ name, free: null })), breadth: 0, easyVolume: 0, medianCpc: null, opportunity: 0, top: [], promoted: false };
    try {
      const e = await easyKeywords(env.DATAFORSEO_LOGIN!, env.DATAFORSEO_PASSWORD!, c.seeds, MARKETS[c.market].code, { mustMatch: c.terms });
      cost += e.cost;
      Object.assign(d, measure(e));
    } catch (e) {
      d.error = (e as Error).message.slice(0, 160);
      log.push(`${c.idea}: screen failed: ${d.error}`);
    }
    fresh.push(d);
  }
  // Promote the best few that clear the bar into the full niche scoring.
  const promote = fresh.filter(qualifies).sort((a, b) => b.opportunity - a.opportunity).slice(0, PROMOTE.perWeek);
  for (const d of promote) {
    d.promoted = true;
    // Check the domain ideas while we're here, so a good niche arrives with names you can actually buy.
    for (const x of d.domains ?? []) x.free = await domainFree(x.name);
    const free = (d.domains ?? []).filter((x) => x.free).map((x) => x.name);
    niches.push({
      idea: d.idea,
      seeds: d.seeds,
      notes: `Found by weekly discovery (${week}): ${d.why} Earns from: ${d.money ?? 'not stated'}. ${d.breadth} related searches with 100+/mo and SEO difficulty ≤ 25, ${d.easyVolume.toLocaleString('en-US')}/mo across the biggest 100.${free.length ? ` Unregistered domains on ${week}: ${free.join(', ')}.` : ''}`,
      market: MARKETS[d.market],
      addedAt: now.toISOString(),
      status: 'new',
    } as Niche);
  }
  const all = [...history, ...fresh];
  log.unshift(`Discover: screened ${fresh.length} new ideas for US$${cost.toFixed(2)}; ${promote.length} promoted to scoring${promote.length ? `: ${promote.map((d) => `${d.idea} (${(d.domains ?? []).filter((x) => x.free).length} free domains)`).join(', ')}` : ''}.`);
  const report = discoverReport(all, week, cost);
  const changes: Record<string, string> = { [DISCOVER]: JSON.stringify(all, null, 1) + '\n', [DISCOVER_REPORT]: report };
  if (promote.length) changes[NICHES] = JSON.stringify(niches, null, 1) + '\n';
  const commit = await save(repo, snap.sha, changes, `HQ: weekly niche discovery [skip ci]\n\n${log.join('\n')}`, dryRun, log);
  return { job: 'discover' as const, dryRun, commit, log, added: [] as string[], queued: [] as string[], moviesChanged: false, queueChanged: false, callsLeft: null, report };
}

async function nichesJob(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean) {
  const niches = snap.files[NICHES] ? (JSON.parse(snap.files[NICHES]) as Niche[]) : [];
  const location = env.DATAFORSEO_LOCATION_NAME || 'United States';
  const code = Number(env.DATAFORSEO_LOCATION) || 2840;
  const login = env.DATAFORSEO_LOGIN!;
  const password = env.DATAFORSEO_PASSWORD!;
  const log: string[] = [];
  // 3 calls per idea (keywords, difficulty, Claude); Google Ads data allows 12 calls a minute.
  const todo = niches.filter((n) => n.status !== 'scored').slice(0, Number(env.NICHES_PER_RUN) || 6);
  for (const n of todo) {
    try {
      const mCode = n.market?.code ?? code;
      const ideas = await keywordIdeas(login, password, n.seeds.length ? n.seeds : [n.idea], mCode);
      const top = [...ideas.items].sort((a, b) => b.volume - a.volume).slice(0, 100);
      // SEO difficulty is a nice-to-have: without it, "ease" defaults to 50 and the report says so.
      let diff: { kd: Map<string, number>; cost: number } = { kd: new Map(), cost: 0 };
      try {
        diff = await keywordDifficulty(login, password, top.map((k) => k.keyword), mCode);
      } catch (e) {
        log.push(`${n.idea}: no difficulty data (${(e as Error).message.slice(0, 120)}).`);
      }
      const judgement = await judgeNiche(
        env.ANTHROPIC_API_KEY,
        env.ANTHROPIC_MODEL,
        n.idea,
        n.notes,
        n.market?.name ?? location,
        top.map((k) => ({ keyword: k.keyword, volume: k.volume, cpc: k.cpc, kd: diff.kd.get(k.keyword) ?? null })),
      );
      n.score = scoreNiche(ideas.items, diff.kd, judgement, ideas.cost + diff.cost);
      n.status = 'scored';
      n.scoredAt = now.toISOString();
      n.location = n.market?.name ?? location;
      n.error = null;
      log.push(`${n.idea}: ${n.score.overall}/100 (demand ${n.score.demand}, money ${n.score.money}, ease ${n.score.ease}, fit ${n.score.fit}).`);
    } catch (e) {
      n.status = 'failed';
      n.error = (e as Error).message.slice(0, 200);
      log.push(`${n.idea}: failed: ${n.error}`);
    }
  }
  // Money overlay: match each scored idea to affiliate programmes and estimate revenue at maturity.
  // Categories are picked once by Claude (cheap); estimates are recomputed every run from the catalogue.
  const cat = snap.files[AFFILIATES] ? (JSON.parse(snap.files[AFFILIATES]) as AffiliateCatalog) : null;
  // Learn from our own sites: affiliate clicks per page view (GA4) and sales Simon reports (hq/finance.json revenue[].sales).
  const measured: Measured = { views: 0, clicks: 0, sales: 0, sites: [] };
  for (const path of statsPaths(env)) {
    try {
      const st = JSON.parse(snap.files[path] || 'null') as { totals?: { views: number; cta: Record<string, number> } } | null;
      if (!st?.totals) continue;
      measured.views += st.totals.views;
      measured.clicks += Object.entries(st.totals.cta).filter(([k]) => AFFILIATE_CTA.has(k)).reduce((a, [, v]) => a + v, 0);
      if (st.totals.views) measured.sites.push(path.split('/')[1]);
    } catch { /* unreadable stats file: skip */ }
  }
  try {
    const fin = JSON.parse(snap.files[FINANCE] || '{}') as { revenue?: { sales?: number }[] };
    measured.sales = (fin.revenue ?? []).reduce((a, r) => a + (r.sales ?? 0), 0);
  } catch { /* no finance file */ }
  const cal = cat ? calibrate(cat.model, measured) : null;
  if (cal) log.push(cal.note);
  if (cat) {
    for (const n of niches as (Niche & { categories?: string[] })[]) {
      if (n.status !== 'scored' || !n.score) continue;
      try {
        if (!n.categories?.length) n.categories = await pickCategories(env.ANTHROPIC_API_KEY, env.ANTHROPIC_MODEL, n.idea, n.notes, cat.categories);
        n.money = estimateMoney(cat, n.score.totalVolume, n.categories, n.location ?? location, n.score.medianCpc, cal);
      } catch (e) {
        log.push(`${n.idea}: money estimate failed: ${(e as Error).message.slice(0, 120)}`);
      }
    }
  }
  const left = niches.filter((n) => n.status === 'new').length;
  log.unshift(`Niches: scored ${todo.filter((n) => n.status === 'scored').length} of ${todo.length}${left ? `; ${left} still waiting (run again)` : ''}.`);
  const report = nicheReport(niches, now, location) + (cat ? moneyReport(niches, cat, cal) : '');
  const commit = await save(
    repo,
    snap.sha,
    { [NICHES]: JSON.stringify(niches, null, 1) + '\n', [NICHES_REPORT]: report },
    `HQ: niche finder [skip ci]\n\n${log.join('\n')}`,
    dryRun,
    log,
  );
  return { job: 'niches' as const, dryRun, commit, log, added: [] as string[], queued: [] as string[], moviesChanged: false, queueChanged: false, callsLeft: null, report };
}

/**
 * Vic Tours: Australian search demand per town ("things to do in X", "X accommodation", "restaurants X").
 * Ranks data/vic/towns.json so the most-searched places get built first. Re-checks volumes older than 180 days.
 */
interface VicTown {
  name: string;
  slug: string;
  kind: string;
  volume: number | null;
  volumes: { do: number | null; stay: number | null; eat: number | null } | null;
  volumeCheckedAt: string | null;
  probe: unknown;
}
async function townsJob(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean) {
  const towns = JSON.parse(snap.files[VIC_TOWNS] || '[]') as VicTown[];
  const kw = (t: VicTown) => {
    const n = t.name.toLowerCase();
    return { do: `things to do in ${n}`, stay: `${n} accommodation`, eat: `restaurants ${n}` };
  };
  const stale = (t: VicTown) => !t.volumeCheckedAt || now.getTime() - Date.parse(t.volumeCheckedAt) > 180 * 86400000;
  const todo = towns.filter(stale).slice(0, 330); // 3 keywords each, one 1,000-keyword task
  const log: string[] = [];
  if (todo.length) {
    const vols = await searchVolumes(env.DATAFORSEO_LOGIN!, env.DATAFORSEO_PASSWORD!, todo.flatMap((t) => Object.values(kw(t))), 2036);
    for (const t of todo) {
      const k = kw(t);
      const v = { do: vols.get(cleanKeyword(k.do)) ?? null, stay: vols.get(cleanKeyword(k.stay)) ?? null, eat: vols.get(cleanKeyword(k.eat)) ?? null };
      t.volumes = v;
      t.volume = (v.do ?? 0) + (v.stay ?? 0) + (v.eat ?? 0);
      t.volumeCheckedAt = now.toISOString();
    }
    log.push(`Looked up Australian searches for ${todo.length} place(s).`);
  }
  towns.sort((a, b) => (b.volume ?? -1) - (a.volume ?? -1));
  const L = [
    '# Vic Tours: places by search demand',
    '',
    `Updated ${now.toISOString().slice(0, 10)}. Monthly Google searches in Australia for "things to do in X", "X accommodation" and "restaurants X". Build order = this order.`,
    '',
    '| # | Place | Kind | Total | Do | Stay | Eat | Data probe |',
    '|---:|---|---|---:|---:|---:|---:|---|',
    ...towns.map((t, i) => {
      const p = t.probe as { counts?: Record<string, number> } | null;
      const probe = p?.counts ? Object.entries(p.counts).map(([k, v]) => `${k} ${v}`).join(', ') : '—';
      const f = (n: number | null | undefined) => (n == null ? '—' : n.toLocaleString());
      return `| ${i + 1} | ${t.name} | ${t.kind} | **${f(t.volume)}** | ${f(t.volumes?.do)} | ${f(t.volumes?.stay)} | ${f(t.volumes?.eat)} | ${probe} |`;
    }),
    '',
  ];
  log.unshift(`Towns: top 5 by searches: ${towns.slice(0, 5).map((t) => `${t.name} ${t.volume?.toLocaleString() ?? '?'}`).join(', ')}.`);
  const commit = await save(
    repo,
    snap.sha,
    { [VIC_TOWNS]: JSON.stringify(towns, null, 1) + '\n', [VIC_TOWNS_REPORT]: L.join('\n') },
    `Vic Tours: town search demand [skip ci]\n\n${log.join('\n')}`,
    dryRun,
    log,
  );
  return { job: 'towns' as const, dryRun, commit, log, added: [] as string[], queued: [] as string[], moviesChanged: false, queueChanged: false, callsLeft: null, report: undefined as string | undefined };
}

/**
 * Ad-hoc keyword research: hq/keywords.json = [{ "list": "name", "market": 2036, "keywords": [...] }].
 * Writes monthly search volumes per list to hq/reports/keywords.md (most searched first).
 */
/**
 * Simon Says Travel (monthly, 07:00 Melbourne on the 6th): Google Trends for every search in
 * data/simon-says-travel/terms.json, rescaled onto one index. ~10 DataForSEO calls. Not [skip ci]:
 * the commit rebuilds simonsaystravel.com.au with the new month's numbers.
 */
async function travelJob(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean) {
  const cfg = JSON.parse(snap.files[TRAVEL_TERMS]) as TravelTerms;
  const { data, log } = await buildTravelData(env.DATAFORSEO_LOGIN!, env.DATAFORSEO_PASSWORD!, cfg, now);
  const archive = snap.files[TRAVEL_ARCHIVE] ? (JSON.parse(snap.files[TRAVEL_ARCHIVE]) as ArchiveMonth[]) : [];
  const updatedArchive = upsertArchive(archive, data);
  const commit = await save(repo, snap.sha, { [TRAVEL_DATA]: JSON.stringify(data, null, 1) + '\n', [TRAVEL_ARCHIVE]: JSON.stringify(updatedArchive, null, 1) + '\n' }, `Simon Says Travel: monthly trends ${data.updated}\n\n${log.join('\n')}`, dryRun, log);
  return { job: 'travel' as const, dryRun, commit, log, added: [] as string[], queued: [] as string[], moviesChanged: false, queueChanged: false, callsLeft: null, report: undefined as string | undefined };
}

/**
 * Index check (manual): asks Search Console's URL Inspection API whether pages are in Google's index, and why not.
 *   Trailers (24 Nov 2026): 10 non-film pages plus 24 film pages spread across the sitemap (a different spread each day),
 *   with a summary by page type. (Vic Tours was checked by this job until 24 Nov: reports/vic/index-status.md.)
 *   → reports/trailers/index-status.md. "Discovered - not indexed" = Google hasn't spent the crawl yet (links, authority);
 *   "Crawled - not indexed" = Google read it and passed (quality, duplication).
 * Free; quota 2,000 a day per property. 8 at a time, 20 s each at most (the run workflow allows 4 minutes).
 */
type IndexTarget = { label: string; site: string; host: string; sitemap: string; report: string; pick: (urls: string[]) => string[]; type?: (path: string) => string };
/** n URLs spread evenly across a list (first, last and between), for a fair sample of a page type. */
const spread = (list: string[], n: number) => (list.length <= n ? list : Array.from({ length: n }, (_, i) => list[Math.round((i * (list.length - 1)) / Math.max(1, n - 1))]));
/** Named pages first (those that exist in the sitemap), then a spread of each group, no repeats, at most 34 (50-call budget). */
const pickSample = (urls: string[], host: string, must: string[], groups: [(path: string) => boolean, number][]) => {
  const set = new Set(urls), out: string[] = [];
  const add = (u: string) => { if (set.has(u) && !out.includes(u)) out.push(u); };
  for (const p of must) add(p === '/' ? `${host}/` : `${host}${p}`), add(`${host}${p}`);
  for (const [test, n] of groups) spread(urls.filter((u) => !out.includes(u) && test(u.replace(host, '') || '/')), n).forEach(add);
  return out.slice(0, 34);
};
const vicType = (path: string) => {
  const seg = path.split('/').filter(Boolean);
  return !seg.length ? 'Home' : seg.length === 1 ? 'Town hubs and guides' : ['eat', 'stay', 'do'].includes(seg[1]) ? `/${seg[1]} pages` : 'Other pages';
};
async function inspectAll(token: string, site: string, urls: string[], log: string[]) {
  const rows: UrlInspection[] = [];
  // 8 at a time: one by one takes longer than the 4-minute run limit; Google allows 600 inspections a minute.
  for (let i = 0; i < urls.length; i += 8) {
    const batch = await Promise.allSettled(urls.slice(i, i + 8).map((u) => inspectUrl(token, site, u)));
    for (const b of batch) b.status === 'fulfilled' ? rows.push(b.value) : log.push((b.reason as Error).message);
    if (log.some((l) => /HTTP 403|HTTP 429/.test(l))) break;
  }
  return rows;
}
const pageType = (path: string) => (path.startsWith('/movies/') ? 'Film pages' : path.startsWith('/discover/') ? 'Collections' : 'Other pages');
async function indexCheckJob(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean, job: Job = 'indexcheck') {
  // Cloudflare's free plan allows 50 outside calls per run (inspections + sitemap + GitHub), so one site per run:
  // the trailer site (34 pages: 10 non-film pages + 24 film pages, a different spread each day). Vic's last report stays.
  const dayNo = Math.floor(now.getTime() / 86400000);
  const targets: IndexTarget[] = [
    {
      label: 'MovieTrailer.Channel', site: env.GSC_SITE, host: 'https://www.movietrailer.channel', sitemap: 'https://www.movietrailer.channel/sitemap.xml', report: 'reports/trailers/index-status.md',
      pick: (u) => {
        const other = u.filter((x) => !x.includes('/movies/')).slice(0, 10);
        const films = u.filter((x) => x.includes('/movies/'));
        const n = Math.min(24, films.length), step = films.length / Math.max(1, n), shift = dayNo % Math.max(1, Math.floor(step));
        return [...other, ...Array.from({ length: n }, (_, i) => films[(Math.floor(i * step) + shift) % films.length])];
      },
    },
  ];
  // Vic Tours and MyPayCalc on request (15 Dec 2026: their inner pages lost most Google impressions since early Nov).
  // The pages named first are the ones the opportunity engine re-checked; the rest is a spread of each page type.
  const VIC = 'https://victours.com.au', PAY = 'https://mypaycalc.com.au';
  const site: Record<string, IndexTarget> = {
    'indexcheck-vic': {
      label: 'Vic Tours', site: 'sc-domain:victours.com.au', host: VIC, sitemap: `${VIC}/sitemap.xml`, report: 'reports/vic/index-status.md', type: vicType,
      pick: (u) => pickSample(u, VIC,
        ['/', '/sorrento/eat', '/mornington-peninsula/eat', '/daylesford/eat', '/ballarat/do', '/phillip-island/do', '/daylesford/do', '/warrnambool/stay', '/lorne', '/bright', '/queenscliff', '/kyneton', '/lakes-entrance'],
        [[(p) => p.endsWith('/stay'), 6], [(p) => p.endsWith('/eat'), 5], [(p) => p.endsWith('/do'), 5], [(p) => vicType(p) === 'Town hubs and guides', 5]]),
    },
    'indexcheck-paycalc': {
      label: 'MyPayCalc', site: 'sc-domain:mypaycalc.com.au', host: PAY, sitemap: `${PAY}/sitemap.xml`, report: 'reports/paycalc/index-status.md',
      type: (p) => (p.startsWith('/salary/') ? 'Salary pages' : 'Other pages'),
      pick: (u) => pickSample(u, PAY,
        ['/', '/tax-brackets', '/hecs-help-repayments', '/salary/300000-after-tax', '/salary/25000-after-tax', '/salary', '/how-we-calculate', '/about'],
        [[(p) => p.startsWith('/salary/'), 16], [() => true, 10]]),
    },
  };
  if (site[job]) targets.splice(0, targets.length, site[job]);
  const token = await googleAccessToken(env.GSC_SERVICE_ACCOUNT!, 'https://www.googleapis.com/auth/webmasters.readonly');
  const log: string[] = [];
  const files: Record<string, string> = {};
  const day = (iso: string | null) => (iso ? iso.slice(0, 10) : '—');
  for (const t of targets) {
    const errs: string[] = [];
    let urls: string[] = [];
    try { urls = t.pick([...(await (await fetch(t.sitemap)).text()).matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1])); }
    catch (e) { log.push(`${t.label}: sitemap failed: ${(e as Error).message}`); continue; }
    const rows = await inspectAll(token, t.site, urls, errs);
    const counts = new Map<string, number>();
    for (const r of rows) counts.set(r.coverage, (counts.get(r.coverage) ?? 0) + 1);
    const summary = [...counts].sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k}: ${v}`).join(' · ');
    log.push(`${t.label}: ${rows.length} of ${urls.length} pages inspected. ${summary}`);
    const ty0 = t.type ?? pageType;
    const types = [...new Set(rows.map((r) => ty0(r.url.replace(t.host, '') || '/')))];
    const states = [...counts.keys()];
    const byType = [
      '## By page type', '',
      `| Page type | ${states.join(' | ')} |`, `|---|${states.map(() => '---:').join('|')}|`,
      ...types.map((ty) => `| ${ty} | ${states.map((st) => rows.filter((r) => ty0(r.url.replace(t.host, '') || '/') === ty && r.coverage === st).length).join(' | ')} |`), '',
    ];
    files[t.report] = [
      `# ${t.label}: is Google indexing the pages?`, '',
      `Checked ${now.toISOString().slice(0, 10)} with the Search Console URL Inspection API: ${rows.length} pages from the live sitemap.`, '',
      `**${summary || 'no results'}**`, '',
      ...byType,
      '| Page | Google says | Last crawled | Fetch | Google\'s canonical |', '|---|---|---|---|---|',
      ...rows.map((r) => `| ${r.url.replace(t.host, '') || '/'} | ${r.coverage} | ${day(r.lastCrawl)} | ${r.fetch ?? '—'} | ${r.googleCanonical && r.googleCanonical !== r.url ? r.googleCanonical : 'same'} |`),
      '', ...(errs.length ? ['## Errors', '', ...errs.slice(0, 10).map((l) => `- ${l}`), ''] : []),
    ].join('\n');
    log.push(...errs.slice(0, 3));
  }
  const commit = await save(repo, snap.sha, files, `Index check [skip ci]\n\n${log.join('\n')}`, dryRun, log);
  return { job, dryRun, commit, log, added: [] as string[], queued: [] as string[], moviesChanged: false, queueChanged: false, callsLeft: null, report: Object.values(files)[0] };
}

async function keywordsJob(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean) {
  const lists = JSON.parse(snap.files[KEYWORDS] || '[]') as { list: string; market?: number; keywords: string[] }[];
  const L = ['# Keyword research', '', `Updated ${now.toISOString().slice(0, 10)}. Monthly Google searches (Google Ads data via DataForSEO).`, ''];
  const log: string[] = [];
  for (const l of lists.slice(0, 5)) {
    const market = l.market ?? 2840;
    const vols = await searchVolumes(env.DATAFORSEO_LOGIN!, env.DATAFORSEO_PASSWORD!, l.keywords, market);
    const rows = l.keywords.map((k) => ({ k, v: vols.get(cleanKeyword(k)) ?? null })).sort((a, b) => (b.v ?? -1) - (a.v ?? -1));
    L.push(`## ${l.list} (${market === 2036 ? 'Australia' : market === 2840 ? 'USA' : market})`, '', '| Search | /mo |', '|---|---:|', ...rows.map((r) => `| ${r.k} | ${r.v == null ? '—' : r.v.toLocaleString()} |`), '');
    log.push(`${l.list}: ${rows.slice(0, 8).map((r) => `${r.k} ${r.v ?? '—'}`).join(', ')}`);
  }
  const commit = await save(repo, snap.sha, { [KEYWORDS_REPORT]: L.join('\n') }, `HQ: keyword research [skip ci]\n\n${log.join('\n')}`, dryRun, log);
  return { job: 'keywords' as const, dryRun, commit, log, added: [] as string[], queued: [] as string[], moviesChanged: false, queueChanged: false, callsLeft: null, report: undefined as string | undefined };
}

/**
 * Competition check (on demand): for scored niches never checked (or checked 90+ days ago), pull Google's
 * top 10 for up to 6 distinct best keywords and the estimated traffic of every ranking domain.
 * ~7 DataForSEO calls (about US$0.03) per niche; COMPETITION_PER_RUN niches per run (default 4).
 */
async function competitionJob(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean) {
  const niches = JSON.parse(snap.files[NICHES] || '[]') as (Niche & { competition?: Competition | null })[];
  const login = env.DATAFORSEO_LOGIN!, password = env.DATAFORSEO_PASSWORD!;
  const code = Number(env.DATAFORSEO_LOCATION) || 2840;
  const stale = (n: (typeof niches)[number]) => !n.competition || n.competition.v !== COMPETITION_VERSION || !n.competition.keywords.length || now.getTime() - Date.parse(n.competition.checkedAt) > 90 * 86400000;
  const todo = niches.filter((n) => n.status === 'scored' && n.score && stale(n)).slice(0, Number(env.COMPETITION_PER_RUN) || 4);
  const log: string[] = [];
  for (const n of todo) {
    try {
      const market = n.market?.code ?? code;
      const sc = n.score as unknown as { easyWins?: { keyword: string; volume: number }[]; topKeywords?: { keyword: string; volume: number }[] };
      // Easy wins first; top up from the main keywords when easy wins are few (or all location-based).
      const first = pickKeywords(sc.easyWins ?? [], 6);
      const kws = first.length >= 4 ? first : pickKeywords([...first, ...(sc.topKeywords ?? [])], 6);
      let cost = 0;
      const serps: { keyword: string; volume: number; items: SerpResult[] }[] = [];
      for (const kw of kws) {
        const r = await serpTop10(login, password, kw.keyword, market);
        cost += r.cost;
        serps.push({ ...kw, items: r.items });
      }
      const t = await domainTraffic(login, password, serps.flatMap((s) => s.items.map((i) => rootDomain(i.domain))), market);
      cost += t.cost;
      n.competition = scoreCompetition(serps, t.etv, market, now, cost);
      log.push(`${n.idea}: openness ${n.competition.openness}/100; big players ${n.competition.giants.slice(0, 3).map((g) => g.domain).join(', ') || 'none'} (US$${n.competition.costUsd}).`);
    } catch (e) {
      log.push(`${n.idea}: competition check failed: ${(e as Error).message.slice(0, 160)}`);
    }
  }
  const left = niches.filter((n) => n.status === 'scored' && stale(n)).length;
  log.unshift(`Competition: checked ${todo.length}${left ? `; ${left} still to check (run again)` : ''}.`);
  const commit = await save(
    repo,
    snap.sha,
    { [NICHES]: JSON.stringify(niches, null, 1) + '\n', [COMPETITION_REPORT]: competitionReport(niches, now) },
    `HQ: competition check [skip ci]\n\n${log.join('\n')}`,
    dryRun,
    log,
  );
  return { job: 'competition' as const, dryRun, commit, log, added: [] as string[], queued: [] as string[], moviesChanged: false, queueChanged: false, callsLeft: null, report: undefined as string | undefined };
}

/**
 * Collection competition check (on demand; also needed before the monthly collections job creates a theme):
 * Google top 10 for each idea's main keyword + traffic of the ranking domains -> idea.competition.openness.
 * Checks ideas big enough to be built (or already built), most-searched first; ~US$0.002 per idea. Rechecks after 90 days.
 */
async function collcheckJob(env: Env, repo: Repo, snap: Snap, now: Date, dryRun: boolean) {
  const ideas = JSON.parse(snap.files[IDEAS] || '[]') as Idea[];
  const login = env.DATAFORSEO_LOGIN!, password = env.DATAFORSEO_PASSWORD!;
  const market = Number(env.DATAFORSEO_LOCATION) || 2840;
  const minFilms = Number(env.COLLECTION_MIN_FILMS) || 6;
  const stale = (i: Idea) => !i.competition || now.getTime() - Date.parse(i.competition.checkedAt) > 90 * 86400000;
  const eligible = (i: Idea) => (i.volume ?? 0) >= 100 && (i.status !== 'open' || i.films >= minFilmsFor(i, minFilms));
  const todo = ideas.filter((i) => eligible(i) && stale(i)).sort((a, b) => (b.volume ?? 0) - (a.volume ?? 0)).slice(0, Number(env.COLLCHECK_PER_RUN) || 35);
  const log: string[] = [];
  const serps: { idea: Idea; keyword: string; volume: number; items: SerpResult[] }[] = [];
  let cost = 0;
  for (const i of todo) {
    try {
      const r = await serpTop10(login, password, i.keywords[0], market);
      cost += r.cost;
      serps.push({ idea: i, keyword: i.keywords[0], volume: i.volume ?? 0, items: r.items });
    } catch (e) {
      log.push(`${i.name}: SERP failed (${(e as Error).message.slice(0, 100)})`);
    }
  }
  if (serps.length) {
    const t = await domainTraffic(login, password, serps.flatMap((s) => s.items.map((x) => rootDomain(x.domain))), market);
    cost += t.cost;
    for (const s of serps) {
      const c = scoreCompetition([s], t.etv, market, now, 0);
      s.idea.competition = { openness: c.openness, giants: c.giants.slice(0, 3).map((g) => g.domain), checkedAt: now.toISOString() };
    }
  }
  const checked = ideas.filter((i) => i.competition).sort((a, b) => winnable(b) - winnable(a));
  const left = ideas.filter((i) => eligible(i) && stale(i)).length;
  log.unshift(`Collection check: ${serps.length} idea(s) checked (US$${cost.toFixed(3)})${left ? `, ${left} still to check (run again)` : ''}. Most winnable: ${checked.slice(0, 5).map((i) => `${i.name} ${i.volume}/mo × ${i.competition!.openness}%`).join('; ')}.`);
  const L = [
    '# Collection ideas: can we win them?',
    '',
    `Updated ${now.toISOString().slice(0, 10)}. Google top 10 for each idea's main keyword (US). **Openness** = share of the top 10 a new site could take (forums or small sites), top spots weighted most. **Winnable** = searches × openness. The monthly collections job only builds ideas with openness ≥ ${MIN_OPENNESS}, and actor/director lists only with ${PERSON_MIN_FILMS}+ of their films in our catalogue.`,
    '',
    '| Idea | Status | Films | Searches/mo | Openness | Winnable | Big players |',
    '|---|---|---:|---:|---:|---:|---|',
    ...checked.map((i) => `| ${i.name} | ${i.status} | ${i.films} | ${(i.volume ?? 0).toLocaleString()} | ${i.competition!.openness} | ${Math.round(winnable(i)).toLocaleString()} | ${i.competition!.giants.join(', ')} |`),
    '',
  ];
  const commit = await save(repo, snap.sha, { [IDEAS]: JSON.stringify(ideas, null, 1) + '\n', [COLLCHECK_REPORT]: L.join('\n') }, `Pipeline (collcheck): collection competition [skip ci]\n\n${log.join('\n')}`, dryRun, log);
  return { job: 'collcheck' as const, dryRun, commit, log, added: [] as string[], queued: [] as string[], moviesChanged: false, queueChanged: false, callsLeft: null, report: undefined as string | undefined };
}

async function save(repo: Repo, sha: string, changes: Record<string, string>, message: string, dryRun: boolean, log: string[]) {
  if (!Object.keys(changes).length || dryRun) return null;
  try {
    return await commitFiles(repo, sha, changes, message);
  } catch (e) {
    // Nothing is lost: the repo is unchanged, so the next run redoes this work.
    if (e instanceof StaleError) {
      log.push('Not saved: the repo changed during the run. The next run will redo it.');
      return null;
    }
    throw e;
  }
}

function commitMessage(job: Job, r: Result): string {
  const title =
    r.added.length > 0
      ? `Pipeline: add ${r.added.length} movie${r.added.length > 1 ? 's' : ''}`
      : `Pipeline (${job}): update trailer queue`;
  // Queue-only commits don't change the site, so skip the CI build for them.
  const skip = r.moviesChanged ? '' : ' [skip ci]';
  return `${title}${skip}\n\n${r.log.join('\n')}`;
}
