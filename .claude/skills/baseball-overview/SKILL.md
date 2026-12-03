---
name: baseball-overview
description: "Everything about what Baseball Analysis is, who it is for, what it promises, what a user can do in it (ask baseball statistics questions in plain language, search players and teams, filter by date range and situation, compare, read tables and charts, see how an answer was calculated, run game and season simulations, view live games, reopen past conversations, save preferences), every screen in the site map, and how it differs from StatMuse and Baseball-Reference. Use this whenever somebody asks what Baseball Analysis, Baseball AI Analyst, baseball-genius or Small Ball is or does, needs to explain or describe the product, writes interface copy, a demo script, a presentation, an FAQ or a summary about it, asks what a user can do on a screen, or asks a question about the product rather than about code. Not for how the analysis pipeline works inside (see baseball-analysis-guide) and not for schedule, ownership or decisions (see baseball-project)."
---

# Baseball Analysis, what it is and what it offers

This skill is knowledge, not instructions. Every fact here was read from the documents in `documentation/` on 2026-12-02 (Requirements Specification 1.0, Design Specification 1.0, Feature List, Prototype 1.0, User Manual 1.0, the project pitch). For the full feature list and the screen-by-screen wording, open `references/product-reference.md`. For what each of the 24 use cases must do when it fails, its response-time target and what it leaves open, open `references/use-cases.md`.

**Almost all of this is a plan.** As of 2026-12-02 the code on `main` is a Django skeleton with a database smoke test. When you describe a feature, say whether it is built or designed. `baseball-project` tracks which.

Two rules when writing anything about the product: **no em dashes**, and **never invent a statistic, a user count, a benchmark or a claim**. Sample numbers are labelled illustrative, the way the Prototype labels its own.

## The names

The specifications call the product **Baseball Analysis**. The Design Specification and the pitch also call it **Baseball AI Analyst**. The GitHub repository is `baseball-genius`, the Python package in `pyproject.toml` is `small-ball`, the owner's setup guide is titled "Small Ball", and the shared database is named `nonballknower`. They are all the same project. Use "Baseball Analysis" in anything a user or the instructor reads.

## What it is

A web application where a person types a baseball statistics question in ordinary language and gets an answer computed from real data, with the tables, charts and calculation steps behind it. From the Feature List: "The system will use an AI agent to understand the question, call the required baseball data tools, query the statistical database, and return a conversational answer backed by real data."

The example the team uses everywhere: "How are the Dodgers slugging against left-handed pitchers over their last 20 games compared with the rest of the NL?" The agent finds the Dodgers' last 20 games, queries the Dodgers against left-handers, queries the league against left-handers, compares, and answers. (The numbers shown with this example in the pitch and the Prototype are illustrative.)

## The problem it answers

From the pitch and the Requirements Specification:

- Baseball has a great deal of data, and getting one specific answer out of it is hard.
- Advanced research sites require users to understand their interfaces and statistical filters.
- Complex questions take several searches and manual calculation.
- General-purpose language models can explain baseball but "cannot be trusted to know arbitrary up to date statistical answers."

So: the model interprets the question and writes the explanation, and **every number comes from the database**. That division is the product.

## Who it is for

Baseball fans, fantasy players, journalists, researchers and analysts, at "all levels of baseball knowledge". The interface must work for somebody with no database knowledge and no special commands, in plain English, with labels a newcomer can read. It is a web app so nothing has to be installed. The compatibility requirement names desktop Chrome and Firefox.

## What a user can do

Built in four phases; the phase is where the feature is scheduled, not a claim that it exists.

- **Account** (phase 1): create an account, log in, log out. Accounts are optional in the Feature List's words, and exist so history and preferences can be saved.
- **Search** (phase 1): find and select an MLB player or team before viewing statistics or starting an analysis.
- **Statistical term help** (phase 1): short plain-language explanations of statistics and abbreviations. The initial glossary in the work plan is AVG, OBP, SLG and ERA.
- **Live games** (phase 1): score, inning, game status and available statistics for games in progress, from an external provider, with a clear message when the feed is unavailable or there are no active games.
- **Player, team and league questions** (phase 2): supported batting and pitching statistics for a player, a team, several of either, or a whole league, including league averages, rankings and leaders.
- **Filters** (phase 2): date range, season, month, opponent, pitcher handedness, home and away, and the last N games.
- **Tables** (phase 2 and 3): results organised into labelled rows and columns, sortable by column in either direction without separating a player or team from its values.
- **Chat** (phase 2): a conversational interface for questions and answers.
- **Multi-step analysis and follow-ups** (phase 3): one question answered by several queries and calculations, and follow-up questions that keep the players, teams, statistics and filters already established.
- **Comparisons** (phase 3 and 4): two or more players or teams, or a subject against the league, under the same statistics and conditions.
- **How an answer was calculated** (phase 3): the data sources, filters, calculations and tools used, and for a multi-step analysis the operations in order.
- **Simulations and predictions** (phase 2 to 4): a single game, a full season with a range of outcomes, and a game outcome probability, each one labelled as simulated or predicted and never as a result.
- **History** (phase 3 and 4): saved conversations a logged-in user can reopen and continue with the context restored.
- **Charts** (phase 4): a chart when one shows a comparison or trend more clearly.
- **Preferences** (phase 4): favourite teams and players and display options.

Eight additional features are listed beyond the 26 planned ones (article generation, a news-style page, export, hot and cold streaks, playoff odds, weather, a strike zone heatmap, fantasy points). They are not scheduled into a phase.

## The screens

From the Design Specification's site map and the Prototype. A visitor lands on the **welcome page** with `Log In` and `Create Account`. After signing in they reach the **dashboard**: a left navigation menu, a message box to start a question, a `Start a Conversation` action, a Workspace Tools section of shortcuts, and `Your Scorebook` with favourite teams, players and recent analysis. The navigation has six destinations:

| Destination | What is there |
|---|---|
| Simulations | Single Game, Full Season and Predictions; pick a matchup and a historical data period; `Run Simulation` |
| Live Games | Matchups with score, current inning and status; open a game for team or player statistics; `Refresh Scores` |
| Statistics Organization | Search a player or team; `Player Results`, `Team Results`, `League Leaders`; `Filters`; `Compare players`; `Ask in Chat` |
| Chat Interface | The message box, suggested topics (Player Statistics, Team Statistics, Compare Recent Splits), answers with `Calculation details` and `View Chart` |
| History | Past conversations with titles and dates; reopen and continue |
| Settings | Account (display name, email, `Save Profile`, `Cancel`), Favorites, Display |

The account name and `Log Out` sit near the bottom of the left navigation.

## What the product promises

These come from the non-functional requirements and they are what everybody on the team is protecting:

- Statistics are calculated from data retrieved from supported sources. AI answers rest on those values, not on generated numbers.
- Historical data, live data, predictions and simulations are clearly distinguished from one another.
- The same calculation and filters on the same data give the same result.
- If a requested statistic cannot be verified, the system says the data is not available. When a source is down it shows an error "instead of making up information to replace it."
- A user cannot see another user's data or conversations.
- Targets: player and team statistics within 5 seconds, an ordinary AI answer within 10, tables and charts within 10 seconds of the data arriving, 20 simultaneous users.

## How it differs

The Feature List compares it with StatMuse and Baseball-Reference / Stathead. All three cover player and team statistics, filtering and comparison. Baseball Analysis is the only one of the three the team marks as having **conversation follow-up context** and **multi-step analysis**. StatMuse takes natural-language questions; Baseball-Reference does not. The pitch puts it as "Conversational Baseball Research, Not Just Statistical Search".

## What we do not say

- No accuracy percentage, user count, speed benchmark or coverage claim that has not been measured on the real system.
- No statement that a feature works when it is only designed.
- No description of a simulation or prediction as a forecast to rely on. The Prototype's own screens say injuries and lineup changes are not modelled and label probabilities "a model demonstration rather than verified forecasts".
- No named LLM, live-score provider or web host. None has been chosen in the documents.
