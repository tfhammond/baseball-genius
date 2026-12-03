# The 24 use cases, in working detail

Read in full from the Requirements Specification 1.0 (pages 10 to 54) on 2026-12-02. For each: what triggers it, what must happen when it goes wrong, its response-time target, the rule the specification attaches to it, and what the specification itself lists as an open issue. The full step tables are in the PDF. "Open" items are undecided by the document's own account; do not settle one by assumption.

## Phase 1 (due end of week 4)

**UC 1, Create User Account.** Trigger: the user selects Sign Up. The system checks the submitted information, checks whether the account already exists, hashes the password and stores the account, then confirms.
- Missing or invalid fields: show the errors and allow correction.
- Account already exists: ask the user to use another email or log in.
- Database or server failure: create no account at all, show an error, allow retry.
- Variation: the user is sent to the login screen after registering.
- Target: 5 seconds. Priority high.
- Open: the required registration fields, the password policy, email verification.

**UC 2, Log In to Account.** Trigger: the user selects Log In, or tries to reach a restricted account feature. The user enters email and password; the system validates and creates a session.
- Missing information: prompt for the required fields.
- Credentials do not match: show an error and allow retry.
- Account store unavailable: show an error "without giving actual access".
- Variation: after logging in, the user is returned to the restricted page they came from.
- Target: 3 seconds. Priority high.
- Open: session duration, account recovery, rate limiting.

**UC 3, Start a New Conversation.** Trigger: the user selects New Conversation. The system creates a conversation with no previous context, stores it if the user is logged in, and shows it ready for a question.
- Creation fails: show an error and keep the user in the current conversation.
- Cannot be saved: show an error and allow retry.
- Variation: an unauthenticated user starts a temporary conversation that is not saved.
- Rule: "A new conversation must not inherit context from a previous conversation."
- Target: 3 seconds. Priority high.
- Open: whether unauthenticated conversations are supported at all, and whether empty conversations are saved.

**UC 4, Ask for Statistical Term Help.** Trigger: the user asks what a statistic, abbreviation or term means, or how it is calculated.
- Term not identified: ask the user to clarify.
- Information not retrievable: say it is unavailable.
- Term has several meanings: explain the one that fits the question, or ask.
- Rule: explanations understandable at different levels of baseball knowledge.
- Priority medium.
- Open: which terms are supported, and whether explanations include formulas or examples.

**UC 5, Ask About Live Game Information.** Trigger: a question about a game in progress (score, inning or status, available statistics).
- Game not identified: ask for more information.
- Live information unavailable: say so.
- The data service fails: show an error and allow retry.
- Rule: "clearly indicate when live information is unavailable or may not be current."
- Priority medium.
- Open: availability and update frequency of live data.

## Phase 2 (due end of week 8)

**UC 6, Ask a Player Statistics Question.**
- Player unclear: ask which player. Statistic unclear: ask.
- Statistic not supported: say the analysis cannot be performed.
- Data unavailable: say the question cannot be answered with the available data.
- Variations: a player identified by full name or another supported identifier; one statistic or several; a calculated statistic derived from available data.
- Rule: "base numerical answers on retrieved baseball data rather than relying on the AI model to generate statistical values from memory."
- Target: 5 seconds. Priority high.
- Open: the full set of supported player statistics; handling players with identical or ambiguous names.

**UC 7, Ask a Team Statistics Question.** Batting, pitching, a date range, an opponent or situation.
- Team or statistic unclear: ask.
- Statistics unavailable: say so.
- Retrieved data insufficient: "explains the limitation instead of providing an unsupported answer."
- Rule: based on retrieved data, "calculations should be reproducible."
- Priority high.
- Open: supported team statistics, database coverage, query complexity.

**UC 8, Ask a League-Wide Statistics Question.** All players, several teams, a league average, ranking or leader. Example in the document: "Which players have the highest batting average in the league this season?"
- Question unclear: ask for more.
- Data not available: say the statistics cannot be retrieved.
- Source unavailable: an error "instead of providing unsupported information."
- A calculation cannot be completed: say the analysis failed.
- Rule: "The same filters and statistical definitions should be used when comparing multiple players or teams."
- Target: 10 seconds. Priority high.
- Open: how much league-wide data to show in one response.

**UC 9, Ask a Date-Range Statistics Question.** Exact start and end dates, or a season, month or other supported period.
- Subject unclear: ask.
- Range unclear or invalid: ask for a valid period.
- No data for the period: say so. Source unavailable: error.
- Rule: "The selected date range must be applied consistently to all statistics used in the answer."
- Target: 10 seconds. Priority high.
- Open: supported date formats; how incomplete ranges are handled.

**UC 10, Ask a Situational/Split Statistics Question.** Opponent, left- or right-handed pitchers, home or away, another supported split.
- Split not identified: ask.
- Data unavailable: say so.
- Not enough data: explain the limitation.
- Rule: retrieved data and calculations, "rather than unsupported AI-generated statistics."
- Priority high.
- Open: which splits are supported; how complex split queries are handled.

**UC 11, Sort Statistical Results.** Trigger: the user selects a column heading, a sort control or a column-reordering control. The system finds the column's data type and default direction, reorders the rows, and shows which column and direction are active. The sort stays in effect across later interactions in the browser.
- Unsortable column: explain, and keep the current sort.
- A server re-query fails: show an error and keep the existing table.
- Ties: a secondary default tie-breaker (the document's example is alphabetical player name).
- Variations: selecting the same heading toggles ascending and descending; columns may be reordered by drag-and-drop or a settings control; the preferred sort may be saved with the user's view preferences.
- Rule: "Sorting must preserve row-to-value associations and numeric order."
- Target: 2 seconds. Priority medium.
- Open: whether column reordering and multi-column sort are supported.

**UC 12, Ask a Recent-Performance Question.** A specified number of recent games; the query tools determine which games those are.
- Player or team missing or not found: no response can be determined.
- Variation: a table or chart with the summary.
- Priority high.

## Phase 3 (due end of week 12)

**UC 13, View Analysis Results as a Statistical Table.** Trigger: the system decides a table fits, or the user selects the table option.
- Data not retrievable: say the table cannot be created.
- Results not suited to a table: use another supported format.
- The table fails to load: show an error and keep the original analysis available.
- Rule: simple labels, and the correct relationship between each player, team and statistic. Basic query-result tables arrive in phase 2 to support sorting; phase 3 extends tables to multi-step analyses and comparisons.
- Target: 10 seconds after the data is retrieved. Priority high.
- Open: the maximum rows and columns shown at once.

**UC 14, Request a Basic Game Simulation.** Two teams, current or historical. The system checks enough data exists before running.
- A team not identified: ask.
- Required statistics missing: say the simulation cannot be completed.
- The simulation fails: error, allow retry.
- Result may include the predicted winner, score or basic game statistics, with a short summary.
- Rule: "clearly be shown as a prediction and not as an actual game result."
- Target: 10 seconds. Priority medium.
- Open: the simulation method and which statistics weigh most.

**UC 15, Ask a Multi-Step Analysis Question.** The system works out the queries and calculations needed, executes them, combines the results.
- Request not understood: ask.
- Data for a step unavailable: say the analysis "cannot be fully completed with the available data."
- An operation fails: say the analysis could not be completed.
- Rule: "clearly separate the individual statistical steps while presenting one combined final analysis."
- Target: 10 seconds. Priority high.
- Open: the maximum number of operations in one analysis; how partial results are handled.

**UC 16, Ask a Follow-Up Question.** The system recognises the question depends on earlier context, retrieves that context, decides what new queries are needed, runs them, validates, and combines with the earlier analysis.
- Still unclear after consulting context: ask before continuing.
- Context irrelevant or incomplete: ask for what is missing.
- Target: follow-up interpretation in 1 to 2 seconds. Priority high.
- Open: which context is captured and considered.

**UC 17, Request a Player Comparison; UC 18, Request a Team Comparison.** Two or more subjects, equivalent statistics, equivalent conditions, shown as text, table or chart.
- A subject's data missing or not found: no response can be determined.
- Target: 1 to 2 seconds. Priority high.
- Open: when a table or a chart is the better form.

**UC 19, View How an Answer Was Calculated.** Trigger: the user selects the details button on an answer (the specification calls it Show Details and says the name is not final). The system shows the data sources, filters, calculations and tools.
- Details cannot be retrieved: an error saying they are unavailable.
- Some information unavailable: show what there is and say which part is missing.
- A simple lookup shows the retrieved data and filters; a calculated statistic also shows the formula; a multi-step analysis shows every query, filter and calculation.
- Rule: explain the data and calculations "without exposing unnecessary internal system information."
- Target: 3 seconds. Priority high.
- Open: the level of detail, and the final design and name of the control.

## Phase 4 (due end of week 16)

**UC 20, Continue a Previous Conversation.** A logged-in user picks a conversation from history; the system loads the messages and restores context and state.
- Cannot load: the user must start a new conversation.
- Target: 1 to 2 seconds. Priority high.

**UC 21, Visualize Analysis Results as a Chart.** Trigger: the user selects a chart option or asks for a visual.
- Results cannot reasonably be charted: keep the original results and say so.
- Requested chart type unsupported: use another supported format or show an error.
- Chart generation fails: the original results remain available.
- Variations: a line chart for change over time, a bar chart to compare players or teams; the chart may sit beside the table.
- Rule: clear labels, and "must represent the same values shown in the statistical results."
- Target: 10 seconds after the data is retrieved. Priority medium.
- Open: supported chart types, and whether users can choose the type.

**UC 22, Request an Advanced Game or Season Simulation.** A prediction, a repeated simulation of one game, or a season for a team or supported group. The system checks the data and the requested conditions fit the supported model, runs it, and summarises the outcomes with the data period, assumptions and limitations.
- Subjects or conditions unclear: ask.
- Type or condition unsupported: explain the limit and name supported alternatives.
- Data missing or insufficient: explain why it cannot be completed.
- Fails or exceeds its processing limit: an error and a retry, "without presenting an incomplete result as a completed projection."
- Rule: "Results must be labeled as predictions or simulations. The system must disclose relevant assumptions and data limitations and must not present projected outcomes as guaranteed results."
- Target: acknowledge and show that it is processing within 3 seconds. Priority medium.
- Open: methods, supported inputs, number of runs, how uncertainty is shown, maximum time per simulation type.

**UC 23, Manage User Preferences.** Favourite teams, favourite players, display settings.
- Cannot load: error, allow retry.
- Unsupported or invalid selection: ask the user to revise.
- Saving fails: keep the previous preferences and show an error.
- Rule: "Preferences must be associated only with the authenticated user's account." Updated preferences appear when the user signs in again.
- Target: 3 seconds. Priority medium.
- Open: which display preferences exist; limits on favourites.

**UC 24, Ask a League Comparison Question.** One or more players, teams or groups against league-wide performance, with a league benchmark under equivalent conditions.
- Subject missing or not found: no response can be determined.
- Target: 1 to 2 seconds. Priority high.
- Open: when a table or a chart is the better form.

## Response-time targets in one place

| Interaction | Target |
|---|---|
| Sort a displayed table | 2 seconds |
| Follow-up interpretation; comparisons; reopening a conversation | 1 to 2 seconds |
| Log in; new conversation; calculation details; save preferences; acknowledge an advanced simulation | 3 seconds |
| Create an account; a player statistics answer | 5 seconds |
| League-wide and date-range answers; multi-step analysis; basic simulation; table or chart after the data arrives | 10 seconds |

The 1 to 2 second targets for comparisons sit oddly beside 5 and 10 seconds for the single-subject questions they are built from. Treat that as a point to raise with the team, not as a settled budget.
