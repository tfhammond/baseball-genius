---
name: frontend-conventions
description: "The front end rules for BatLab, with the reasons: build each screen from the Figma prototype and use its labels word for word; show a statistic exactly as the back end returned it and never compute or round one in the browser; label simulated and predicted values; every waiting screen has a loading state, every list an empty state, every request an error state that keeps the user's question; sorting never separates a row from its values; a table and its chart show the same values; escape user and model text; plain labels a newcomer can read; desktop Chrome and Firefox. Use before writing or reviewing any template, page, component, form, table, chart, navigation, glossary entry, error message or static JavaScript or CSS, and when deciding how a screen should behave in a state the prototype does not show."
---

# Front end conventions

Rules for everything a user sees, each with why it exists. Sources are the Prototype, the User Manual, the Design Specification's site map and the Requirements Specification, read on 2026-12-02, and the code on the `feature/auth-signup-login-logout` branch, read on 2026-12-05.

## Where things stand

**The first front end code is the account pages** (branch `feature/auth-signup-login-logout`; it is on `main` once that pull request merges). It sets the pattern, **chosen in that pull request and pending team confirmation**:

- **Server-rendered Django templates plus small plain scripts**, no framework, no JavaScript library, no build step, no CDN. `templates/base.html` (the frame and sidebar), `templates/welcome.html`, `templates/dashboard.html`, `templates/form_fields.html` (shared field and error markup), the account pages in `accounts/templates/accounts/` (`signup.html`, `login.html`, `logout_confirm.html`), `conversations/templates/conversations/new.html` (the chat draft), and `templates/statistics/organization.html` (the Statistics Organization page, route name `statistics`, in `accounts/urls.py` and `accounts/views.py`). `TEMPLATES["DIRS"]` is `templates/`.
- **Scripts live in `static/js/`, one per page that needs one**, and only that page loads it. The scripts are `draft.js` (keeps the new-conversation draft in this browser, SCRUM-128) and `search.js` (the Statistics Organization search box). They load two ways today, and neither uses `type="module"`: `draft.js` from the page's `head` block with `defer`, and `search.js` with a plain `<script src="{% static ... %}">` at the end of the page's `content` block, so the elements it looks up already exist. `search.js` fetches `/api/search/` by GET once the text has been still for 250 ms; when that debounced search fires, it aborts the previous request if it is still in flight, so a late reply for older text is dropped. It builds every result with `textContent` (no `innerHTML`) and keys a team on `id` plus `franchise_id`, because a team id alone is not unique (`WAS` is two clubs). `draft.js` is described under "Draft storage" below.
- **One plain stylesheet**, `static/css/site.css`, found through `STATICFILES_DIRS`. System fonts only.
- **Colours are CSS variables in `:root`** at the top of `site.css`, sampled from the Prototype renders of H01, H04, H07 and H42 (`--sidebar`, `--gold`, `--page`, `--ink`, `--muted`, `--error` and the rest). Use a variable; do not type a new hex value into a rule. A new colour is a new variable with the figure it was sampled from.
- **The signed-in sidebar** shows `Dashboard`, `Statistics Organization`, `Chat Interface` and `Help`, then the account email and `Log out` (SCRUM-125, on `main` since PR #10). Optional pages are looked up by URL name in `templates/base.html` with `{% url 'name' as var %}`, which gives an empty string instead of an error, so an entry appears only once its name is registered. The Statistics Organization route is named `statistics` (Marc, SCRUM-129), the chat draft `new_conversation` (SCRUM-127), and the glossary `glossary` (Alvin, SCRUM-134). Name your page's URL that and the link appears, with `aria-current="page"` on it while that page is open. Help links to the abbreviation glossary at `/help/`, login required. `Help` is not a prototype label (H07 has no help entry; term help is under Chat Interface, H32), so it stays pending team confirmation. Simulations, Live Games, History and Settings are added the same way when built.
- **Scope rule: a page exists only when its feature is built.** No placeholder pages, no "coming soon" links, no dead navigation entries.

**The New Conversation button and blank chat draft** (SCRUM-126 and SCRUM-127, on `main` since PR #9): the dashboard's `Start a Conversation` button links to `/chat/new/` (`conversations` app, `new_conversation` view, login required, GET only), which renders H28 empty: `What would you like to know?`, "New conversation · No previous context", the analyst prompt and the `Message your analyst` box. Nothing is saved on the server and `Send` is disabled until the conversation agent exists. The sidebar links the page as `Chat Interface` (PR #10). The suggested category chips are still planned.

**Draft storage (SCRUM-128).** `static/js/draft.js` uses the signed-in account's `localStorage` key, `batlab:new-conversation-draft:<user id>`. If someone starts typing before the script loads, it saves that text in preference to the older draft. Typing still works when storage is blocked. Leaving the page clears and locks the visible field. A page restored from the back-forward cache reloads so Django checks the current login before showing a draft.

Logging out leaves the saved text in the browser. Anyone with access to the browser profile can inspect local storage. Clearing the message box removes the key. When `Send` is built, it must remove the key after a successful send.

**The search box's data comes from `GET /api/search/`** (branch `feature/search-endpoint`, 2026-12-07, for SCRUM-130). Its request rules, the `status` values to branch on (`ok`, `unavailable`, `invalid`, `unauthenticated`), the result fields and how to show namesakes are in the "Search API" section of `backend-conventions`. A missing snapshot arrives as HTTP 200 with `status: "unavailable"`, so check `status`, not only the HTTP code, and show its `message` rather than an empty list. Debounce the box (`search.js` waits 250 ms), abort any request still in flight when the next debounced search fires, and add no cache-buster parameter (unknown parameters are a 400); each search takes one of the 4 query workers shared with `/api/stats/`. A POST without a CSRF token gets Django's HTML 403, not JSON; the search box should only ever send GET.

Still do not add a framework, a build step, a JavaScript library or a CSS library on your own; that is a team decision through `frontend-lead` (and `architect` if it is contested). If the team adds npm tooling, the setup guide already says how: record the exact Node version, commit `package-lock.json`, install with `npm ci`. Which library draws charts is not decided.

## The design reference

- **The Figma prototype is the design.** The Prototype document in `documentation/` shows every screen as a numbered figure (H for the screen walk-through, V for the comparison flow, T for the technical boards). A task names the figure it implements.
- **Use the prototype's labels word for word:** `Log In`, `Create Account`, `Start a Conversation`, `New conversation`, `Send`, `Run Simulation`, `Run season simulation`, `Edit matchup`, `Change inputs`, `Change matchup`, `Refresh Scores`, `Player results`, `Team results`, `League leaders`, `Filters`, `Apply filters`, `Compare players`, `Compare teams`, `Change players`, `League benchmark`, `Open analysis`, `Ask in Chat`, `Return to table`, `Close details`, `Back to conversation`, `Cancel`, `Log Out` (the H42 confirm button; the sidebar link is `Log out` in lower case, as in H07 and H42), `Retry`, `Revise Matchup`, `Try Again`. The User Manual and the acceptance tests are written against these words; a reworded button makes both wrong. The screen-by-screen list is in `baseball-overview/references/product-reference.md`.
- **Three labels are not settled, so ask before building them:** the details control (`Show Details` or `Calculation details`), the chart control (`Show chart` or `View Chart`), and the capitalisation of `Save profile`. Whichever is chosen is used on every screen.
- **The numbers in the prototype are illustrative.** Never copy one into a template, a fixture shown to users or a placeholder that could be mistaken for data.
- A screen or state the prototype does not show is a design question for `frontend-lead`, not a place to improvise.

## Numbers

The product's promise is that its numbers can be trusted and traced. On the front end that means:

- **Display what you were given.** The browser does not compute a statistic, combine two, or re-round one. If a value needs a different precision, the back end sends it that way. One definition of every number, in one place.
- **Baseball formatting is part of correctness.** Rate statistics such as AVG, OBP and SLG are shown to three decimals without a leading zero (`.437`), the way the documents write them. Format in one shared helper, not per component.
- **"Unavailable" is a state, not a zero.** When the back end says a statistic is unavailable, show the unavailable message. Do not show `0`, `.000`, `NaN`, a dash that looks like data, or an empty cell with no explanation.
- **Say what kind of number it is.** A simulated score, a projected record and a prediction probability carry a visible label wherever they appear, including in a table cell, a chart title and a history entry. A live score shows that it is live and, when the feed says so, that it may be out of date.
- **A table and its chart are the same data.** Both render from the one result object, so they cannot disagree (acceptance test ACC-05 checks this).
- **Sorting moves whole rows.** A player or team never comes apart from its values. Sort in either direction on any supported column. From use case 11: selecting the same heading again toggles ascending and descending; the active column and direction are visibly marked; numbers sort as numbers, not as text; ties fall back to a fixed second key (the specification's example is alphabetical name) so the order is the same every time; the sort stays in effect as the user keeps working with the table; a column that cannot be sorted says so and leaves the current order alone; and if a sort needs the server and the request fails, the existing table stays on screen with an error.
- **A failed table or chart never takes the answer with it.** If the table cannot load, the analysis stays available; if the chart cannot be drawn, the table and the text stay (use cases 13 and 21).
- **Chart form follows the data:** a line chart for change over time, a bar chart to compare players or teams, with clear labels. The team splits screen in the Prototype uses a horizontal bar per team.
- **The calculation details view shows the real working** sent with the result: source, filters, totals, formula. It is not a description written in the template.

## States every screen needs

The requirements say a failed request, missing statistics or unavailable data must never crash the application or be papered over. Build these with the screen, not afterwards:

- **Loading.** Anything that waits shows that it is working. The chat and the simulation show named stages, as the prototype does ("Interpreting teams and conditions", "Retrieving matching statistics", "Calculating the comparison").
- **Empty.** A search with no matches, a history with no conversations, Live Games with "No active games".
- **Error.** An understandable sentence and a way forward (`Retry`, `Try Again`, revise). Never a stack trace, a raw status code or a blank area.
- **Unavailable data.** The user's question stays on screen so they can revise it rather than retype it.
- **Validation.** Form errors appear next to the field, in plain words. A failed login does not say which of the email and password was wrong.
- **Clarification.** When the system asks which player or period was meant, it offers a suggested option to select as well as the chance to retype (Prototype H34).
- **Saving that fails changes nothing.** If a profile or preference save fails, the screen keeps showing the previous values with an error; it does not show the unsaved ones as if they were stored.
- **Simulations show their terms.** A result carries its label, the data period it used and its assumptions and limits on the same screen, and a long run shows it is working within 3 seconds with a way to cancel.
- **After login, go back.** A user sent to log in from a restricted page returns to that page afterwards.

## Safety

- **Escape everything a user or the model wrote** before it reaches the page: questions, display names, conversation titles, answer text, table cells, chart labels. Django templates escape by default; do not switch it off with `safe` or `mark_safe` for convenience, and in JavaScript set text with `textContent`, not `innerHTML`.
- **State-changing requests carry the CSRF token.** Do not exempt a view to make a fetch work.
- **Access control is the server's job.** Hiding a link does not protect a page. Do not put anything in the page, the URL or browser storage that the user should not see.
- **No secrets in the browser:** no provider keys, no connection details.
- The new-conversation draft is kept in the browser for the initial demo (work plan): `localStorage`, keyed by the user's id, text only, set with `.value` and never as HTML. Anything else persisted in the browser is a decision for `frontend-lead`.

## Words and readability

- The interface is for "all levels of baseball knowledge". Labels are plain; an abbreviation is explained by the help glossary or beside its first use.
- No commands or syntax. A user types a sentence.
- Error and empty-state text says what happened and what to do, specifically.
- No em dashes. No invented claims. Run the `slop-check` skill on your own diff, and get a `slop-checker` pass before the pull request is ready.

## Compatibility and layout

- Desktop Chrome and Firefox are the browsers the requirements name. Check both when layout or JavaScript behaviour is new.
- The left navigation is the application's frame. The design has Simulations, Live Games, Statistics Organization, Chat Interface, History, Settings, with the account name and `Log out` near the bottom. Built so far (`templates/base.html`): `Dashboard`, then `Statistics Organization`, `Chat Interface` and `Help` once their pages exist (see "Where things stand"), then the account email and a `Log out` link to the H42 confirmation page, whose button is `Log Out`. Add a destination when its feature is built, and only with `frontend-lead`.
- Tables need to stay readable at a laptop width; let a wide table scroll inside its own container rather than widening the page.

## Performance

A result should be on screen within the requirement's targets (statistics in 5 seconds, tables and charts within 10 seconds of the data, sorting a displayed table in 2, calculation details and a saved preference in 3; the full list is at the end of `baseball-overview/references/use-cases.md`). On the front end that means: do not block rendering on something optional, do not refetch what you already have, and render a large table without freezing the page.

## Ownership

The work plan names a person in charge of each screen. Change somebody else's screen by talking to them, not by editing it. Shared pieces (the navigation, the base layout, the number formatter) have one owner each.
