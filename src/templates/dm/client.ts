/**
 * DiscountMate browser code: copy-and-go, "did it work?" reports, live counts, savings total, signup.
 * Talks to src/worker/codes.ts. Nothing opens a store tab unless the shopper taps a button.
 */
type Stat = { worked7: number; failed7: number; lastWorked: string | null; lastFailed: string | null; still: boolean };

const VOTER_KEY = 'dm-voter';
export function voter(): string {
  try {
    let v = localStorage.getItem(VOTER_KEY);
    if (!v) { v = crypto.randomUUID(); localStorage.setItem(VOTER_KEY, v); }
    return v;
  } catch { return 'anon'; }
}

const money = (n: number) => '$' + Math.round(n).toLocaleString('en-AU');
export function ago(iso: string | null): string {
  if (!iso) return '';
  const s = (Date.now() - Date.parse(iso)) / 1000;
  if (s < 3600) return `${Math.max(1, Math.round(s / 60))} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  const d = Math.round(s / 86400);
  return d === 1 ? 'yesterday' : `${d} days ago`;
}
const track = (name: string, p: Record<string, string>) => (window as any).gtag?.('event', name, p);

export async function stats(store?: string): Promise<Record<string, Stat>> {
  try {
    const r = await fetch(`/api/codes${store ? `?store=${encodeURIComponent(store)}` : ''}`, { headers: { accept: 'application/json' } });
    const j = await r.json();
    return j.ok ? j.codes : {};
  } catch { return {}; }
}

export async function savingsTotal(el: HTMLElement | null) {
  if (!el) return;
  try {
    const j = await (await fetch('/api/codes/savings', { headers: { accept: 'application/json' } })).json();
    if (j.ok && j.reports > 0) {
      el.querySelector('[data-total]')!.textContent = money(j.total);
      el.querySelector('[data-count]')!.textContent = `${j.reports.toLocaleString('en-AU')} shopper report${j.reports === 1 ? '' : 's'}`;
      el.hidden = false;
    }
  } catch { /* stays hidden */ }
}

/** Store page: wire every offer ticket. */
export function initStore() {
  const root = document.querySelector<HTMLElement>('[data-store]');
  if (!root) return;
  const store = root.dataset.store!;
  const paint = (s: Record<string, Stat>) => {
    for (const t of root.querySelectorAll<HTMLElement>('[data-offer]')) {
      const st = s[`${store}/${t.dataset.offer}`];
      const line = t.querySelector<HTMLElement>('[data-proof]');
      if (!line) continue;
      if (st && (st.worked7 || st.failed7)) {
        const parts = [];
        if (st.worked7) parts.push(`Worked for ${st.worked7} shopper${st.worked7 === 1 ? '' : 's'} this week`);
        if (st.failed7) parts.push(`${st.failed7} said it didn't`);
        if (st.lastWorked) parts.push(`last worked ${ago(st.lastWorked)}`);
        line.textContent = parts.join(' · ');
        line.hidden = false;
      }
      if (st?.still) t.querySelector<HTMLElement>('[data-still]')?.removeAttribute('hidden');
    }
  };
  stats(store).then(paint);

  for (const t of root.querySelectorAll<HTMLElement>('[data-offer]')) {
    const id = t.dataset.offer!;
    const go = t.querySelector<HTMLAnchorElement>('[data-go]');
    const ask = t.querySelector<HTMLElement>('[data-ask]');
    const toast = t.querySelector<HTMLElement>('[data-toast]');
    // Copy-only buttons (the code sticker and the Copy button next to it): copy, confirm, open nothing.
    for (const c of t.querySelectorAll<HTMLButtonElement>('[data-copy]')) {
      c.addEventListener('click', async () => {
        const code = t.dataset.code;
        if (!code) return;
        const btn = t.querySelector<HTMLButtonElement>('.dm-copy');
        try {
          await navigator.clipboard.writeText(code);
          if (btn) { btn.textContent = 'Copied ✓'; btn.classList.add('is-done'); setTimeout(() => { btn.textContent = 'Copy'; btn.classList.remove('is-done'); }, 2500); }
          if (toast) toast.textContent = `Copied ${code}. Paste it at checkout.`;
        } catch {
          if (toast) toast.textContent = `Couldn't copy automatically. The code is ${code}.`;
        }
        track('copy_code', { store, offer: id, via: 'copy_button' });
        if (ask) ask.hidden = false;
      });
    }
    go?.addEventListener('click', async () => {
      // The link opens the store (target=_blank) because the shopper tapped it; we only copy alongside.
      const code = t.dataset.code;
      if (code) {
        try { await navigator.clipboard.writeText(code); if (toast) toast.textContent = `Copied ${code}. Paste it at checkout.`; }
        catch { if (toast) toast.textContent = `Code: ${code} (copy it from here)`; }
      }
      track(code ? 'copy_code' : 'store_click', { store, offer: id });
      if (ask) ask.hidden = false;
    });
    for (const b of t.querySelectorAll<HTMLButtonElement>('[data-vote]')) {
      b.addEventListener('click', () => {
        const worked = b.dataset.vote === '1';
        t.querySelector<HTMLElement>('[data-vote-row]')!.hidden = true;
        const save = t.querySelector<HTMLElement>('[data-save]');
        if (worked && save) { save.hidden = false; save.querySelector('input')?.focus(); }
        else send(store, id, worked, null, t);
      });
    }
    t.querySelector<HTMLFormElement>('[data-save]')?.addEventListener('submit', (e) => {
      e.preventDefault();
      const v = Number((e.currentTarget as HTMLFormElement).querySelector('input')!.value);
      send(store, id, true, Number.isFinite(v) && v > 0 ? v : null, t);
    });
  }

  async function send(store: string, offer: string, worked: boolean, saved: number | null, t: HTMLElement) {
    const done = t.querySelector<HTMLElement>('[data-thanks]')!;
    const save = t.querySelector<HTMLElement>('[data-save]');
    if (save) save.hidden = true;
    done.hidden = false;
    done.textContent = 'Saving your report…';
    try {
      const r = await fetch('/api/codes/report', {
        method: 'POST', headers: { 'content-type': 'application/json', accept: 'application/json' },
        body: JSON.stringify({ store, offer, worked, saved, voter: voter() }),
      });
      const j = await r.json();
      done.textContent = j.message ?? 'Thanks, that helps the next shopper.';
      track('code_report', { store, offer, worked: worked ? 'yes' : 'no' });
      if (j.ok) stats(store).then(paint);
    } catch {
      done.textContent = "That didn't send. Check your connection and try again.";
    }
  }
}

export function initSignup() {
  for (const form of document.querySelectorAll<HTMLFormElement>('form[data-signup]')) {
    const msg = form.querySelector<HTMLElement>('[data-msg]')!;
    const q = new URLSearchParams(location.search).get('subscribed');
    if (q !== null) msg.textContent = q === '1' ? "You're on the list. First email this Sunday." : 'That didn’t work. Check the address and try again.';
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = form.querySelector('button')!;
      btn.disabled = true; msg.textContent = 'Adding you…';
      try {
        const res = await fetch(form.action, { method: 'POST', body: new FormData(form), headers: { accept: 'application/json' } });
        const out = await res.json();
        msg.textContent = out.ok ? "You're on the list. First email this Sunday." : out.message;
        if (out.ok) { form.querySelector<HTMLInputElement>('input[type=email]')!.value = ''; track('sign_up', { method: 'email', page: location.pathname }); }
      } catch { msg.textContent = 'That didn’t work. Please try again.'; }
      btn.disabled = false;
    });
  }
}

/** Home + stores list: filter as you type. */
export function initSearch() {
  const input = document.querySelector<HTMLInputElement>('[data-search]');
  const rows = [...document.querySelectorAll<HTMLElement>('[data-name]')];
  const empty = document.querySelector<HTMLElement>('[data-empty]');
  if (!input) return;
  const run = () => {
    const q = input.value.trim().toLowerCase();
    let shown = 0;
    for (const r of rows) { const hit = !q || r.dataset.name!.includes(q); r.hidden = !hit; if (hit) shown++; }
    if (empty) { empty.hidden = shown > 0; const s = empty.querySelector('[data-q]'); if (s) s.textContent = input.value.trim(); }
  };
  input.addEventListener('input', run);
  input.form?.addEventListener('submit', (e) => {
    e.preventDefault();
    const first = rows.find((r) => !r.hidden)?.querySelector<HTMLAnchorElement>('a');
    if (first) location.href = first.href;
  });
}

/** Still working page: list codes past their end date with recent "worked" reports. */
export async function initStill() {
  const root = document.querySelector<HTMLElement>('[data-still-root]');
  if (!root) return;
  const index = JSON.parse(root.dataset.index ?? '[]') as { slug: string; name: string; href: string; offers: { id: string; code: string | null; title: string }[] }[];
  const s = await stats();
  const list = root.querySelector<HTMLElement>('[data-still-list]')!;
  const items: string[] = [];
  for (const st of index) for (const o of st.offers) {
    const x = s[`${st.slug}/${o.id}`];
    if (x?.still) items.push(`<li class="dm-still__item"><a href="${st.href}"><strong>${st.name}</strong> <span class="dm-code-inline">${o.code ?? ''}</span> ${o.title}</a><span class="dm-muted"> · worked ${ago(x.lastWorked)}</span></li>`);
  }
  root.querySelector<HTMLElement>('[data-still-wait]')!.hidden = true;
  if (items.length) { list.innerHTML = items.join(''); list.hidden = false; }
  else root.querySelector<HTMLElement>('[data-still-none]')!.hidden = false;
}
