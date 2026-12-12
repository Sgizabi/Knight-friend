# The visitors' book: open letters, birds, commissions, the keeping room

The blueprint for the second track in the keeper's order (2026-12-10): visitor features and open
letters. Everything in §2 was decided by the keeper on 2026-12-06; §3 is what the code does today
(read 2026-12-11); §4 are new findings from that reading that need the keeper's call before
building; §6 is the build plan. Nothing here is built yet.

## 1. What this track is

Four things, all of which let people outside put something into Rooken's world:

1. **Open letters**: the mailbox loses its passcode for strangers. The passcode stays as the
   friend tier.
2. **Messenger birds**: a short note from a mood deck, flown to him, seen live; he may send a
   reply bird back.
3. **Commissions**: a visitor asks him to make something; he takes it, changes it or declines it,
   his choice.
4. **The keeping room**: a building he may choose to raise to keep what he made for people.

The rule over all of it (keeper: "as robust as possible"): every path that carries visitor text is
screened, escaped and audited before it opens, and nothing a visitor writes can steer who he is.

## 2. What the keeper already decided (2026-12-06)

### Open letters
- Passcode stays: **friends** (passcode) and **strangers** (no passcode) are two tiers.
- Strangers get a stricter screen. Their letters are not published word for word at first: the
  page shows **his summary + his full reply**.
- **Earned trust**: after ~3 clean letters on 3+ different days a stranger's letters show word for
  word. Trust changes what is *shown* only; every letter still gets both screens, the per-reply
  check and next-wake publishing. Any held or blocked letter, or a warden flag, drops them back to
  summary, with a longer road back. Trust rides on the visitor's cookie tag or keepsake code, so a
  new identity starts untrusted. The writer always sees their own letter in full. A note in the
  Letters section explains this.
- Separate daily caps for friends and strangers, plus a per-device cap.
- Strangers' claims shape his memory less.
- Names screened like visitor names (the help-meter name check).
- Keeper controls: hide a letter, pause the mailbox.

### The robust checker and the warden
- Normalize text first (zero-width characters, look-alike letters, leetspeak, spacing), then run
  the rules on both the raw and the normalized text.
- Two independent screens for strangers; hold if **either** objects; unsure -> hold for the keeper.
  Friends block only on clear problems (as today).
  - Screen A: gpt-oss-safeguard-20b on Groq (already in the check ladder).
  - Screen B: Gemini Flash (already wired for the jester and the Neighbours; a different provider
    has different blind spots). Gemini's free tier may use prompts for training: a privacy note
    goes on the form.
  - The stranger screens get **their own token budget**: a flood can never use up Rooken's own
    allowance or the friends' check.
- Strict JSON verdicts (today the first ALLOW/BLOCK word anywhere wins).
- **Fail closed** for strangers (today a letter is posted when the checker is down).
- Per-reply check (today one bad reply holds every reply in the batch).
- Strangers' content is published on the next wake, never at once.
- Warden: auto-hide; auto-pause strangers on spikes (reopens after a day); drift is a FLAG only (it
  never edits him); weekly spot audit of passed letters with a stronger model; a GitHub issue only
  when it acts.
- A test set in apptest: adversarial letters that must be held, friendly letters that must pass,
  hostile markup.
- Code-safety rule: visitor text only ever travels as env/JSON data and is escaped on every page
  (Streamlit `escape()`, keep.html `esc()`); never in a shell, eval or raw innerHTML.

### Messenger birds and reply birds
- The visitor picks a bird (pigeon, crow, robin; an owl at night), cute style.
- The note comes from a **mood deck** (warm / road news / nudge / warning), plus an optional
  screened name.
- One per visitor per day, one bird in the air at a time.
- Arrival is seen live by everyone: lands on his wrist if awake, waits on the sill if asleep, finds
  him outside, circles high when a hostile being is near.
- Notes kept in a box. Replies wait on the visitor's cookie tag, with an optional **keepsake code**
  to carry identity across devices. Regular senders' birds get names. Maybe a perch or dovecote he
  crafts. Warning birds count toward help against beings.

### Commissions
- The visitor picks who it is for (the keep / himself / a being / just because), an item, material
  and colour, plus an optional ~40-character screened detail line. Tiers: no passcode = picker
  only; mailbox passcode = picker + detail.
- The detail is never shown publicly (the tag and diary use his own words). A "for Name" tag goes
  through name screening. The form says "he makes what he can, and what moves him".
- One open commission per visitor, 1-2 a day, a capped queue. He takes, changes or declines (his
  choice). Made over 1-2 days through `do_craft` with the request as the subject, seen at the bench
  and in the diary, tagged "for <name>". A reply bird announces it; the visitor sees it in 3D.
- He is told what he has never made before. Final model look at the shape list. Keeper switch
  turns the detail line off; keeper control to remove an object.

### The keeping room
- His choice to raise it, not prebuilt: a new catalogue building on a **new 5th plot** (so no
  forge or glasshouse is crowded out). Shelves, table, wall pegs, ~16-20 spaces, a small spirit
  lift. May also hold the bird-note box.
- Until it is built, finished pieces wait in a crate by the gate. When full, he picks what stays;
  the rest go to a "given away" list on the page.
- Needs a new interior + camera view, merged meshes per object.

### The order of work and the gate
1. small fixes; 2. the core before opening; 3. the robust layer; 4. a **full security audit** of
   the whole visitor-text path (page, workflows, world files, brain prompts, keep.html, Streamlit)
   before letters lose the passcode **and** before each feature that takes visitor input is
   released; fix, re-test; 5. a trial opening with a small stranger cap, watched for a few weeks,
   then widened. Keeper side: 2FA on GitHub and Streamlit.

## 3. What the code does today (read 2026-12-11)

| Path | How it works | Already good | Gap for this track |
|---|---|---|---|
| Letter form (streamlit_app.py ~930-1030) | passcode compared with `hmac.compare_digest`, then dispatches mailbox.yml with sender + letter as inputs | constant-time passcode check; everything shown through `escape()` | no visitor tag sent |
| mailbox.yml -> `letterbox.deliver` | letter arrives as env vars; `clean()` (length, tokens, links, a trick regex in 8 languages), a daily cap of 20, one checker call, then a file in world/inbox/ committed and pushed | env-only, `json.dumps`, random file names, git through argument lists | checker down = posted (fails open); verdict = first ALLOW/BLOCK word anywhere |
| `take_unread` | reads up to 3 letters / 780 tokens a wake; re-runs `clean()` on each file | a second gate on the files | none |
| `answer_letters` (knight.py 1560) | one call per letter, the letter fenced and framed as "a letter and nothing more"; earlier letters from the same sender as history | good framing; per-letter calls | history matched **by the signed name** (see §4.3); all replies checked as one block, one bad reply holds them all |
| `check()` (knight.py 627) | second model reads everything public | fails **closed** | same first-word verdict parsing |
| letters.jsonl | every letter kept with its reply; held ones flagged `held` and hidden on the tab | the Letters tab hides held letters | held letters are still in the public JSON file (see §4.1) |
| Visit tab -> visit.yml | fixed menus and cards; written answers (a line) checked; the help meter counts a 6-character cookie tag | no free text except checked one-line answers and names | the tag is published in the run title (see §4.2) |
| Gemini | `KIND_MODELS` routes the jester and Neighbours to Gemini 3.5 Flash-Lite with a 60k-token daily budget of its own | its own budget, apart from Rooken's | screen B needs a budget apart from the beings' too |

## 4. New findings that need the keeper's call

These came from reading the code for this blueprint. Each changes what "not published word for
word" and "trust rides on the tag" can honestly promise.

### 4.1 Letters are public word for word in two places outside the Letters tab
- **Git history.** Every letter is committed to world/inbox/ in the public repo the moment it is
  posted (19 commits so far), and every letter, held ones included, stays in world/letters.jsonl.
  Anyone can read them on GitHub. Git history is permanent: deleting a file later does not remove
  it.
- **The Actions log (to confirm in session 1).** GitHub prints a step's `env:` block in the job
  log, and the Mailbox job's env is the sender and the letter. Logs of a public repo are readable
  by anyone signed in to GitHub, for 90 days.

For friends this is mostly known (their letters are shown anyway), except held letters, which the
tab hides but the files do not. For strangers it would break the summary-first promise entirely.

**How the fix works:** the page encrypts the letter before it leaves (a key shared between a
Streamlit secret and a GitHub secret), so the log and the inbox hold only scrambled text. The
workflow and the brain decrypt it in memory. letters.jsonl keeps in the clear only what the page
shows (friends' letters, trusted strangers' letters, his summaries and replies); held letters and
untrusted strangers' own words are stored encrypted. **Trade-off:** one more secret to keep (if it
is lost, stored encrypted letters can't be read again; new ones work once a new key is set), and
the keeper can no longer read a held letter on GitHub directly (a small keeper script, or the
keeper panel in §4.5, decrypts it).

**Options:** (a) encrypt everything new, friends' letters too (my pick: one path, and held friends'
letters stop being public); (b) encrypt strangers' letters only; (c) leave friends as today. Past
letters already in git history stay there either way: removing them means rewriting the repo's
history with a force push, which I would not do unless the keeper wants it.

### 4.2 The visitor tag is public, so it can be copied
The help item is `being:tag:name`, and visit.yml's run title is `Visit · help · <item>`, so every
helper's tag is listed on the repo's public Actions page. Today that costs little (a copied tag can
only count once for the help meter). With earned trust, reply birds and commissions riding on the
tag, someone could copy a regular's tag and read their reply birds or start as trusted.

**How the fix works:** the cookie holds a long secret (not 6 characters); only a keyed fingerprint
of it ever appears in run titles, files and prompts. The keepsake code is that secret written as a
few words the visitor can copy to another device. **Trade-off:** existing tags change once (the page
moves an old cookie to the new form quietly; helpers already counted stay counted). My pick: do it.

### 4.3 His letter memory follows the signed name, not the person
`answer_letters` finds "earlier letters between you" by matching the sender's name. Anyone who signs
as an existing friend's name is read as that friend, with that friend's history. Once strangers can
write, that is an easy impersonation. **Fix:** history follows the (fingerprinted) identity; the name
is only what he calls them. Two different people both called Mia become two Mias to him.
**Trade-off:** friends' existing history has no identity on it yet: the first letter from each friend
after the change starts a fresh thread unless their old history is linked by name once, on their
first letter from the new form (my pick: link once, by name, friends only).

### 4.4 Where the bird/commission features sit against the opening
Birds and commissions both need the identity and screening work from the first two sessions. Two
orders are possible:
- **(a) Foundation -> birds -> commissions -> keeping room -> full audit -> trial opening** of
  everything at once. One big audit; strangers wait longest for letters.
- **(b) Foundation -> audit -> trial opening of letters -> birds -> commissions -> keeping room**,
  each with its own audit before release. Strangers can write sooner, and the trial weeks of
  watching run while the other features are built; more audit passes (smaller ones).

My pick is (b): the trial needs weeks of watching anyway, and it is better spent while building.

### 4.5 Where the keeper's controls live
Hide a letter, pause the mailbox, switch off the commission detail line, remove an object, read a
held letter. Options:
- **(a) A keeper panel** on the Streamlit page behind its own keeper passcode (a new secret, not
  the mailbox one), which dispatches a small keeper workflow that writes world/moderation.json.
  Easy from a phone. More code, and one more thing for the audit to cover.
- **(b) GitHub only**: repo variables for the switches, and a hide list edited on GitHub web. No
  new code paths; clumsier, and reading a held letter needs a script.

My pick: (a), because the warden's alerts and the keeper's answer to them should be one click apart.

## 5. How the pieces fit (design for the build)

- **One identity**: secret in the cookie (or typed in as a keepsake code), a keyed fingerprint
  everywhere else. Every visitor feature (help, birds, commissions, letters) uses it.
- **One screening stack** (`brain/screen.py`, new): normalize -> rules on raw and normalized text ->
  screen A -> screen B (strangers) -> strict JSON verdict `{"verdict": "allow|hold|block",
  "reason": ""}` -> fail closed for strangers. Letters, bird names, commission details and "for
  Name" tags all go through it; friends' path keeps its lighter policy.
- **One moderation file** (`world/moderation.json`): hidden ids, pauses, trust per identity, warden
  flags. The page and the brain both read it.
- **One budget per purpose**: Rooken's allowance; the friends' check; the stranger screens; the
  beings' Gemini. A flood can only empty the stranger screens' own budget, and then strangers' mail
  waits (fails closed), it is never posted unchecked.

## 6. Build plan (proposal; each a fresh chat)

1. **Session 1: the letters' foundation.** Strict JSON verdicts and per-reply checks (the small
   fixes); confirm §4.1 on a real log, then the encrypted path (page -> workflow -> inbox ->
   letters.jsonl); the new identity (§4.2) and keepsake code; history by identity (§4.3); friend and
   stranger tiers with separate caps, per-device cap and fail-closed; nothing opened yet.
2. **Session 2: the robust layer.** `screen.py` (normalize, screen A + B, own budget), his summary +
   earned trust on the Letters tab, strangers' claims weighted lightly in memory, the keeper panel
   (§4.5), the warden, and the test set (adversarial, must-pass, hostile markup) in apptest, run
   against the real models within a small test allowance.
3. **Session 3: full security audit** of the visitor-text path, fixes, re-test; then (keeper's say)
   the trial opening with a small stranger cap.
4. **Session 4: messenger birds, the brain and the form** (deck, caps, queue, reply birds, notes
   box, named regulars, warning birds counting toward help).
5. **Session 5: messenger birds on the page** (the cute birds, flight, wrist / sill / outside /
   circling, owl at night), then the feature's own audit pass and release.
6. **Session 6: commissions** (form, queue, his accept/change/decline, `do_craft` with the request as
   subject, crate by the gate, "for Name", reply bird), audit pass.
7. **Session 7: the keeping room** (5th plot, catalogue building, interior + camera, shelves and
   pegs, given-away list).

Under option §4.4 (a), session 3 moves to after session 7.

## 7a. The revised lineup (keeper, 2026-12-11)

After talking it through, the keeper chose three new features and moved two to the back burner.
§6's session plan is out of date until the open questions below are settled.

**Chosen:**
- **Sit by the fire.** A visitor asks to sit with him a while: a figure (its own silhouette, never
  a recoloured Rooken) on the bench across the fire, seen live by everyone; he speaks a few lines
  in his own voice about his day; the visitor answers from a few picks (no free text). One sitter
  at a time; one AI call per sitting, under a cap and a budget of its own (like games).
- **His portrait of you.** The visitor describes themselves from a picker (cloak, what they carry,
  a bird on the shoulder, colours); he draws them through his existing easel path (`do_draw`,
  `craft.sanitize_svg`, `self.check`). It hangs in a "folk who came by" part of the gallery.
  Quality (keeper chose 1 + 2):
  1. Clearer prompt guidance: one figure, filling the frame, head and shoulders or full body,
     using what was picked; his own style stays.
  2. A code check before hanging: on the page, enough shapes, fills a fair share of the frame,
     uses the picked colours; on a fail he tries once more; a second fail ends as the easel does
     today ("the ink smeared"). A muddle never reaches the gallery.
  Not chosen: a code-drawn base figure he dresses (always readable, but partly our drawing and
  one shared pose). Before building: a real-model test of ~6 portraits from different picks
  (~20k of his 175k daily tokens, recorded as test usage).
- **Being known.** Repeat visitors build a small impression in his memory. Guards so it never
  reshapes who he is:
  1. Impressions live apart from his character sheet and self-description; `condense` (where he
     rewrites who he is) does not read them.
  2. Written in his own words, neutrally ("comes at night, quiet, asked for a portrait"); he is
     never told how to feel about anyone and may find someone tiresome.
  3. Only those who came since he last woke enter his thoughts, a few at most; the rest wait, so
     his own projects, the beings and the weather keep their room.
  4. Rides on the fingerprinted identity (§4.2), so a regular can't be impersonated.
  5. If open letters ever come, the drift flag watches for slow drift.

**Back burner (keeper 2026-12-11; to be built eventually, not now):** commissions (my note: in
picker-only form, finished pieces in the crate by the gate) and the keeping room.

**Found while weighing portraits (2026-12-11):** the gallery is empty because he has never picked
the `draw` activity; he does sketch, but through a pastime he invented ("quiet-sketch", 4 times),
and pastimes leave only a diary entry. A possible small change, keeper's call: let a drawing-type
pastime leave a real sketch (widens what his own choice produces; doesn't push him to draw).

**Messenger birds DROPPED (keeper 2026-12-11):** too much overlap with letters to stand on their
own (two ways of messaging him, split only by length). Portraits and replies appear on the page
with no courier. Not on the back burner: dropped.

**Session plan for this lineup (keeper approved 2026-12-11; replaces §6):**
1. **Being known + portraits** (both mostly brain and plain page sections, no 3D figure).
   - Early: the real-model test of ~6 portraits from different picks, shown to the keeper while
     the rest goes on (keeper checkpoint).
   - The visitor ID fix (§4.2): secret cookie + keyed fingerprint (old tags move over quietly).
   - Being known: impressions with the five guards; who came since he last woke enters his thoughts.
   - Portraits: the picker, the prompt guidance, the code check with one retry, the "folk who came
     by" gallery section.
   - Small letter fixes: strict JSON verdicts, per-reply check, held letters' text no longer saved.
2. **Sit by the fire** (fresh chat): brain (the sitting, his lines, the visitor's picks, cap + own
   budget) and the page (the visitor figure with its own silhouette on the bench, live for all
   watchers; clearance + motion checks). Then the audit of every visitor input path the three add
   (picks, names, the ID), fixes, and release (keeper's say).

2 sessions, against 7 in §6. Not one session: a long chat costs more weekly usage than two fresh
ones, the fire's 3D figure deserves a session of its own, and the portrait test needs the keeper's
eyes partway through.

**Open letters to strangers: BACK BURNER (keeper 2026-12-11).** Friends keep the passcode mailbox; strangers connect through the fire, portraits, being known, the gate and the checked one-line answers to "Rooken asks". When it comes back, §2 and §4 hold the design (keep the protective core, cut the comfort parts). Session 1 also stops saving the text of held letters (they are public in letters.jsonl today).

**Was open:** open letters (and if so, the full
protective core of §2 with the comfort parts cut: keeper panel -> GitHub, weekly audit -> keeper
reads during the trial, earned trust = keeper's taste, keepsake codes optional), and the §4 calls.

## 7. Open for the keeper before session 1
- §4.1: encrypt (a) everything new / (b) strangers only / (c) as today; and leave past letters in
  git history (yes / rewrite)?
- §4.2: move the visitor tag to a secret + fingerprint (yes / no)?
- §4.3: letter memory by identity, friends' old history linked once by name (yes / other)?
- §4.4: order (a) or (b)?
- §4.5: keeper panel (a) or GitHub only (b)?
- Screen B and the stranger budget: a separate Gemini budget for screens (suggest ~40k tokens a
  day, apart from the beings' 60k), and the weekly audit model (free: the strongest Groq model;
  paid: Claude Haiku, cents a month).

## 8. Session 1 BUILT (2026-12-11): being known, portraits, the visitor ID, letter fixes

Committed, **not pushed, not released** (release is session 2's, keeper's say).

**The visitor ID (§4.2).** The cookie `keep_visitor` now holds a 32-character random secret
(`secrets.token_urlsafe(24)`) that never leaves the page. Every visit carries only
`who` = HMAC-SHA256(visitor_key, secret), first 12 hex. visit.yml has a new optional input `who`;
the run title puts it first: `Visit · knock · @3f9a0c1d2e4b · -` (older titles still parse).
Help items carry the fingerprint as their tag (old 6-character tags still read). An old 6-character
cookie gets a new secret on the next visit (a visitor mid-being when it changes could count twice
for that one being: minutes, once). **Before release the keeper adds a Streamlit secret
`visitor_key`** (any long random string); until then the page derives a key from the gate token,
which works but changes if that token is ever replaced (everyone becomes a stranger again).

**Being known (`brain/known.py`, `world/known.json`).** Each visit with a fingerprint is noted:
days seen, what they did, time of day, any screened name they gave. At a wake, up to 3 people who
came again (seen on 2+ different days; most days first) enter his visit news as [A]/[B]/[C] with the
facts and his last note; the rest wait up to 3 days. In the diary call he may fill `visitors_noted`
(what he calls them, a note in his own words, 160 chars). The five guards hold: notes live apart
from his sheet; `condense` never reads them (selftest checks); neutral wording, no "friends", no
feelings prescribed; few per wake; identity by fingerprint (two "Mia"s are two people). Notes are
dropped if the diary check holds the entry. Not shown on the page anywhere (yet: keeper's call).

**Portraits (`brain/portraits.py`, `world/portraits.json`).** Visit tab: six lists (wearing, head,
carrying, with you, two colours from 10, swatches shown) and an optional screened name; one request
per visit, 3 a day for everyone, 6 waiting at most, one waiting per visitor, let go after 4 days.
He sees requests in his news; when any wait, `portrait` is one of his choices (draws the oldest). The
prompt lists what the visitor will look for (cloak, head, what they carry, the animal) and gives the
colours' hex as a hint. The code check (`judge`): >=10 shapes not counting full-width scenery, both
picked colours present (RGB distance <= 80, gradients count), and the shapes in their colours span
>=45% of the frame's height. One retry told what was off; a second miss = "the ink smeared"; then
the usual content check. Hangs in the gallery with `portrait: {who, name}` (so also on the keep's
walls / easel like any drawing); Gallery tab has a "Folk who came by" section ("for Name"); the
Visit tab shows the visitor their own portrait, or that it didn't come out. Effects on his needs =
the same as drawing. Real-model test: 12 portraits (two prompts x 6 picks), 12/12 passed the
code check first try, ~1.8k tokens a drawing, 33k test tokens in all; review page
docs/dev/portrait-test/. Keeper's verdict on the look: "cursed, in a very funny way". Whether
to keep the crude look or raise it is open.

**Letter fixes.** Checker verdicts are strict JSON (`{"verdict": "allow|block", "reason"}`, json_mode,
`llm.read_verdict`): knight.check fails closed on an unclear reply, the friends' letter screen and
name screen treat it as "couldn't run" as before. Each visitor reply is checked on its own (one bad
reply holds back only its letter). A held letter is saved without its words or reply (the Letters
tab says "This letter wasn't posted"); held letters are left out of his letter history. (Past
letters stay in git history and world/inbox commits: back burner with open letters.)

**For session 2's audit:** Rooken's own workshop pages render in iframes on the same page and could
read `document.cookie` (CSP stops fetches, not navigation); his name screen and portrait names go
through `screen_name`; `who` is validated in the workflow (12 hex or empty).

Tests: selftest (new section), apptest (help + portrait through the page, fingerprint sent, secret
never sent), a practice wake (regular returns, asks for a portrait, retry, drawn, noted).

## 9. The drawing side cut back (keeper, 2026-12-11)

**His eyes: built, tested, then removed** (commit 32b49157, reverted in df0c1e8e; restore with a
revert of the revert). Headless Chrome drew each drawing, Gemini looked, he chose to hang it or redraw
once, and kept a drawing notebook. Findings worth keeping: gemini-3.5-flash-lite reads pictures
honestly but over-calls "floating" parts and parrots prompt examples; gemini-3.5-flash read them the
way a person does (Moth = "a guitar pick or map pin", the crow = "a bowtie"), ~1.7k tokens a look.
Chrome's `--blink-settings=scriptEnabled=false` stops its own screenshot (use the page's CSP).
Removed because with portraits gone he would rarely or never draw (0 draws in 3+ weeks): idle code,
an unverified Chrome on the runner, and a small security surface for nothing.

**Portraits: cut completely.** The keeper found them reading "very wrong" (a head in a torso, a
raindrop with a smile). Gone: his portrait choice and news, `do_portrait`, `brain/portraits.py`, the
Visit tab picker, the Gallery's "Folk who came by", the `portrait` visit kind (visit.yml, visitors.py,
keep.html), being known's "asked for a portrait", the tests and docs/dev/portrait-test. Never released,
so no live data to clean. Selftest asserts they stay gone.

**Coats of arms: tested, dropped** (6 on the real model, ~1.8k tokens each): no faces or smiles,
mottos very his own ("Steady as Stone", "In quiet we keep"), but the charges unreadable (Gemini
recognised 0 of 12; animals were blobs). The keeper: drawing as a visitor experience is scrapped.

**Kept:** his own `draw` activity, any subject (his choice; realistically stones, walls, repair
plans, if he ever picks it). If he draws a horror being, it hangs (keeper: leave it; his crude
testimony fits "glimpsed, never shown"). The Gallery tab now shows only once there is a drawing
(`GALLERY_SHOWN`, like the Games tab); the keep's easel and walls show drawings as before.
**Not done (keeper: bloat):** Quiet Sketch stays diary-only.

## 10. Session 2 BUILT (2026-12-11): sit by the fire, and the audit

Committed, **not pushed, not released** (the switches `fireside.OPEN` and `FIRE_OPEN` in docs/keep.html are off;
preview with `?fire` on the home page, or `keep.html?demo&fire&outdoors` plus `__keep.fire.update(...)`).

**Keeper's calls (2026-12-11):** inside, by his own hearth (the rule "visitors never come in" now reads "they come
in only if you let one sit by your fire", in his visit news and the game stone's setting); one AI call per sitting.

**How it works (`brain/fireside.py`, `Hearth`, one seat shared by everyone on the home page, like the game stone):**
- The visitor asks on the Visit tab (optional screened name). World limits first, no call: asleep, a being about,
  worn out (rest < 12), out beyond the walls, at the game stone with someone. Then ONE call in his voice
  (~1k tokens, ~1 s): `sit` (his choice), what he says as they sit (or calls back through the gate), an answer
  ready for each of three things they might ask, a line after a long quiet (or nothing), goodbye. Then the
  public check (`llm.PUBLIC_POLICY`, now shared with knight.check) on all of it: anything it won't pass, or a
  check that can't run, and there is no sitting (fails closed). A yes with missing answers is treated as no answer.
- The three things to ask come from a fixed deck (`PICKS`): two of day / making / on your mind / anything
  strange / who you were before, and one small one that fits (the fire; out beyond the walls if he went today;
  the dark; wind, rain or snow). Plus "Sit quietly a while" and "Say goodnight / goodbye". No typing at all.
- Timing is the server's: 20 s to walk in from the road through the west gate and his doorway (the gate swings
  open for them), his first line 1.5 s after they sit, each answer 2.5 s after the question, the next pick
  only once his answer has had time to be read. Lines not yet said when they leave are dropped.
- It ends on goodbye, when the sitter's page goes quiet for 45 s, or after 8 minutes (he sees them off).
  Then a visit of kind `sit` (`asked ids:bye|left|long:name`, with the fingerprint) goes to him: his next
  wake's news says who sat and what they asked; being known counts it ("sat with you by the fire"); spirit
  lifts a little (3 a sitting, at most 8).
- Caps: one seat; 14 asks a day for everyone; 2 a day per visitor (fingerprint, or the page session).
  Tokens: his talk with visitors now shares one allowance with the game stone (`games.GAMES_BUDGET`, main
  25k as before, the checker's model raised 25k -> 45k: it has plenty of room under Groq's limit).
- What he's told: time, weather, what he's doing ("they can see you from the gate; whatever you say stays
  true to that"), mood and needs, his last two diary entries if from today, where he went out today, how many
  sat with him today, and for a visitor seen on 2+ days only plain facts (days, what they did). **Not** his
  private note or what he calls them (that is still the open being-known call: show visitors his name for them?).
- On the page: the guest is one of the road's people built from a number derived from their fingerprint (the
  same visitor always looks the same), in a long travelling cloak (never red, his cape's colour), carrying a
  small lantern they set down by the log. A sawn log stands across the hearth from his stone seat (only when
  the switch is on). The sitter's keep flies to a view from beside the hearth; watchers get a "🔥 … · watch"
  chip. His lines over him, theirs over them (italic). A trip starting mid-sitting now waits (also for games).

**Real-model test (docs/dev/fireside-voice-test.md, -round2.md; 13.6k test tokens, recorded and pushed alone):**
6 sittings then 3 after fixes. In his voice, short, true to his day (the glass-shard lamp, the wobbly stone).
He declined 2 of 6 the first round. Fixed after round 1: declining with a made-up "I'm asleep" (the prompt now
says they can see him); "the river" for the lake (the prompt now says where he went); "What's on your mind
tonight?" offered in the morning (now "What's on your mind?"). After a long quiet he chose to say nothing in
9 of 9 (left as his choice: the visitor sees the quiet). Call-per-turn measured for comparison: ~0.3 s and
~570 tokens an answer.

**Measured on the page:** feet 2-8 mm above the floor, thighs on the log with 0 vertices inside it, the
gathered tunic 0 inside, lantern on the floor; the path keeps ≥1.0 m from the fire's centre and 1.3 m from
his seat; +0.3 ms a frame with a guest; no console errors.

**Audit (session 2: every visitor input path the three new features add):**
- Picks: only ids from the offered list are taken, server side (a typed or forged id is refused; selftest).
  Words are the deck's. The visit item is matched by a strict pattern (known ids, no repeats, letters-only name).
- Names: letters only, 2-16 (page and server), screened by the checker on the page and again in the Visit run.
- The visitor ID: the fingerprint goes in the run title as before; the page sends only it, never the secret
  (apptest). Watchers get a look number derived from it (20 bits, no more than the sitting's public run reveals).
- Everything shown: escaped on the home page (every raw-HTML value checked), `textContent` / `esc()` on the keep.
- Session 1's open worry, tested: a page framed as the Workshop tab frames his pages (`sandbox="allow-scripts"`)
  cannot read `document.cookie`, reach the home page, read or write the fire bridge, or navigate it (all
  SecurityError). No change needed.
- Workflow: visit.yml still passes inputs as env only; `sit` added to its kinds.
- Known limits: someone clearing cookies gets a new fingerprint (the 14-a-day cap still holds the budget);
  the seat can be held up to 8 minutes a sitting; if Groq is busy (his own wake using the per-minute limit),
  an answer can take up to a minute and an ask expires after 60 s with no sitting.

**Tests:** selftest (new fireside section), apptest step 7 (a whole sitting through the home page: let in,
one question answered, goodbye, the sit visit sent with the fingerprint and never the secret). Both pass.

## 11. The fire, round 2: APPROVED plan (keeper, 2026-12-11), not built

**Why:** 11 fixed picks get stale fast, and several ("How has your day been?", "What have you been working on?")
are question cards said aloud. The fire needs its own purpose that visitors can feel: **being with him, here and
now.** The cards stay the "tell me about you" channel; nothing at the fire asks about his life lately the way a card would.

**What a sitting offers (still ONE call per sitting, ~1,300-1,400 tokens):**
1. **He asks you back** (the heart of it): partway through he asks the visitor something ("Where did you walk in
   from?", "Do you have a fire like this at home?"); they pick one of 4 fixed replies, he reacts (his reaction to
   each reply written in the same call, ~60 tokens each), and the reply goes to being known ("you're the one
   from the coast"). **Replies stay FIXED, never typed** (keeper agreed: typed text from strangers on an
   all-ages page is the biggest risk; kids would type real names/towns into his memory; people would try to
   steer him; it would force a call per turn).
2. **Things you do:** hand him a stick, warm your hands, show him your lantern, offer to help at the bench
   (he may refuse), point at the sparks, ask to see the last thing he made. (The old idea 4, fireside things
   like "Tell me a story" or "What shape is the fire making?", folds in here as a few lines.)
3. **What's in the room right now**, built from the live world: the being that came today ("Was that the jester
   earlier?"), what's on the bench, the fox, the moon, the weather. Endless and always current.
   Kept: sit quietly, goodnight.

**Variety, guaranteed (keeper's condition):** his-questions deck of ~60-80, each with 6-8 replies of which 4
show; he never asks the same visitor the same question twice (tracked by fingerprint); follow-ups unlock from
earlier replies, so a regular visitor's sittings build on each other; all hand-written, **keeper reviews the
deck before the build**; selftest enforces no repeats, a minimum per kind, no overlap with
brain/question_deck.json.

**Budget RAISED (keeper, 2026-12-11, done):** his talk with visitors (`games.GAMES_BUDGET` main) 25k -> 40k;
his own cap (`knight.DAILY_BUDGET`) 175k -> 160k so the two still fit Groq's 200k a day for his model (selftest
checks the sum). His real use is 87k-112k a day over the last two weeks, so 160k leaves ~48k spare. Trade-off:
on a heavy test day (today's tests used 75k on his model) late calls could hit Groq's limit; tests should
check usage first. Keeper checked 2026-12-11: no KNIGHT_DAILY_BUDGET repo variable on GitHub (only the creatures one),
so the 160k in the code is what he runs on.

**No standalone call-per-turn test** (keeper agreed): fixed replies don't need per-turn calls. Folded into the
build at no Groq cost: the edge cases (check rejects mid-sitting, Groq error, visitor leaves while waiting,
budget runs out mid-sitting: what does the visitor see?) and a budget simulation on busy days. The build's
own real-model test of the new prompts still runs (quality standard).

**Test budget check (keeper, 2026-12-11): FIRST step of the next session, before the decks.** One shared
check every real-model test calls before it spends anything: today's tokens on his model (world/usage.json,
world/test_usage.json from origin/main) + room kept for his talk with visitors (40k) + the test's planned size
must fit 200k; if not, it says so and the test waits for another day. Every test script uses it, so it can't
be forgotten. (The GitHub-variable guard is NOT needed: no such variable is set.)

**BUILT (2026-12-11):** `llm.test_room(planned, note)`. Reads origin/main's world/usage.json + test_usage.json
(fresh fetch; unpushed local test records count too; fails closed offline), per model: his use + tests + kept for
visitors (GAMES_BUDGET: 40k main, 45k check) + planned <= 200k (or a limit Groq told him). Can't be forgotten:
`Brain.chat` refuses any Groq call off GitHub (`GITHUB_ACTIONS`) and off the live app (the app sets `llm.LIVE` when
its key is a Streamlit secret) until a check passed today, and stops a test once it reaches its plan. The plan
goes in the environment (`KNIGHT_TEST_ROOM`) for a program the test starts. voicetest.py (`--plan`) and
games_local.py (`--plan`) use it; selftest checks the arithmetic, the refusals, and that every script calling
record_test_usage also calls test_room. Dry run 2026-12-11 17:22 UTC: a 20k test fit (194k of 200k) but would
leave him ~6k of his 160k for the rest of the day. **Keeper 2026-12-11: YES, keep his evening (built):** on his model the test must also fit his own cap (which counts tests) with what he usually uses in the hours left of his UTC day: max(llm.HIS_TYPICAL_DAY 112k/24, his own pace today once 3+ h in) x hours left. Dry run 2026-12-11 19:10 UTC: even a 5k test refused (67k his + 75k tests + 5k + 22k evening = 170k of 160k): today's earlier tests already leave him ~5k short.

**Decks DRAFTED (2026-12-11), waiting for the keeper's review:** docs/dev/fire-decks.md (made from brain/fire_deck.json by docs/dev/fire_deck_md.py; edit the JSON, then re-run it). 79 questions (64 for anyone, 15 follow-ups), 6-8 replies each (497), each reply with what being known keeps; 26 things you do (with the motion each needs); 14 room-now picks from the live world. Four small calls for the keeper on that page: A he picks 1 of 3 questions (or none)? B a 'Just smile' reply always there? C one question a sitting? D old questions come back once a regular has had them all?
**Keeper 2026-12-11:** A YES (he picks 1 of 3, or none), B YES ('Just smile' always), D YES (old questions come back with the past reply in view). C OPEN: one question a sitting, or up to two at his choice in longer sittings.
**Keeper 2026-12-11: at the fire he calls people by his own name for them** (being known's `call`; settles the open 'show visitors his name for them?' for the fire). Only the name goes to the fire, never his private note. Proposed with it (keeper weighing): 1 he's told the notes from their past replies when they sit; 2 callback questions that fit any past reply ('Last time you said you ... Anything changed?', fixed replies); 3 second-level follow-ups; 4 he remembers what he told them; 5 depth grows with visits (callbacks/follow-ups for 3+ days).
**Keeper 2026-12-11: ALL of 1-5 APPROVED, and C settled:** at most ONE fresh deck question a sitting; a SECOND question only if (1) it is a callback or a follow-up (so only for someone who has answered him before), (2) the sitting has gone on a while and the visitor has done a few things, never straight after the first, and (3) he chooses to ask it ('Just smile' always there). Budget: ~+300 tokens for a second question, +100-200 for his notes on a regular; worst case ~27k of the 40k. Still to write for the keeper's review before the build: the callback patterns (2) and the second-level follow-ups (3).
**Written 2026-12-11, APPROVED by the keeper 2026-12-11 as written** (docs/dev/fire-decks.md, section 'For review'): CALLBACKS = every reply tagged with a family (still 211 / since 28 / again 48; 120 never come back); he words the opening line himself in the one call (a 'you ...' template would garble 214 of the 287 notes), visitors pick from the family's fixed replies (7/7/6), a new note goes beside the old; rules: notes 2+ days old, each called back once, a waiting follow-up goes first, offered among his 3. SECOND-LEVEL FOLLOW-UPS = 16 (one per follow-up, two for the hills), never in the same sitting as the reply that unlocks them; depth stops at two.

**Order:** fresh chat: test budget check -> write his-questions deck + things-you-do deck -> keeper reviews -> build + tests -> release
(keeper 2026-12-11: sessions 1 + 2 are released TOGETHER WITH this round, not before).

## 12. The fire, round 2: BUILT (2026-12-11), not released

Committed locally with sessions 1 and 2 (the switches `fireside.OPEN` / `FIRE_OPEN` still off). **The real-model test
gates the release** (keeper 2026-12-11: build first, test after the budget reset at 7 PM US Eastern):
`py -X utf8 brain/firetest.py` (six sittings, ~18k on his model + ~6k check, through `llm.test_room`; it refused
today, 306 over). Then the keeper reads docs/dev/fireside-round2-test.md.

**How it works now (brain/fireside.py; the words are brain/fire_deck.json, unchanged but one button):**
- At the gate the code fixes the sitting's **plan** before his one call: a pool of 6 things (3 on offer at a time, a used
  one replaced; at most 3 "room now", one of them among the first three), only those whose conditions the live world
  meets (`world_now`: night/morning/season, the sky, the real moon's phase, the cat/fox from the animals schedule, where he
  went, a fish today, the last thing he made, a project in progress, the wood pile, rest, the being that came today
  from encounters.jsonl named as in his bestiary, today's candles/gifts/games from the Visit runs, someone sat today).
- **His questions:** 3 offered (call A); for a regular (came on 3+ days) the first is a waiting follow-up, else a callback.
  Fresh ones he hasn't asked this visitor, kinds varied; once every one has been asked, the old ones come back with the
  past reply in view (call D; he words those, and callbacks, himself). Each shows 4 of its replies at random + "Just smile".
  The **second question** (call C): only offered for a regular, only follow-ups/callbacks, never the first one again; asked
  only if he chose one, after their answer to the first, 2 more things done and 150 s sat down.
- He asks the first after their first thing (or 45 s of nothing). While his question waits, the only picks are the
  replies (or goodbye). Never the same question twice: being known's record, plus the seat's own memory for today (his
  wake hasn't read today's sittings yet).
- **What he's told:** his name for them (`call`), their last 6 answers at the fire (dated), and what they did and asked
  about the last 2 times (**"remembers what he told them"**, built from the ids: "asked you for a story", "asked about
  the fish you caught". Not his exact words: those would have to ride in the public visit title as free text; the
  trade-off is he remembers the topics, not what he said). Never his private note.
- **His one call** returns: sit, open, a line for each of the 6 things, `ask` (pick + reactions to 1-4 + smile), `ask2`,
  quiet, bye. A question with any piece missing is dropped (no half question); a yes with fewer than 3 things ready is no
  sitting. All of it goes through the public check together (fails closed).
- **The record** (visit kind `sit`): `<did>:<ending>:<name>:<answers>`, e.g. `stick.hands:bye:Wren:road.from-1+cb-home.fire-5-2`
  (ids only; 0 = smiled; at most 7 things, 2 answers; the longest possible title is 155 characters). GitHub documents no
  limit on run titles; the reader is strict, so a title ever cut short is dropped, never misread. **Check the first live
  sitting's run title in full.**
- **Being known** (`known.fire_update`, on his wake): `fire.asked` (question -> day), `fire.notes` (their answers as the
  deck's notes, 40 kept; a callback's new note goes beside the old, which is marked as brought back), `fire.told` (the
  last 5 sittings' things). His wake thoughts on a regular now include "By your fire they told you: ...". His news says
  what they did and how they answered ("you asked them "Where did you walk in from?" and they said "From the coast."").
- **On the page:** each thing they do is a gesture (`DOES` in docs/creatures.js; selftest checks every pick has one),
  with a stick, bread, pebble or blue glass as props; no words over them for things done (hum shows ♪ ♫), a reply shows
  as their line, a smile as 🙂. The Visit tab shows things done as "↳ Hand him a stick for the fire".

**Measured (settled, by stepping the scene):** holding out a hand: 0.52 m out at 0.84 m; the toast stick's tip 0.26 m
from the fire's centre at 0.84 m (over the flames); warming hands both 0.54 m out at 0.74 m; the lantern lifted to
1.04 m; looking up 42° above level, resting eyes 43° below; feet slide 0.2 m toward the fire; to the stair 50° round;
the ash stick's tip 1 cm above the hearth slab's lip, 0.71-0.72 m from the centre (outside the ring of stones at
0.53-0.67) through the whole scratching. No console errors.

**Knock (keeper, 2026-12-11):** "Knock on a wall stone" reached into the air, so it is now "Knock on the log you're sitting
on, to hear if it's hollow". The guest leans forward and raps the front corner of their log, under the rim, with their
left hand (the side the sitter's view sees; at the log's side the cloak's drape hid it). The aim is in metres from the
log's foot, so every height hits the wood. The hand goes out round the thigh and back the same way. Measured on 5 guests
(looks 4242, 17, 90001, 555, 31337): knuckles 3-4 mm from the wood at each tap, 11-12 mm between taps, never in it; the
hand at least 20 mm clear of the legs all the way.

**The hood: replaced by a chosen look (keeper, 2026-12-11, later the same day).** The hood-up mesh and its point are gone;
the guest wears the cloak's hood down (roadFolk's fold of cloth at the neck, as road folk wear it) and shows their own face.
Instead, a visitor may choose **how they look by the fire** on the Visit tab, in an expander above the name box, before they
ask (the seat takes it at the gate, so there is no swap mid-sitting). Not asked as man or woman: **hair** (long, tied back,
short, shaved), **build** (slighter, taller: roadFolk's slighter frame 1.58-1.74 m or the broader one 1.66-1.82 m), **cloak**
(moss green, slate grey, deep blue, ochre, plum, charcoal, brown, teal: the same 8 colours as before, never red). Each may be
left to chance, which is the default, and anything left to chance is exactly what their fingerprint gave before (the same
random draws in the same order). Plain words, no picture.
- **Where it's kept:** only in the visitor's own cookie on the home page (`keep_look`, a year, written when they change a box,
  value `h.b.c` digits), beside their secret. Never in the visit's record, its run title or GitHub (apptest checks the sent
  record holds none of it).
- **How it reaches the page:** `fireside.look_choice` lets only the listed options through (ASCII digits in range; anything
  else is chance) and `look_of(who, sid, choice)` folds it above the random part: look = random (< 1e6) + 1e6 x ((hair x 3 +
  build) x 9 + cloak). `creatures.js guestChoice(look)` reads it back. Selftest checks the two lists match.
- **Fixed on the way:** roadFolk's `bald` keeps a fringe round the back, so "shaved" draws `none` (no hair at all; random
  guests keep the fringe). Long hair was only a curtain behind the head and read as short from the front, so the guest's long
  hair also falls down each side of the face to the jaw (`longFront`, guest only; random long-haired guests get it too).
  Measured on 4 guests through 15 gestures (knock, stair, moon, eyes, shake, hum, toast, ash, hands, cat, thumb, smile, rain,
  lantern, still): the falls stay 2.2-2.4 cm from every vertex of the body, cloak and hands (at first they reached the
  collar, 2-10 mm: shortened to the jaw).
- **Seen, for the keeper:** in the fire's own light the cloaks warm a lot on the near side: plum reads red-pink, ochre and
  charcoal orange, deep blue brownish. The names are right; the light shifts them. Keeper, 2026-12-11: keep plum as it is.
- Tests: selftest (lists match the page, bad cookie values are chance, nothing chosen = the old look, the code's place);
  apptest (choose shaved + plum, the seat gets (4, 0, 5) at the gate, the record sent has no look in it).

**The real-model test (2026-12-11, 22:05 and 22:11 EST).** Run 1 (all six, docs/dev/fireside-round2-test.md, 11,966
tokens): he asked nothing in 3 of 6 (newcomer, call D, the lantern one); a regular's reactions only said their replies
back; "anyone sat today" was wrong in 2 and invented things left behind in 2; greetings repeated word for word. Fixed:
the reactions are asked for in his own words ("never just their words again") and `echoes()` drops a question whose
reaction is only their reply said back; his pick is read leniently ('(A)', 'a)') and reactions may come nested; the
visitor count is said as a fact he keeps to, "don't make up what anyone did or left"; the greeting asks for his own
words, not a stock one. The test now shows his raw answer when a question is missing. Run 2 (the four that went wrong,
docs/dev/fireside-round2-test-b.md, 8,719 tokens): all four asked (both callbacks and call D worded well: "Your hills, do
they still feel like home?"), no echoes, the count right in all four; the one question not asked was his own choice
(`{"pick": ""}`). Left: "Come in, the fire's warm enough for two" opens 3 of 4 (the nudge didn't take); one invented
"broken glass shard"; a few reactions misread the answer ("Not any more." about staying up late -> "Sleep's a rare guest").
Also: `llm.test_room` now uses his own pace only after 8 hours of his day (two early wake-ups read as 270k and refused
every test).

**Budget (estimate until the real test):** one sitting ~1.45k tokens in (persona + prompt, worst case: a regular with
notes, 6 things, two questions) + ~0.4k out + his low thinking = ~2.0-2.5k on his model, + ~0.6k for the check on the
checker's allowance. A full day of 14 sittings: ~32k of the 40k his talk with visitors has (shared with the game stone),
~9k of the checker's 45k. On such a day the game stone could run short late; both fail closed (no answer from the hall,
nothing half-said). Round 1 was ~1k a sitting.

**Changed in the decks:** "Look at the {thing} by the hearth" -> "Look at the {thing} he made today" (what he makes goes
on walls and floors, not always by the hearth). And "Knock on a wall stone" -> "Knock on the log you're sitting on, to hear if it's
hollow" (above).

**Tests:** selftest (deck rules: 6-8 replies, follow-ups point at real replies, ≥60 for anyone and ≥4 per kind, no question
card, every condition one the world can say; the whole sitting flow; follow-ups first for regulars; depth only at 3+ days;
callbacks 2+ days old, once each, never over a waiting follow-up; call D; the second question's rules; never the same
question twice the same day; half answers dropped; the record's strict reader incl. the longest title; being known's
notes; every pick has a gesture). apptest: a whole sitting on the home page (a pick, his answer, he asks back, a reply,
his reaction, goodbye, the record parses, the fingerprint and never the secret).

**Release (after the test and the keeper's look):** set `fireside.OPEN = True` and `FIRE_OPEN = true` together, rebase onto
his wake commits, push (sessions 1 + 2 + round 2 go out together).
