# Test Specification cases

Read from `documentation/Baseball Analysis Test Document.pdf` (Test Specification 1.0, dated November 14, 2026) on 2026-12-02. Twenty-five cases, five at each level. The PDF has each case's full steps; this is the index, with the fixture and the expected values, because those are what a test has to reproduce. The numbers below are test fixtures, not real statistics.

## The shared fixture (MOD-01)

Four batting records, each with 10 at-bats, all dated 2025:

| Team | Date | Pitcher hand | Total bases |
|---|---|---|---|
| Dodgers | April 1 | Left | 7 |
| Dodgers | April 1 | Right | 2 |
| Dodgers | April 4 | Left | 4 |
| Giants | April 1 | Left | 3 |

Dodgers SLG against left-handers, April 1 through April 3, 2025, is 7 / 10 = .700 (the April 4 record is outside the range). Against right-handers over the same dates it is .200. Giants against left-handers is .300. The Dodgers and Giants difference is .400. Most integration, system and acceptance cases reuse this fixture.

## Unit level

| ID | Case | Expected |
|---|---|---|
| UNIT-01 | Calculate slugging percentage: 10 at-bats, 1 single, 1 double, 0 triples, 1 home run | (1 + 2 + 4) / 10 = 0.700 |
| UNIT-02 | Include both date boundaries: range April 1 to 3, 2025 | April 1, 2, 3 included; March 31 and April 4 excluded |
| UNIT-03 | Reject a reversed date range: start April 3, end April 1 | Validation fails and names the date order as the reason |
| UNIT-04 | Hash a password before storage | Output differs from the password; the checker accepts the original and rejects a wrong one |
| UNIT-05 | Handle zero at-bats: 0 total bases, 0 at-bats | Slugging reported as unavailable; no division-by-zero exception |

## Module level

| ID | Case | Expected |
|---|---|---|
| MOD-01 | Apply team, date and pitcher-hand filters together | .700 from the single qualifying record |
| MOD-02 | Return the requested statistical table: Dodgers SLG .700, Giants SLG .300, columns Team and SLG | Those two headers and exactly two data rows with those values |
| MOD-03 | Restrict conversation history by owner: account B asks for account A's conversation id | A receives it; B receives access-denied or not-found with no content |
| MOD-04 | Handle an incomplete simulation matchup: opponent left blank | The module asks for the missing opponent and returns no simulated result |
| MOD-05 | Handle a failed live-data request: the provider test double times out | Reports live data temporarily unavailable, returns no score, no unhandled exception |

## Integration level

| ID | Case | Expected |
|---|---|---|
| INT-01 | Pass analysis filters from chat to the stats query | The query receives Dodgers, SLG, both date endpoints and the left-handed filter; the chat response reports .700 |
| INT-02 | Carry filters into a follow-up: "What about right-handers?" | The second query keeps Dodgers, SLG and the dates, switches the hand, and reports .200 |
| INT-03 | Handle a stats database failure in chat | Reports the statistics unavailable, gives no total, and the application stays running |
| INT-04 | Restore conversation context after a restart | The saved question and answer are restored; the follow-up reuses team, metric and dates and reports .200 |
| INT-05 | Display calculation details from a saved result | The view names the source, Dodgers, April 1 to 3, 2025, left-handed pitchers, and shows 7 total bases / 10 at-bats = .700 |

## System level

| ID | Case | Expected |
|---|---|---|
| SYS-01 | Multiple server requests: 20 signed-in sessions ask a player question and run a game simulation at once | All 20 answered with no errors or timeouts; statistics within 5 seconds, each simulation within 10 |
| SYS-02 | Server down time: the back end is stopped, then restarted | A service-unavailable message and no fabricated results during the outage; saved conversation available after |
| SYS-03 | Ease of use: new conversation, term help, chart and table toggle, calculation view | Every control and view is visible when selected and easy to move to and from |
| SYS-04 | Database integrity: a saved favourite team and a conversation survive sign-out and a fresh browser session | Settings still shows the favourite; History restores the conversation |
| SYS-05 | Search performance: the MOD-01 question through the full system | Returns .700 and displays the complete answer within 10 seconds |

SYS-02, ACC-02 and ACC-04 refer to a staging environment, a staging live-data fixture and a staging simulation dataset. None exists yet.

## Acceptance level

| ID | Case | Expected |
|---|---|---|
| ACC-01 | Account authentication and personalization: register, sign in, save a favourite team, sign in again | The account works and the favourite is still set |
| ACC-02 | Live game information: fixture at Dodgers 3, Giants 2, top of the sixth, then changed to 4 to 2 | The page shows the first score with team and player statistics, then the new score after refresh |
| ACC-03 | Multi-step analysis and comparison: the MOD-01 question, then "How does that compare with the Giants under the same conditions, and what is the difference?" | Dodgers .700, Giants .300, difference .400, same filters for both, calculation shown |
| ACC-04 | Game and season simulation | The game result is identified as a simulation and the season result as a projection; both name the teams and inputs |
| ACC-05 | Analysis visualization and help: ask the MOD-01 question, ask what slugging percentage means, switch table and chart, open calculation details | The explanation is found; table and chart show the same values as the answer; source, filters and calculation are identifiable |
