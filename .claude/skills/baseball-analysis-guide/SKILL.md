---
name: baseball-analysis-guide
description: "How Baseball Analysis is meant to turn a question into an answer, end to end: the data flow from pybaseballstats through the importer into DuckDB, the statistical query tools, the AI agent that plans and calls them, the calculation and validation step, the response with its table, chart and calculation details, follow-up context, and what happens when data is missing. Also the planned classes (ChatController, AIAnalysisAgent, the player and team query strategies, SimulationService), the entity model, simulations and predictions, live game data, the accuracy rules, and the Test Specification's cases. Use when planning, building, testing or reviewing anything in the question-to-answer path, when asked how a statistic, filter, comparison, follow-up or simulation should behave, what the agent may and may not do, what should happen on missing data or a zero denominator, or which test case covers a behaviour. Not for what a user sees on a screen (see baseball-overview) and not for coding rules (see backend-conventions)."
---

# From a question to an answer

This skill is knowledge. Facts were read on 2026-12-02 from the Design Specification, the Prototype's technical boards (T01 to T04), the Requirements Specification, the Test Specification and the two setup guides in `documentation/`. It describes the design. **None of the pipeline exists in code yet**; the first piece is in the initial work plan (see `baseball-project`). The full test case list is in `references/test-cases.md`. The class diagram, the entity-relationship diagram, the activity diagrams and the site map are transcribed in `references/design-reference.md`, with the places the design needs a decision before it can be built.

## The five parts

From the Developer Guide's component diagram:

| Part | What it does |
|---|---|
| Web application (front end) | The user's interface: submit questions, view answers, interact with results |
| Back end / AI agent | Processes requests. The agent interprets the question, decides what analysis is needed, and calls tools |
| Statistical query engine | Processes statistical requests, retrieves the data, calculates the statistics |
| Baseball statistics database | Stores the player, team and game data the analysis needs |
| External LLM API | Helps the agent understand natural-language questions and write conversational responses |

Two stores, with separate jobs (Prototype T02, setup guides): **DuckDB** for the analytical queries over historical baseball data; **PostgreSQL** for application records, conversations and analysis metadata.

## The data flow

`pybaseballstats → database → statistical query tools` (teammate setup guide).

1. **Before any question is asked**, baseball data from external sources is "validated, normalized, and stored for later retrieval" (T02). The importer is a separate command that uses `pybaseballstats` and writes to the historical statistics database. The first work plan item loads one short date range of Statcast pitch-by-pitch data into DuckDB and builds player, team, game and pitch tables.
2. **The importer never runs inside the web app.** "Keep the importer out of web app startup and conversation handlers." (owner setup guide)
3. **The dataset travels as a snapshot.** A DuckDB file with a SHA-256 checksum, placed under `data/local/`, opened read-only. The app's tools "query the prepared data". A new snapshot is published when the historical dataset changes.
4. **Coverage is finite and known.** "If a question falls outside the loaded coverage, report the missing data in the conversation and handle any dataset refresh through the importer." A question never triggers a load.

## What happens to one question

The worked example in the Prototype compares Dodgers and Padres slugging against left-handed pitching over each team's last 20 completed games through a cutoff date.

1. **Request (T01).** The JavaScript interface sends the question and the available conversation context to the Django back end. The ChatController passes it to the AIAnalysisAgent.
2. **Interpret.** The agent uses the LLM to identify the subjects (teams or players), the statistic, the date cutoff and the filtering conditions. If something needed is ambiguous, it asks for clarification rather than guessing (Design Specification, activity diagram 3).
3. **Plan.** It decides the steps. A multi-step question is several tool calls: find each team's last 20 completed games, query each team against left-handers within those games, compare.
4. **Retrieve (T02).** The query engine selects the qualifying games, filters the batting events inside them, and returns the **totals**: total bases and at-bats for each team. Player questions and team questions use different retrieval strategies behind one interface (the Strategy pattern in the class diagram).
5. **Validate and calculate (T03).** The system checks that the required values are present and that at-bats are greater than zero, then computes SLG as total bases divided by at-bats, then the difference. "If the required data is missing or there are zero matching at-bats, the system displays the corresponding unavailable-data message instead of a numerical result."
6. **Construct the result.** One set of values feeds everything: "the same results are used in the written response, table, chart, and calculation details." The text, the table and the chart can never disagree because they are not computed separately.
7. **Deliver and save (T04).** The result goes back through Django to the interface. The conversation record associates the question with its result so the analysis can be continued and the calculation details can be shown later.
8. **Follow up.** "Now against right-handed pitching" keeps the teams, the statistic, the cutoff date and the game windows; only the pitcher-hand filter changes, so new totals are retrieved and new values calculated.
9. **Recover.** If a request cannot be completed, the original question is preserved and the user can retry or revise it.

## The rules that make an answer trustworthy

These are requirements, most of them under "Accuracy" in the Requirements Specification, and they decide design arguments.

- **The model does not produce numbers.** Statistics are calculated from data retrieved from supported sources, and "AI answers should be based on the received values rather than random numbers." The model's job is to read the question and to phrase the explanation around values it was handed.
- **Rates come from totals.** Retrieve the counts, then divide. Never average two rates.
- **A zero denominator is "unavailable".** Not zero, not an exception (Test Specification UNIT-05).
- **Date ranges include both endpoints** (UNIT-02). A range whose end precedes its start is rejected with the date order named as the reason (UNIT-03).
- **All filters apply together.** Team, date and pitcher hand in one query return only records matching all three (MOD-01).
- **Comparisons use equivalent conditions.** The same statistic, the same filters, the same window definition for every subject compared.
- **Identical inputs give identical results.** Same calculation, same filters, same data, same answer.
- **Four kinds of number never blur:** historical, live, predicted, simulated. Each is labelled as what it is.
- **Unverifiable means unavailable.** If a statistic cannot be verified, say the data is not available. If a source is down, show an error "instead of making up information to replace it."
- **Show the working.** The data sources, filters, calculations and tools behind an answer are viewable, and for a multi-step analysis, the operations in order. A simple lookup shows the data and filters; a calculated statistic also shows the formula. The details explain the data and the arithmetic "without exposing unnecessary internal system information", and when part of the working is unavailable they show the rest and say which part is missing.
- **Ask, do not guess.** When the player, team, statistic, period or split is ambiguous or missing, the system asks before answering (the Prototype's example is a name shared by more than one player). An unsupported statistic or split is named as unsupported.
- **An aggregate is computed from aggregate totals.** A league figure is league total bases over league at-bats, never the average of individual rates. The Prototype says so on the league benchmark screen.
- **One date range for the whole answer.** "The selected date range must be applied consistently to all statistics used in the answer."
- **Partial is not complete.** If a step of a multi-step analysis cannot be done, the answer says the analysis could not be fully completed. An incomplete simulation is never shown as a finished projection.

## The agent's loop

From activity diagram 3 in the Design Specification:

1. Resolve context, subjects, statistics and filters.
2. Clear and supported? If not, explain the issue and let the user clarify or revise.
3. Plan the analysis steps.
4. Pick the next tool: **query** baseball data (player, team or league, with dates, splits and recent-game limits) or **calculate** and validate metrics and comparisons.
5. Valid and sufficient? If not, explain the failure or the missing data and offer recovery: retry the step, revise the question, or finish.
6. More steps? Back to 4.
7. Combine the results, display the answer, save the context and the details.
8. The user then opens the details, asks a follow-up (back to 1 with context), or finishes.

Validation sits inside the loop, after every tool call, not once at the end.

## The planned classes and data

From the Design Specification. Names are the design's; nothing is implemented.

- **ChatController** manages the request and hands it to the agent.
- **AIAnalysisAgent** works out what information is needed and calls tools.
- **Query strategies** for player questions and team questions, behind one interface, so a new kind of question does not change the overall process.
- **SimulationService** handles game and season simulations.
- Conversations, questions and results are linked classes.

Entities and relationships (conceptual data table): a User owns Conversations and has User Preferences. A Conversation contains Analysis Queries and Analysis Results. An Analysis Query applies Filters, references a Player, Team or League, and produces an Analysis Result. A Player belongs to a Team and has Player Statistics. A Team belongs to a League, has Team Statistics and participates in Games. A Game has Game Statistics and identifies its home and away teams. A Data Provider supplies the statistics, so a value's source can be identified. An Analysis Result can be displayed as a Statistical Table or a Chart. A Simulation uses player, team and game statistics and produces a Simulation Result.

## Simulations and predictions

The user picks teams or a season and a historical data period. The system retrieves the player and team statistics and runs an analytical model. A single-game simulation gives one possible outcome; a season simulation runs the game logic across a season and gives a projected record with a range; a prediction gives a probability for each side and, per the site map, leans on more recent data. Every one is labelled as simulated or predicted. If there is not enough data (the documents' example is missing pitching data), the system says so and offers retry or a different matchup. A request with a missing opponent is asked for the opponent and returns no simulated result (MOD-04). The Prototype's result screen states that injuries and lineup changes are not modelled. The model itself is not specified in the documents.

Use case 22 and activity diagram 5 add what every result must carry: the **data period**, the **assumptions**, the **limitations** and the **prediction or simulation label**, attached before display. The system "must not present projected outcomes as guaranteed results." An unsupported simulation type or condition is explained along with the supported alternatives. A run that fails or exceeds its processing limit shows an error and a retry. An advanced simulation acknowledges the request and shows that it is working within 3 seconds; how long each type may take in total is open.

## Live game data

Score, inning, status and available statistics come from an external provider at request time. The system "indicates when information is unavailable or may be outdated". A failed live request shows an unavailable state with a way to refresh; it does not show stale values as current and does not crash (MOD-05). No provider has been chosen.

When the importer's own request to a provider fails, activity diagram 2 says to log the failure and keep the stored data that is already there. A failed refresh never empties or half-replaces the dataset.

## What is not decided in the documents

The LLM provider and model; the tool-calling interface; the live-score provider; the simulation model; which batting and pitching statistics are "supported"; how many seasons the dataset covers; whether the front end talks to Django through JSON endpoints, server-rendered templates or both. When a task depends on one of these, it is a question for the team, not something to assume.
