---
name: slop-check
description: "The Baseball Analysis test for whether copy, a page, a component or a document reads as machine-written or looks generated (\"AI slop\"), and what to do about it. The concrete tells for words (em dashes, hedging headings, sentences that could be on any product's site, tricolons, \"seamless\", \"empower\", invented claims), for numbers (a statistic nobody can trace, sample data that looks real, a simulation shown as a result), and for layout (rounded-card grids, icon-in-a-tinted-square above a heading above a grey sentence, everything centred, the same hover everywhere, staggered fade-ins, glassmorphism, gradients). Use before shipping any interface copy, any new page or section, any error or empty-state message, any glossary entry, any UI component, README or PR text, and whenever asked to de-slop, review tone, make something sound human, or judge whether a design looks generated."
---

# Does this read as generated?

The product asks people to trust its numbers because they come from data and the working is shown. An interface full of filler sentences, or with one number nobody can trace, spends that trust before the first question is asked. This skill is the checklist.

## Scope: new and changed lines only

A check is run against a diff, and a finding is a line or component the change added or altered. Existing copy and layout the change did not touch are not graded; mention them in one sentence at the end at most, without quoting. The point is that nothing new slips in, not a rolling audit of what is already there. Every front end change gets a `slop-checker` pass before its pull request is ready.

## The one hard rule

**No em dashes anywhere**: interface copy, error messages, READMEs, commit messages, PR descriptions, agent memory. Use a comma, a full stop, a colon or parentheses. (A dash inside a matchup name such as "Dodgers–Padres" is an en dash and is the prototype's own label; that one is fine.)

## Words: the tells

Flag a sentence when it:

- **Could be on any product's site.** "Unlock powerful insights", "Your stats, your way", "Analytics made simple". If the product's name could be swapped for another and nothing would be false, it says nothing. The fix is a specific fact: what you can ask, what you get back, where the number came from.
- **Hedges in a heading.** "Insights you can count on". Headings here say what the thing is, as the prototype's do: "Find the numbers that matter.", "How this answer was calculated", "Simulation unavailable".
- **Runs in threes by reflex.** "Fast, accurate, and easy." One tricolon on a page is fine; a pattern of them is the tell.
- **Uses the vocabulary.** seamless, empower, journey, leverage, elevate, unlock, robust, holistic, cutting-edge, game-changing, delve, dive into, "in today's world", "whether you're ... or ...", "it's important to note". Also stacked exclamation marks and emoji in interface text, and baseball puns standing in for information ("knock it out of the park").
- **Closes with a flourish.** A final sentence that restates the paragraph as inspiration. Cut it; end on the fact.
- **Explains what it is about to do.** "In this section we will..." Delete.
- **Is vague where the user needs a fact.** "Something went wrong" instead of what was unavailable and what to try. "Recent games" instead of "last 20 completed games".
- **Invents.** Accuracy percentages, user counts, speed claims, testimonials, data coverage, partnerships. None has been measured or exists.

What good looks like here: short declarative sentences, the statistic's real name and abbreviation, the filters stated exactly, the screen's own label quoted, "unavailable" said plainly.

## Numbers: the tells

This section matters more here than on most projects.

- **A hard-coded statistic that looks real.** A batting line, a record, a score or a probability typed into a template, a component or a default value. Numbers on screen come from data at run time. Sample content used while building is visibly marked as sample content, and is removed before the feature is called done.
- **A number with no source.** An answer that states a value but offers no way to see the filters and totals behind it, where the design calls for `Calculation details`.
- **A simulation or prediction shown like a result.** Every simulated score, projected record and probability is labelled as what it is, next to the number.
- **A zero that means "we do not know".** `0`, `.000` or a blank where the truth is that the statistic is unavailable.
- **Text, table and chart that disagree**, or that could, because each computes its own value.
- **Precision that is not real.** Six decimals on a rate; a win probability to a tenth of a percent from a model the screen itself calls a demonstration.

## Layout: the tells

- Rounded cards as the page structure, all the same height, all the same padding.
- An icon in a tinted rounded square, above a heading, above one grey sentence, three or four across.
- Everything centred in a vertical stack, section after section.
- The same hover on everything: lift by one pixel, add a shadow.
- Staggered fade-ins running down the page in sequence.
- Glassmorphism, blurred gradient blobs, pulsing orbs, gradient text, bento grids for their own sake.
- A framework's stock colours and components left at their defaults.
- A dashboard of tiles with decorative numbers that are not the user's data.

What fixes it: **being specific and following the prototype.** Real tables with real columns, left-aligned heads over left-aligned content, the states the design actually specifies, different weights for different things. What does not fix it: stripping a page until it is bare. A page can be generic, and a page can be empty, and empty is worse.

## Who decides the words

The prototype's labels are the agreed wording; use them as written. New wording that a user will read is the author's proposal and the team's decision: say in the pull request which strings are new, so a teammate reads them on purpose rather than by accident.

## How to run the check

1. Read the added and changed lines out of the diff, not the rendered page or the whole file, so nothing hides in a component and nothing old gets graded.
2. Grep the added lines for `—` first; it is the fastest fail.
3. For each sentence ask: could this be on another product unchanged? Does it state a fact a user can act on?
4. For each number ask: where does this come from at run time, and does the screen say what kind of number it is?
5. For each new section ask: is this a card grid or a centred stack because that is the content's shape and the prototype's, or because it is the default shape?
6. Report by quoting the offending line, naming the tell, and offering one specific replacement. Do not rewrite a whole page in the review.
7. Pass or fail plainly. "Mostly fine" with no quoted lines is not a review.
