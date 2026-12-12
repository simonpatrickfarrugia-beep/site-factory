# Draft: strengthen the free gratitude journal page for "90 day gratitude journal" and "gratitude journal pdf"

**Site:** communityhelp.com.au · **Kind:** strengthen · **Page:** /free-daily-journal

**Target searches (Search Console, 11 Nov–8 Dec 2026):** "90 day gratitude journal" (position 6.7), "gratitude journal pdf" (28.5),
"gratitude journal pdf free download" (20), "free printable gratitude journal pdf" (29). Small numbers so far, but this page already
turns visitors into downloads (journal_90: 9 clicks in 28 days, the best CTA on any site in the factory).

**What the searcher wants:** a free, printable gratitude journal they can start today, and to know it's genuinely free (no email gate).

**Title (55):** Free Gratitude Journal PDF: Printable 90-Day Journal
**Description (151):** A free 90-day gratitude journal PDF to print at home: five minutes in the morning, five at night, plus prompts and affirmations. No sign-up, no email.

Why: the current title leads with "Free Gratitude Journal" but the searches that reach page 2–3 all say "pdf"; putting "PDF" and
"90-Day" up front matches both groups, and "no email" answers the worry people have about "free" downloads.

---

## Copy to add (a short FAQ under the download buttons)

**Is the gratitude journal really free?**
Yes. Both PDFs download straight away: no sign-up, no email address and no payment. If you'd rather have it bound, the same 90 days
is also sold as a printed A5 paperback, but the PDF is the full journal.

**How many pages is it, and what size?**
The 90-day PDF is 91 pages. There's also a two-page version with a single day, if you want to try it before printing the lot.

**How long does it take each day?**
About five minutes in the morning (three things you're grateful for, three actions that would make today great, one affirmation) and
five at night (three good things, one lesson, one win).

**What if I miss a day?**
Pick it up on the next page. The weekly read-back works fine with gaps; the point is noticing patterns, not a perfect streak.

**Can I use it with a group or class?**
Yes, print as many copies as you need for personal, school or community use.

_Every fact above comes from data/community-help-co/pages.json (files, howTo, print). The "group or class" answer is a permission only
Simon can give: delete it if he'd rather not._

---

SIMON'S LINE: ______

Question to prompt it: **What changed for you after the first few weeks of journalling every day?** (One or two sentences in your own
words. It goes under the quote at the top, and it's what makes this page more than another free PDF.)

**Build note:** the journal template (src/templates/chc/Journal.astro) has no FAQ yet. Add an optional `faq` array to
`free-daily-journal` in data/community-help-co/pages.json, render it with the existing CHC Faq component, and add FAQPage schema in
brands/community-help-co/site.ts.
