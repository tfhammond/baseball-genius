# Product reference

Read from the documents in `documentation/` on 2026-12-02. Source is named for each section. Numbers in the worked examples are the documents' own illustrative values.

## The 26 planned features (Feature List)

26 features, 2,370 difficulty points. The course minimum is 2,000 (5 members at 400 each). Difficulty scale: 130 is about 4 weeks, 100 about 3, 80 about 2.5, 60 about 2, 30 about 1 week, 20 about 6 hours, 10 about 3 hours.

**Phase 1, Foundation and Setup (540 points).** Deliverable: a working web application with baseball data loaded into the database, login and signup, player and team search, statistical help, and a basic live game data display connected to an external data source.

| # | Feature | Points |
|---|---|---|
| 1 | Data Scraping / API Reads: collect baseball statistics from available APIs or datasets and prepare the data | 100 |
| 2 | Statistical Database: store player, team, game and statistical information | 130 |
| 3 | Backend / API Setup: the back end and API routes connecting the front end, database and future AI tools | 80 |
| 4 | Login / Signup: an optional account so account-based features can be saved | 60 |
| 5 | Player / Team Search and Selection | 80 |
| 6 | Statistical Term Help / Help Bar | 30 |
| 7 | Live Game Data Display: score, inning, player statistics and other live data from an external API | 60 |

**Phase 2, Statistical Query Core (610 points).** Deliverable: users can ask for player or team statistics, apply date and situation filters, view generated and sortable tables, and run a basic single-game simulation.

| # | Feature | Points |
|---|---|---|
| 8 | Player Statistics Queries, including supported batting and pitching statistics | 100 |
| 9 | Team Statistics Queries | 100 |
| 10 | Date-Range and Situational Filtering: date range, season, opponent, handedness, home/away, recent games | 130 |
| 11 | Game Simulation: one game from historical player and team statistics | 80 |
| 12 | Chat Interface | 60 |
| 13 | Automatic Statistical Tables | 80 |
| 14 | Sortable Statistical Tables | 60 |

**Phase 3, AI Analysis and Conversation (620 points).** Deliverable: the AI can call baseball query tools, complete multi-step analyses, answer follow-up questions, save conversation history, explain numerical results, and generate a game outcome prediction.

| # | Feature | Points |
|---|---|---|
| 15 | AI Tool Integration: numerical answers based on retrieved baseball data | 130 |
| 16 | Multi-Step Agent Queries | 130 |
| 17 | Follow-Up Question Support | 100 |
| 18 | Conversation History | 60 |
| 19 | AI Query Transparency / Explanation | 100 |
| 20 | Game Outcome Predictions | 100 |

**Phase 4, Advanced Analysis, Visualization and Performance (600 points).** Deliverable: users can compare players and teams, view charts, use saved preferences, receive validated answers with acceptable query performance, and run a season simulation that produces projected records or standings.

| # | Feature | Points |
|---|---|---|
| 21 | Response Accuracy / Query Validation | 130 |
| 22 | Player / Team Comparison View | 100 |
| 23 | Automatic Charts | 80 |
| 24 | Personalization / Preferences | 60 |
| 25 | Query Performance Optimization | 130 |
| 26 | Season Simulation | 100 |

**Additional features, not scheduled (690 points; planned total 3,060).** 27 Data Based Article Creation (80), 28 Newspaper-like Page with Articles from Other People (100), 29 Export Data Results to CSV or PDF (60), 30 Hot/Cold Streak Detection (60), 31 Playoff Odds and Predictions (130), 32 Weather Based Performance Review (100), 33 Strike Zone Heatmap (80), 34 Fantasy Points Calculator (80).

## The 24 use cases (Requirements Specification)

| # | Use case | Phase |
|---|---|---|
| 1 | Create User Account | 1 |
| 2 | Log In to Account | 1 |
| 3 | Start a New Conversation | 1 |
| 4 | Ask for Statistical Term Help | 1 |
| 5 | Ask About Live Game Information | 1 |
| 6 | Ask a Player Statistics Question | 2 |
| 7 | Ask a Team Statistics Question | 2 |
| 8 | Ask a League-Wide Statistics Question | 2 |
| 9 | Ask a Date-Range Statistics Question | 2 |
| 10 | Ask a Situational/Split Statistics Question | 2 |
| 11 | Sort Statistical Results | 2 |
| 12 | Ask a Recent-Performance Question | 2 |
| 13 | View Analysis Results as a Statistical Table | 3 |
| 14 | Request a Basic Game Simulation | 3 |
| 15 | Ask a Multi-Step Analysis Question | 3 |
| 16 | Ask a Follow-Up Question | 3 |
| 17 | Request a Player Comparison | 3 |
| 18 | Request a Team Comparison | 3 |
| 19 | View How an Answer Was Calculated | 3 |
| 20 | Continue a Previous Conversation | 4 |
| 21 | Visualize Analysis Results as a Chart | 4 |
| 22 | Request an Advanced Game or Season Simulation | 4 |
| 23 | Manage User Preferences | 4 |
| 24 | Ask a League Comparison Question | 4 |

Phases here follow the Requirements Specification's functional requirements. The Feature List and the Requirements Specification do not place every item in the same phase (a single-game simulation is Feature 11 in phase 2 and functional requirement 13 in phase 3; conversation history is Feature 18 in phase 3 and functional requirement 19 in phase 4). When it matters, quote both and ask the team which governs. Each use case's failure branches, response-time target, governing rule and open issues are in `use-cases.md` beside this file; the full step tables are in the Requirements Specification, pages 10 to 54.

## Functional requirements, in the specification's words

Phase 1: (1) User Registration and Login, "The system checks submitted information and informs users when registration or login cannot be completed." (2) New Conversations, "Each new conversation begins without context from previous conversations." (3) Statistical Term Help. (4) Live Game Information, "retrieves information from an external baseball data service and indicates when information is unavailable or may be outdated."

Phase 2: (5) Player Statistics Questions. (6) Team Statistics Questions. (7) League-Wide Statistics Questions, "supported league averages, rankings, and statistical leaders." (8) Date-Range Filtering, "a date range, season, month, or other supported period". (9) Situational and Split Filtering, "opponent, pitcher handedness, or home and away games". (10) Recent-Performance Analysis, "over a specified number of recent games". (11) Statistical Table Sorting, "Sorting preserves the association between each player or team and its statistical values."

Phase 3: (12) Statistical Tables. (13) Basic Game Simulation, "identifying it as a simulation rather than an actual game result." (14) Multi-Step Analysis. (15) Follow-Up Questions. (16) Player Comparisons, "equivalent statistics under consistent analysis conditions". (17) Team Comparisons. (18) Answer Calculation Details, "the data sources, filters, calculations, and statistical tools used to produce an answer."

Phase 4: (19) Previous Conversations. (20) Analysis Charts. (21) Advanced Game and Season Simulations, "identifies them as predicted or simulated outcomes." (22) User Preferences. (23) League Comparisons.

## Screens and their wording (Prototype and User Manual)

Use these labels word for word when building a screen. Figure numbers are the Prototype's.

- **Welcome (H01, H04):** `Log In`, `Create Account`. On a failed login the manual's wording is that the email or password does not match, with `Try Again`.
- **Dashboard (H07):** left navigation with Simulations, Live Games, Statistics Organization, Chat Interface, History, Settings; a message box; `Start a Conversation`; Workspace Tools; `Your Scorebook`.
- **Simulations (H08 to H14):** choose Single Game, Full Season or Predictions; enter the matchup and the historical data period; `Run Simulation`. A progress screen shows stages (retrieving team statistics, checking available inputs, generating a simulated outcome) with a cancel option. The result is identified as a simulated outcome and states that injuries and lineup changes are not modelled; `Edit matchup`. Full season: `Run season simulation`, a projected record with a lower and an upper scenario in a table, `Change inputs`. Predictions: probabilities for both teams with a cutoff date, `Change matchup`, labelled "a model demonstration rather than verified forecasts". Failure: "Simulation unavailable" when there is not enough pitching data, with `Retry` and `Revise Matchup`.
- **Live Games (H15 to H17):** "Around the league", matchups with score, inning and status, a button to open a game (for example `Open Dodgers–Padres` in the manual), team or player statistics inside a game, `Refresh Scores`. States for "Live feed temporarily unavailable" and "No active games".
- **Statistics Organization (H18 to H27):** "Find the numbers that matter." A search field, then `Player results`, `Team results`, `League leaders`. A player page (H19) shows a batting table with `Filters`, `Compare players`, `Ask in Chat`. A team table (H20) offers `Filters`, `Compare teams`, `League leaders`.
  - **Filter statistics (H21):** a date range, a recent-game limit and conditions (pitcher hand, opponent, venue); `Apply filters`, `Cancel`.
  - **Team batting splits (H22 to H24):** the filtered table, sorted by SLG descending by default; a sort control (`SLG ascending`); `Show chart` turns it into a horizontal bar chart, one bar per team; `Return to table`.
  - **Compare players (H25):** two players under equivalent conditions, with at-bats, total bases and SLG; `Compare teams`, `League benchmark`, `Change players`.
  - **Team comparison (H26):** two teams under equivalent conditions with the difference stated; `Open analysis`, `League benchmark`.
  - **Against the league (H27):** a player beside the league aggregate, showing the total bases and at-bats behind both. The screen explains that league SLG is calculated from aggregate total bases and at-bats "rather than averaging individual player SLG values".
- **Chat Interface (H28 to H35, V01 to V08a):** "What would you like to know?", `Send`, with suggested categories (recent splits, SLG explanations, player statistics, team statistics, league statistics). While working it shows stages: "Interpreting teams and conditions", "Retrieving matching statistics", "Calculating the comparison". An answer shows the value with the totals it came from, offers the details control and a chart, a way to learn about the statistic, a suggested follow-up, and `New conversation`.
  - **Understanding SLG (H32):** the term explanation: what it measures, the formula, how singles, doubles, triples and home runs count as one to four total bases, a worked example; `Back to conversation`.
  - **How this answer was calculated (H33, V04):** the steps (select each team's last 20 completed games through the cutoff, keep the relevant batting events, divide total bases by at-bats) and a table of the totals; `Close details`.
  - **Which player did you mean? (H34):** when the player or period is ambiguous the chat asks before answering, offering a suggested option to select or the chance to revise.
  - **The requested data is unavailable (H35, V08):** explains why a verified response cannot be produced, keeps the original question, offers retry or revise. **Zero matching at-bats (V08a):** SLG is undefined; retry or revise.
- **History (H36 to H38):** "Pick up where you left off." A list of past conversations; selecting one restores the question and the analysis in the chat (H37). Empty state: "No saved conversations yet", with `New conversation`. Error state: "Conversation could not be loaded", with retry or `New conversation`.
- **Settings (H39 to H42):** "Make it your workspace." Tabs Account (display name, email, `Save profile`, cancel), Favorites ("Favorite teams and players": add or remove, save or cancel) and Display. Display preferences are `APPEARANCE` (the theme), `TABLE DENSITY` (size and spacing of tables in chat responses) and `DEFAULT RESULTS` (whether a result opens as a table or a chart). Log out asks "Log out of your account?" and confirms that saved conversations will be in history on return.

**Labels the documents do not agree on.** The details control is `Show Details` in the horizontal prototype (H29, H30) and in use case 19, and `Calculation details` in the vertical prototype (V03); the use case says its name is not final. The chart control is `Show chart` (H22) and `View Chart` (V03). `Save profile` in the Prototype is `Save Profile` in the User Manual. Ask `frontend-lead` which to use before building one, and use the same word everywhere.

## Site map (Design Specification)

Home Page, then Account (Log In, Sign Up, Log Out) and the Dashboard. Under the Dashboard: Simulations (Single Game, Full Season, Predictions); Live Games (Scores, Player/Team Statistics); Statistics Organization (Filtering, Player/Team Search, Comparison Matrix, Chart Generation, Sortable Tables); Chat Interface (Input Prompt, Query Transparency, Context, Term Help, Follow-up); History (Saved Conversations); Settings (Account Personalization, Favorites, Display Preferences). Statistics Organization, Chat Interface and History link to each other directly.

The Figma file is linked from the Developer Guide. Access is requested from its owner.

## Stakeholders (Requirements Specification)

Developers (the five team members), Data Providers (the external sources of statistics, whose access rules the application must follow), Investors (who review progress against schedule and scope), End Users (who ask the questions and give feedback).
