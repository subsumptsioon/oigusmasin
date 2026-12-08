# TODO — Repository Audit (2026-11-20)

**What this repo does:**
Õigusmasin is a static Estonian-language website with five legal calculators and reference tools: summing numbers in pasted text (`index.html`), combining sentence durations (`karistuste-liitmine.html`), searching the banned narcotics lists I–VI (`narkonimekirjad.html`), calculating early-release dates (`ennetahtaegne-vabastamine.html`), and computing age from a personal ID code or birth date (`isikukood.html`). A daily GitHub Actions job runs `scrape.py` to pull the latest narcotics PDF from Riigi Teataja (Estonia's official law gazette) into `data.json`, and a custom release script (`tools/release.mjs`) strips all comments into a clean `release` branch served by GitHub Pages.

**Assumed load:**
A static site running entirely in each visitor's browser (dozens of legal professionals at a time, zero shared server state), plus one daily background scraper job in GitHub Actions and local/CI Node.js verification scripts.

---

## Must fix

1. [x] **Nightly data update fails to push to `release` (or would overwrite it with `dev`)** (`.github/workflows/update-data.yml:L145-151`)
   - **What this is:** A daily background job that scrapes the government narcotics list, commits `data.json` to `dev`, and pushes the update to the live `release` branch.
   - **Problem:** It checks out `dev`, commits `data.json`, and runs `git push origin HEAD:release`. Because `release` has a separate commit history containing only comment-stripped site files, git rejects the push as a non-fast-forward error (and if forced, it would overwrite the clean `release` branch with the full `dev` repository).
   - **Fix:** Check out `origin/release` into a temporary git worktree (a second folder linked to the repository), copy the new `data.json` into it, commit, and push `HEAD:release`.
   - **If we skip it:** Whenever the narcotics list changes, the nightly job crashes at line 151 and the live site keeps serving the old list.

2. [ ] **Scraper hardcodes an old act ID in the PDF download URL** (`scrape.py:L123-128`)
   - **What this is:** `find_lisa1_url()` asks the Riigi Teataja API for the newest version of the narcotics decree and builds the download URL for the "Lisa 1" PDF attachment.
   - **Problem:** Although `_resolve_current_blob_url()` fetches the current 12-digit revision ID dynamically, line 126 still hardcodes `/aktilisa/1110/8202/6010/{fail_nimi}` from revision `111082026010`. When a new revision is published under a new ID, its PDF lives under a new path, so this URL either fails with HTTP 404 or downloads the old PDF while stamping the new effective date.
   - **Fix:** Return the 12-digit `kehtiv` ID from `_resolve_current_blob_url()` and build the path from its three 4-digit parts: `f"/aktilisa/{kehtiv[:4]}/{kehtiv[4:8]}/{kehtiv[8:]}/{fail_nimi}"`.
   - **If we skip it:** Future law changes will either break the daily scraper or show the new law's effective date above an outdated list of substances.

3. [ ] **Excluding one repeated number in Rehkendaja excludes its neighbor on the next edit** (`index.html:L205-222`)
   - **What this is:** When you edit text in Rehkendaja, `update()` keeps your excluded numbers by matching their text and checking if their character position moved by at most 10 characters.
   - **Problem:** `idxs.some((pIdx) => Math.abs(pIdx - m.index) <= 10)` does not consume `pIdx` once it matches. If the text has `"10 € ja 10 €"` (8 characters apart) and you exclude only the first `10 €`, typing anywhere in the text box matches both `10 €` items against position 0 and excludes both.
   - **Fix:** Consume each matched index so one exclusion can only match one number: `const k = idxs.findIndex((pIdx) => Math.abs(pIdx - m.index) <= 10); if (k !== -1) { idxs.splice(k, 1); excluded.add(i); }`.
   - **If we skip it:** Editing text that has two identical amounts near each other silently drops the second amount from the legal total.

4. [ ] **Clicking or selecting text in the Rehkendaja input box accidentally excludes numbers** (`index.html:L137-147`)
   - **What this is:** A click listener on the main `<textarea id="input-text">` that toggles exclusion when a user clicks on a detected number.
   - **Problem:** It runs on every mouse click in the editable text box, even when the user drags to select text or clicks inside `"100 €"` just to place the cursor and fix a typo. In browsers that fall back to `document.caretRangeFromPoint`, `cp.startOffset` on a `<textarea>` is always `1` (its DOM child index inside `.input-wrap`), so clicking anywhere toggles a match at character 1.
   - **Fix:** Ignore clicks when text is selected (`if (inputEl.selectionStart !== inputEl.selectionEnd) return;`) and require a modifier key (such as Alt-click) inside the textarea, since clicking items in the results list on the right already toggles exclusion cleanly.
   - **If we skip it:** Users who click a number in the text box to edit or copy it accidentally cross it out of the sum.

5. [ ] **Rehkendaja subtitle says it ignores minus signs while the code subtracts them** (`index.html:L30-33`)
   - **What this is:** The user-facing rule description under the main heading on `index.html`.
   - **Problem:** The subtitle says `"Tuvastab ja liidab tekstis leiduvad arvud (ei arvesta miinusmärke)"` ("does not count minus signs"), but `rehkendaja-core.js` parses `-50 €` as `-50` and subtracts it from the total.
   - **Fix:** Remove `(ei arvesta miinusmärke)` from `index.html:L31-32` or state that negative numbers are subtracted.
   - **If we skip it:** A user who trusts the page header will expect `-50 €` to be added as `+50 €` or skipped, while the calculator subtracts it.

6. [ ] **Leap-day birthdays show a nonexistent date (`29.02`) in non-leap years** (`isikukood.html:L538-550`)
   - **What this is:** The next-birthday display and day countdown on the personal ID and age calculator page.
   - **Problem:** For a person born on `29.02.2020` checked on `01.01.2026`, `new Date(2026, 1, 29)` rolls over to March 1 for the day count, while `{ y: ny, m: born.m, d: born.d }` formats the date as `29.02.2026` — a date that does not exist in 2026. At the same time, `calcAge()` clamps the anniversary to `28.02.2026`, so the age and the birthday countdown disagree.
   - **Fix:** Clamp the birthday day to the target month's length (`const d = Math.min(born.d, new Date(ny, born.m, 0).getDate())`) and use `{ y: ny, m: born.m, d }` for both `thisBD`/`bd` and the displayed date.
   - **If we skip it:** Anyone born on February 29 sees an impossible date like `29.02.2026` and a day count that contradicts the age calculation.

7. [ ] **Invalid reference date turns the input red but still displays the old date's age** (`isikukood.html:L337-356`)
   - **What this is:** The input handler for the reference date (`#ref-input`, "Arvutuskuupäev") on `isikukood.html`.
   - **Problem:** When a user types an invalid or incomplete date like `"31.02.2020"`, the `else` branch adds the red `.is-error` border but leaves `state.ref` holding the previous valid date and calls `render()`. If `state.ref` was today, `render()` hides the date note and shows today's age right next to the user's `"31.02.2020"` input.
   - **Fix:** Set `state.ref = null` in the `else` branch and have `render()` call `clearResults()` when `!state.ref`, matching how `#dob-input` handles invalid dates.
   - **If we skip it:** A user who mistypes the calculation date can read or copy an age calculated for a completely different date.

8. [ ] **JS comment stripper misreads function blocks as objects and crashes on regexes in template strings** (`tools/js-strip.mjs:L148-168, L248-263`)
   - **What this is:** The custom JavaScript tokenizer that strips comments from all scripts when building the live `release` branch.
   - **Problem:** First, line 250 (`braces.push(prev.kind === "value")`) treats `{` after `)` as an object literal instead of a block, so after `function f() {}` or `catch (e) {}` a regex like `/https?:\/\//.test(u)` is misread as division followed by a `//` comment and deleted. Second, `readTemplate`'s `${...}` loop (lines 151–164) does not skip regex literals, so `` `${/}/.test(x)}` `` closes the `${...}` early at the `}` inside the regex and throws `unterminated regex`.
   - **Fix:** Call `readRegex` inside `readTemplate`'s `${...}` loop, and for `{` push `true` only when an expression can start (`!prevAllowsDivision(prev)`).
   - **If we skip it:** A regex containing `}` inside a template string or a regex statement after a block will break the release build or silently delete code on `release`.

9. [ ] **WCAG contrast checker ignores transparency on the focus ring token** (`tools/contrast-audit.mjs:L200-209`)
   - **What this is:** The accessibility audit script that checks whether focus rings have at least 3:1 contrast against every surface color.
   - **Problem:** For `--ring` (`0 0 0 2px rgba(250, 169, 104, 0.15)`), `resolve()` returns `{ rgb: [250, 169, 104], alpha: 0.15 }`, but line 204 measures `contrast(ring.rgb, hexToRgb(tokens[bg]))` without blending `ring.alpha` over the background. It reports `10.67:1 PASS` (as if 100% opaque) even though at 15% opacity the shadow is only `1.25:1`, and even `rgba(250, 169, 104, 0)` (completely invisible) passes CI.
   - **Fix:** Composite translucent ring tokens over the background first (`const fg = composite(ring, hexToRgb(tokens[bg]))`) before calling `contrast(fg, hexToRgb(tokens[bg]))`.
   - **If we skip it:** The test meant to catch a dim or invisible focus ring passes even if `--ring` has zero opacity.

10. [ ] **CSS linter erases the entire `@media print` block before checking for hardcoded colors** (`tools/check-css.mjs:L73-75, L163-167`)
    - **What this is:** `stripRootBlocks()` in `tools/check-css.mjs` removes `:root { ... }` palette blocks before checking that no other rule uses raw `#hex` or `rgb()` colors.
    - **Problem:** The regex `/:root\s*\{[\s\S]*?\n\}/g` waits for a closing `}` at column 0 (`\n\}`). Because `:root` inside `@media print` (`noir.css:L1656-1680`) is indented by two spaces (`\n  }`), the regex skips line 1680 and matches all the way to the end of `@media print` at line 1777, erasing every print rule from the raw-color check.
    - **Fix:** Match the first closing brace regardless of indentation: `css.replace(/:root\s*\{[^}]*\}/g, (m) => m.replace(/[^\n]/g, " "))`.
    - **If we skip it:** Hardcoded hex or `rgb()` colors added anywhere inside `@media print` pass CI without a warning.

---

## Should fix

11. [ ] **Quadratic $O(n^2)$ freeze on long number sequences in Euro and Gram modes** (`rehkendaja-core.js:L23-38`)
    - **What this is:** The regular expressions `EURO_RE` and `G_RE` that detect euro and gram amounts in pasted text.
    - **Problem:** On a long run of digits and commas/spaces without a unit (such as `"1" + ",9".repeat(16000)` or a pasted spreadsheet column), `EURO_RE` scans to the end, backtracks digit by digit twice (once for `\s*€` and once for `\s*(?<word>eur...)`), and repeats that full scan from every comma or space because `NOT_AFTER_WORD` (`(?<![\p{L}\p{N}])`) is true right after `,`, `.`, or space. A 64 KB numeric paste freezes the browser tab for ~5.7 seconds (`rehkendaja-test.html:L684-689`).
    - **Fix:** Merge the two suffix branches in `EURO_RE` into `(?<num>${NUM_SRC})\s*(?:€|(?<word>eur|euro|eurot)\b)` and make `NUM_SRC` atomic via lookahead (`(?=(?<num>${NUM_SRC}))\k<num>`) so failed matches do not backtrack digit-by-digit.
    - **If we skip it:** Pasting a large number table or CSV column without units freezes the page for several seconds on every edit.

12. [ ] **Search auto-expands collapsed narcotics lists without updating `aria-expanded`** (`narkonimekirjad.html:L494-499`)
    - **What this is:** When a user types a search query in `narkonimekirjad.html`, `runSearch()` automatically opens any collapsed list section that has matching rows.
    - **Problem:** Line 496 runs `section.classList.remove("hidden", "collapsed")` directly instead of calling `expandSection(list)`, leaving `aria-expanded="false"` on the `.list-header` button of a section that is now visibly open.
    - **Fix:** Call `expandSection(list)` when un-collapsing a section in `runSearch()`.
    - **If we skip it:** Screen readers tell assistive-tech users that an open search-result section is collapsed.

13. [ ] **DOM regression tests do not run in pull-request CI, and `scrape.py` has no tests** (`.github/workflows/test.yml:L17-44`, `tools/js-strip.test.mjs:L67-70`)
    - **What this is:** The GitHub Actions test workflow (`test.yml`) and unit tests for the repository's scripts.
    - **Problem:** `test.yml` does not run `tools/dom-tests.mjs` (even though `cut-release.yml` already installs Chromium in CI via `browser-actions/setup-chromium@v1`), leaving 4 of the 5 pages untested on pushes and PRs. In addition, `scrape.py` has no tests, and `tools/js-strip.test.mjs:L68-69` claims to test regexes after `}` but puts `const re =` after `}` so `/` is only tested after `=`.
    - **Fix:** Add `browser-actions/setup-chromium@v1` and `node tools/dom-tests.mjs` to `test.yml`, replace `const re = /x/` with `/x/.test(a)` after `}` in `js-strip.test.mjs:L68-69`, and add a small test for `scrape.py`.
    - **If we skip it:** Broken page logic on 4 of the 5 pages or broken scraper logic merges to `dev` with all green CI checks.

14. [ ] **Duplicate comment-removal functions in `js-strip.mjs` and `strip-comments.mjs`** (`tools/js-strip.mjs:L63-100`, `tools/strip-comments.mjs:L61-96`)
    - **What this is:** `consumeComment` in `tools/js-strip.mjs` and `dropComment` in `tools/strip-comments.mjs` both remove a comment span and swallow trailing blank lines.
    - **Problem:** They are 35 lines of duplicate code, and `tools/strip-comments.mjs` already imports from `./js-strip.mjs`.
    - **Fix:** Export `dropComment` from `tools/js-strip.mjs` and reuse it in `tools/strip-comments.mjs`, deleting the second copy (-35 lines).
    - **If we skip it:** Any change to comment blank-line stripping must be edited in two files.

15. [ ] **JSON normalization and change detection are duplicated between `scrape.py` and `update-data.yml`** (`scrape.py:L344-356, L406`, `.github/workflows/update-data.yml:L36-44, L72-89`)
    - **What this is:** Both `scrape.py` and `update-data.yml` strip `meta.generated` to check whether `data.json` changed, and both format `data.json`.
    - **Problem:** `scrape.py` writes unescaped UTF-8 (`ensure_ascii=False`) with unsorted keys, and then `update-data.yml` re-dumps `data.json` with `sort_keys=True` and Python's default `ensure_ascii=True` (turning every Estonian letter into `\u00fc` escapes) and runs a second copy of `strip_generated`.
    - **Fix:** Write `json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True) + "\n"` in `scrape.py`, delete the `Normalize JSON` step and `strip_generated` from `update-data.yml`, and check `git diff --quiet data.json` (-28 lines).
    - **If we skip it:** Running `python3 scrape.py` locally formats `data.json` differently from CI, and `data.json` stays bloated with `\uXXXX` escapes.

16. [ ] **Dead `.header-chrome` CSS, unused variables, and stale selectors in `css-snapshot.mjs`** (`noir.css:L492-512`, `rehkendaja-test.html:L16, L191`, `rehkendaja-core.js:L151-155`, `index.html:L117, L327`, `karistuste-liitmine.html:L123`, `tools/css-snapshot.mjs:L79, L111-112, L129, L171`)
    - **What this is:** Leftover CSS rules, variables, and snapshot selectors from earlier refactors that no active code uses.
    - **Problem:** `.header-chrome` (21 lines in `noir.css`) styles an empty `0px` `<div class="header-chrome"></div>` in `rehkendaja-test.html:L16`; `inputWrap` (`index.html:L117`), `UNIT_TOKEN` (`rehkendaja-test.html:L191`), `unitShort()` (`rehkendaja-core.js:L151`, called only by one test), the no-op `.replace(/ (?=[\u20acg])/g, "\u00A0")` (`index.html:L327`), unused return fields `{ ay, am, ad, by, bm, bd }` (`karistuste-liitmine.html:L123`), and four nonexistent class selectors in `css-snapshot.mjs` (`.copy-btn`, `.unit-btn`, `.operator`, `.ref-today-btn`) do nothing.
    - **Fix:** Delete `.header-chrome` from `noir.css`, `rehkendaja-test.html`, and `css-snapshot.mjs`, remove the unused variables/helpers, and replace `.copy-btn` / `.ref-today-btn` in `css-snapshot.mjs` with `#copy-btn` / `#ref-today-btn` (-45 lines).
    - **If we skip it:** `css-snapshot.mjs` silently skips buttons whose classes were replaced with IDs, so style regressions on those controls go unmeasured.

---

## Nice to have

17. [ ] **Duplicate month-clamping and day-count helpers across two pages** (`ennetahtaegne-vabastamine.html:L108-131`, `isikukood.html:L186-192, L218-222`)
    - **What this is:** Both `ennetahtaegne-vabastamine.html` (`addCalendarDuration`, `daysBetween`) and `isikukood.html` (`addMonthsClamped`, `totalDays`) implement month-end clamped date addition and daylight-saving-safe day counting.
    - **Problem:** The same calendar arithmetic is maintained in two separate inline scripts.
    - **Fix:** Move one shared `addCalendarDuration` / `daysBetween` pair into `nav.js` (which every page already loads) and call it from both pages (-15 lines).
    - **If we skip it:** Any future calendar calculation tweak must be kept in sync across two files.

18. [ ] **Redundant unit alternatives in `G_RE` and duplicate branch in `activeRe()`** (`rehkendaja-core.js:L34-37, L52-53`)
    - **What this is:** The gram regex `G_RE` and mode selector `activeRe()` in `rehkendaja-core.js`.
    - **Problem:** `G_RE` repeats `gramm(?:i|ides)?|grammi|gramm|gram` twice even though `gramm(?:i|ides)?` already matches `gramm` and `grammi`, and `activeRe()` has `else if (mode === "n") re = N_RE; else re = N_RE;`.
    - **Fix:** Shorten the unit pattern to `gram(?:m(?:i|ides)?)?` and collapse the two `N_RE` branches in `activeRe()` into `else re = N_RE;` (-2 lines).
    - **If we skip it:** Nothing breaks, just redundant regex branches.

19. [ ] **Six copy-pasted HTML table sections in `narkonimekirjad.html`** (`narkonimekirjad.html:L110-343`)
    - **What this is:** The six collapsible table sections (`#section1` through `#section6`) for narcotics lists I–VI.
    - **Problem:** Around 230 lines of HTML repeat the same `<div class="list-section">...<table>...</table></div>` markup six times even though `renderData(d)` already loops `1..6` over `d.lists`.
    - **Fix:** Render the six `.list-section` blocks in a `1..6` loop in JS, cutting ~180 lines of repeated HTML.
    - **If we skip it:** Any change to section headers or table structure must be hand-edited in six places.

20. [ ] **Three browser tools ignore `--root` despite `NOTES.md` stating every tool supports it** (`tools/smoke-test.mjs:L12-22`, `tools/css-snapshot.mjs:L31-42`, `tools/page-eval.mjs:L18-35`)
    - **What this is:** Command-line root directory handling in `smoke-test.mjs`, `css-snapshot.mjs`, and `page-eval.mjs`.
    - **Problem:** `NOTES.md:L97` says `"Every tool takes --root <dir>"`, and `dom-tests.mjs` calls `setRoot(resolveRoot())`, but the other three browser tools never call `setRoot(resolveRoot())` and always run against the unstripped `dev` root.
    - **Fix:** Import `resolveRoot` from `./root.mjs` and call `setRoot(resolveRoot())` before `launch()` in all three scripts.
    - **If we skip it:** Running `node tools/smoke-test.mjs --root <release-dir>` silently tests the wrong directory.

---

**Verdict:** Well-structured, zero-dependency static codebase, but fix **1** (`update-data.yml` broken push to `release`) and **2** (`scrape.py` hardcoded PDF path) before the next narcotics list update, and fix **3–7** so user-facing calculations in Rehkendaja and Isikukood cannot silently miscalculate.

**Lean:** -305 lines, -0 dependencies possible.

**Not checked:** Could not run `npm run dom`, `npm run smoke`, or `npm run snapshot` locally because no Chromium binary is installed in this environment (all five Node-only `npm run verify` suites ran and passed); did not audit the middle ~1,800 substance rows of `data.json` or the parked `origin/feat/metadata-analyser` branch.
