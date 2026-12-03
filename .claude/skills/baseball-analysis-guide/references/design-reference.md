# Design reference: the diagrams

Read from the diagrams in the Design Specification 1.0 (class diagram page 9, site map page 11, entity-relationship diagram page 12, activity diagrams pages 4 to 8) on 2026-12-02. These are images in the PDF, so they are transcribed here. **This is the design as drawn, not code that exists**, and it is a starting point: where it conflicts with a later decision or with how Django works, say so and ask.

## Class diagram

| Class | Fields | Operations |
|---|---|---|
| User | userId: UUID, email, passwordHash | updateProfile(), getHistory(): List of Conversation |
| Conversation | conversationId: UUID, title, queries: List of AnalysisQuery | addQuery(query), getQueries() |
| AnalysisQuery | questionText, filters: Map of String to String | addFilter(name, value), getQuestion() |
| AnalysisResult | answerText, statistics: List of StatisticRecord | getExplanation(), getStatistics() |
| ChatController | currentUser: Optional User, activeConversation: Optional Conversation, aiAgent, simulationService | submitQuestion(text): AnalysisResult, getConversationHistory(), runSimulation(teamIds): AnalysisResult |
| AIAnalysisAgent | modelName, activeStrategy: QueryStrategy | interpretQuestion(text): AnalysisQuery, selectStrategy(query): QueryStrategy, generateAnswer(query): AnalysisResult |
| QueryStrategy (interface) | | execute(query): List of StatisticRecord |
| PlayerStatsStrategy, TeamStatsStrategy | repository: StatisticsRepository | execute(query): List of StatisticRecord |
| SimulationService | repository: StatisticsRepository | simulateGame(teams): AnalysisResult, simulateSeason(teamId): AnalysisResult |
| StatisticsRepository | databaseConnection | getPlayerStats(id), getTeamStats(id), getGameStats(id), each returning List of StatisticRecord |
| StatisticRecord | statName, statValue: Decimal, season, subjectId, subjectType | formatValue(): String |

Relationships: a User owns zero or more Conversations (and a Conversation has zero or one owner). A Conversation contains zero or more AnalysisQueries (composition). An AnalysisQuery produces zero or one AnalysisResult. A ChatController has zero or one active Conversation, uses exactly one AIAnalysisAgent, and requests the SimulationService. The agent selects exactly one QueryStrategy; the two strategies realise the interface. The SimulationService uses the StatisticsRepository, which retrieves StatisticRecords.

Things worth noticing:

- `currentUser` and the conversation's owner are optional, which matches the open question of whether a signed-out user can hold a temporary conversation.
- Only player and team strategies are drawn. League-wide questions, comparisons and multi-step analyses are in the requirements but have no class here.
- A simulation returns the same AnalysisResult type as a statistics answer. The requirement that simulated values stay labelled means the result has to carry its kind; the diagram has no field for it.
- `formatValue()` on StatisticRecord is the design's home for number formatting, which is where one shared formatter belongs.

## Entity-relationship diagram

Every id is drawn as `varchar(8)`.

| Table | Columns |
|---|---|
| user | userID (PK), username varchar(40), email varchar(60), passwordHash varchar(128) |
| conversation | conversationID (PK), userID (FK), title varchar(60), createdAt timestamp |
| analysisQuery | queryID (PK), conversationID (FK), queryText varchar(300), queryType varchar(40) |
| analysisResult | resultID (PK), queryID (FK), answerText varchar(500), createdAt timestamp |
| querySubject | subjectID (PK), queryID (FK), playerID (FK), teamID (FK), leagueID (FK) |
| league | leagueID (PK), name varchar(40), abbreviation varchar(10) |
| team | teamID (PK), leagueID (FK), name varchar(40), abbreviation varchar(10) |
| player | playerID (PK), teamID (FK), fullName varchar(60), position varchar(20) |
| game | gameID (PK), homeTeamID (FK), awayTeamID (FK), gameDate date |
| teamStatistic | teamStatID (PK), teamID (FK), gameID (FK), providerID (FK), statValues json |
| playerStatistic | playerStatID (PK), playerID (FK), gameID (FK), providerID (FK), statValues json |
| dataProvider | providerID (PK), name varchar(40), sourceURL varchar(100) |

Relationships: one user to many conversations; one conversation to many queries; one query to one result; one query to many query subjects, each pointing at a player, a team or a league; one league to many teams; one team to many players; a game has a home team and an away team; team and player statistics are per game and per provider.

## Where the design needs a decision before it is built

Raise these; do not resolve them alone.

- **One diagram, two databases.** The diagram draws application tables and baseball tables together. The decided architecture puts application records in PostgreSQL and baseball statistics in DuckDB. A foreign key cannot cross from one to the other, so `querySubject` in PostgreSQL would hold player, team and league identifiers that refer to DuckDB rows by value.
- **The `user` table against Django's.** The work plan says to use Django auth for signup, login and logout, which brings its own user table and password hashing. The drawn `user` table with a `passwordHash` column is the concept, not a second table to build.
- **Identifier types.** UUID in the class diagram, `varchar(8)` in the entity-relationship diagram, and `BigAutoField` as the project's Django default.
- **Statistics as JSON per game.** `statValues json` per player per game cannot express a pitcher-handedness or other within-game split, which the requirements need. The first work plan item builds player, team, game and **pitch** tables from pitch-by-pitch data, which can. The two have not been reconciled in the documents.
- **Text lengths.** `answerText varchar(500)` and `queryText varchar(300)` are short for an analysis that includes an explanation.
- **What is missing from the diagram:** filters (the class diagram keeps them as a map on the query; the conceptual data table lists Filter as an entity), user preferences and favourites, simulations and their results, the stored calculation details that use case 19 needs, and the kind of value (historical, live, predicted, simulated).
- **A player belongs to one team** in the diagram. Players change teams, and a date-range question depends on which team a player was on at the time.

## Activity diagrams

**1. Account, preferences and conversations.** Log in or sign up, reach the main page, view history, reopen a conversation, manage preferences (save or cancel), invalid login handled, log out.

**2. Data collection and access.** Request data from the external provider. If retrieved: validate and normalise, then store or update the statistical database. If not: "Log retrieval failure and retain available stored data." Then the back end API handles user requests by type:
- Player or team: identify it; if identified, query the statistical database; if not, "Request clarification or report no matching result".
- Term help: identify the term; if recognised, retrieve the definition and prepare an explanation; if not, clarification or no matching result.
- Live game: identify the game and request current data from the provider; if available, process score, inning and game statistics; if not, "Explain unavailable or possibly outdated live data".
The API returns a result or a status, and the interface displays the result or a message.

**3. Conversational AI analysis.** The loop the agent runs:
1. Enter question.
2. Resolve context, subjects, statistics and filters.
3. Clear and supported? If no: explain the issue, and the user clarifies or revises.
4. Plan analysis steps.
5. Next tool? Either **Query** (query baseball data for a player, team or league; apply dates, splits and recent-game limits) or **Calculate** (calculate and validate metrics and comparisons).
6. Valid and sufficient? If no: explain the failure or the missing or invalid data, then recovery: **Retry** (back to the tool step), **Revise** (back to the question) or **Finish**.
7. More steps? If yes, back to step 5.
8. Combine results, display the answer, save context and details.
9. Next action: **Details** (show sources, filters, tools and calculations), **Follow-up** (back to the question with context), or **Finish**.

The Calculate box also names "streak vs. baseline; weather groups; fantasy points", which belong to the unscheduled additional features.

**4. Results exploration and visualization.** Results become tables, charts or comparison matrices depending on the analysis; the user sorts, compares and switches between forms.

**5. Game predictions and simulations.** Three types: a basic game simulation (select two teams), an outcome prediction (select a matchup), a season simulation (select a season and teams). Identify teams, time period and supported conditions. Request valid and clear? If no: ask for clarification or explain the unsupported option. Retrieve team, player and game statistics. Sufficient data? If no: explain the missing or insufficient data and end. Select the appropriate analytical model and run it. If the run fails: report a processing error and offer retry. If it succeeds: aggregate the simulated outcomes and calculate projections, prepare the predicted winner and score or the projected season record, "Attach assumptions, data period and prediction / simulation label", and display the projections and analysis "(not actual results)". The user may then try different conditions.

## Site map

Home Page leads to Account (Log In, Sign Up, Log Out) and to the Dashboard. The Dashboard leads to six areas:

| Area | Parts |
|---|---|
| Simulations | Single Game, Full Season, Predictions |
| Live Games | Scores, Player/Team Statistics |
| Statistics Organization | Filtering, Player/Team Search, Comparison Matrix, Chart Generation, Sortable Tables |
| Chat Interface | Input Prompt, Query Transparency, Context, Term Help, Follow-up |
| History | Saved Conversations |
| Settings | Account Personalization, Favorites, Display Preferences |

Statistics Organization, Chat Interface and History link to one another directly, so a user can move from a table to a question to a past conversation without going back through the dashboard.
