# AI workers

Three layers, each with one job:

| Layer | What it is | Lives in |
|---|---|---|
| **Rules** | House rules every session and worker inherits | `CLAUDE.md` |
| **Skills** | Each worker's job description (what to read, do, write, report) | `.claude/skills/<name>/SKILL.md` |
| **Schedule** | When a worker runs: a claude.ai scheduled task whose prompt just points at its skill | claude.ai → scheduled tasks |

Code jobs that don't need judgement (stats, intake, enrich, health, leads, brief, site check) stay as GitHub workflows and the pipeline Worker:
they're free, fast and don't use Claude usage. Use an AI worker only where judgement or research is the job.

To change what a worker does, edit its SKILL.md and push. The scheduled task picks it up on the next run; no prompt editing.

## Roster

| Worker | Skill | When (Melbourne) | Model | Connectors (only these) | Writes to |
|---|---|---|---|---|---|
| Morning report | `morning-report` | daily 08:56 | Sonnet | Cloudflare, Claude Code Remote | `hq/milestones.json`, `hq/runs.json` |
| IMN Radar (**switched off 12 Dec 2026**: outreach off, organic inbound only; pause its schedule) | `imn-radar` | Mon/Wed/Fri 07:34 | Opus | Cloudflare, Claude Code Remote | D1 orgs/contacts/touches, hq_kv, `hq/runs.json` |
| Weekly autopilot | `weekly-autopilot` | Mon 07:59 | Opus | Gmail (read), Claude Code Remote | repo data, todo, reports, `hq/runs.json` |
| RBA rate day | `rba-rate-day` | each RBA decision day 15:15 | Opus | Claude Code Remote | `data/paycalc/rates.json` |
| Opportunity engine | `opportunity-engine` | Tue 07:47 | Opus | Claude Code Remote | titles in code/data, live pages for trade-admin/CHC/DiscountMate/IMN, `hq/opportunities.json`, `hq/ready/opportunities/`, todo, `hq/reports/opportunity-log.md`, `hq/runs.json` |
| Claude queue | `claude-queue` | 09:03, 13:03, 19:03 daily | Sonnet | Cloudflare, Claude Code Remote | whatever the queued job needs (under CLAUDE.md), D1 `claude_jobs` status |
| Auto-fix | `auto-fix` | Mon + Thu 10:47 | Sonnet | Cloudflare, Claude Code Remote | safe site check fixes in code/data, D1 `claude_jobs` log, `hq/runs.json` |
| DiscountMate worker | `discountmate-worker` | Mon/Wed/Fri 05:37 | Sonnet | Claude Code Remote | `data/discountmate/stores.json`, `data/discountmate/queue.json`, `hq/runs.json` |
| IMN preview | `imn-preview` | on demand ("preview for <business>" or queued from HQ) | Opus | Cloudflare, Claude Code Remote | D1 `previews` only |
| Backyard Wild review | `backyard-wild-review` | Mon 09:17 (after the ThinkStation's 8am review) | Sonnet | Claude Code Remote | `data/backyard-wild/shorts-style.json`, `hq/reports/backyard-wild-review.md`, `hq/runs.json` |

Claude Code Remote is what lets a scheduled run attach and push to this repo; web search is built in.
Sonnet for reading and formatting, Opus where the job is research or judgement.

Day-job workers (FCBT Radar 8:45 top-up and bonus top-up) are deliberately **not** in this repo: they're Simon's employer work,
kept separate from IMN, and this repo is public.

## Health
`claude-queue` isn't in the health check (most hourly runs find nothing and log nothing): IMN HQ flags a job still queued after 3 hours.
Each worker's last step runs `scripts/hq/log_run.py <worker> ok|fail "<note>"`, which updates its entry in `hq/runs.json`.
The daily `health` workflow (09:40 Melbourne) checks those entries against `workersMaxAgeDays` in `hq/health.json`
and opens a `health` issue (GitHub emails Simon) if a worker failed or went quiet, e.g. after a usage-limit stop.

## Scheduled task prompt (the whole thing)

```
Clone simonpatrickfarrugia-beep/site-factory (gh repo clone; REST only, GraphQL is blocked).
Read CLAUDE.md, then read and follow .claude/skills/<name>/SKILL.md exactly.
```

## Adding a worker
1. Write `.claude/skills/<name>/SKILL.md` (frontmatter `name`, `description`; then steps, what it may write, the final message).
2. Try it once in a chat: "run the <name> skill".
3. Create the scheduled task with the prompt above and only the connectors in its row. Add the row here,
   and add the worker to `workersMaxAgeDays` in `hq/health.json` so a silent failure gets noticed.

## Why the repo stays public
GitHub Actions uses ~8,000 minutes a month here (measured 11 Nov 2026; the 8-brand "Check build" on every push is ~6,400).
Private repos get 2,000 free minutes, so going private would stop the builds and daily jobs mid-month or cost ~US$50/month.
Private material (Project docs, finances, day-job lists) goes in a separate private repo instead.

Schedules trimmed 1 Dec 2026 to save Claude usage (Simon): queue hourly → 3x daily, auto-fix daily → Mon + Thu, DiscountMate daily → Mon/Wed/Fri, IMN Radar weekdays → Mon/Wed/Fri; queue, auto-fix and DiscountMate moved to Sonnet.
