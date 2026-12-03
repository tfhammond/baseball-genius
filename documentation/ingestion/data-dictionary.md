# Baseball database data dictionary

This reference describes the published DuckDB snapshot `c02c7ff7f0304793bccd28e3268dd8e1`. It covers 46 relations and 1,175 column entries, including columns exposed by views. Each entry gives the meaning of one row, the row count in this snapshot, and the stored type and meaning of every column.

| Schema | Contents | Tables and views |
| --- | --- | ---: |
| [core](#core) | Games, people and identities | 16 |
| [stats](#stats) | Box scores and season totals | 10 |
| [events](#events) | Ordered plays | 1 |
| [tracking](#tracking) | Pitch tracking | 4 |
| [metrics](#metrics) | Metric definitions | 2 |
| [meta](#meta) | Provenance and coverage | 13 |

## Reading the fields

- Join game observations on Retrosheet `gid` or MLB `game_pk`. Cross between them through `core.game_source_ids`. Add the team for a team-game, the play number for an ordered play, or the plate-appearance and pitch numbers for a tracked action.
- Retrosheet, Lahman and MLB use different player IDs. Use the `core` mapping views and the provider name. Text IDs, including numeric-looking MLB IDs, retain their catalog types.
- A SQL `NULL` can indicate unavailable data or an inapplicable field. Retained CSV text can also contain provider markers such as `?`. Many numeric observations and flags are stored as `VARCHAR`. Check the documented type and missing-value codes before doing arithmetic.
- A stint is a period with a team or at a position. PA means plate appearance, AB means official at-bat, and RBI means run batted in. Pitching and defensive outs convert to innings at three outs per inning.
- Defensive positions 1 through 9 correspond, in order, to the pitcher, catcher, first base, second base, third base, shortstop, left field, center field and right field. Position 10 denotes the designated hitter in starting lineups.

Row and column meanings follow the local [importer](../../ingestion/database/ingest.py), [schema](../../ingestion/database/schema.sql), [derived relations](../../ingestion/database/views.sql) and [validation checks](../../ingestion/database/checks.py). The source conventions are documented by [Retrosheet for game and box records](https://www.retrosheet.org/downloads/csvcontents.html), [Retrosheet for plays](https://www.retrosheet.org/downloads/plays.html), [Lahman](https://cdalzell.github.io/Lahman/reference/index.html), the [Chadwick Register](https://github.com/chadwickbureau/register), and Baseball Savant for [tracking fields](https://baseballsavant.mlb.com/csv-docs) and [swing miss distance](https://baseballsavant.mlb.com/leaderboard/bat-tracking/swing-timing-miss-distance). See the [coverage report](coverage.md) for the seasons and dates represented.

## How one game appears at different levels

On March 18, 2025, the Dodgers beat the Cubs 4–1. In `core.games`, that is one row with `gid = 'CHN202503180'`. In `core.team_games`, that same ID selects two rows, one for `LAN` and one for `CHN`. The first play in `events.plays` has that ID and `pn = 1`. To find the first pitch in `tracking.pitches`, use the MLB ID from `core.game_source_ids`. Its key is `game_pk = '778563'`, `at_bat_number = 1`, `pitch_number = 1`, and its pitch type is `FF` (four-seam fastball).

## core

Games, people and identities.

[chadwick](#corechadwick) · [completions](#corecompletions) · [game_source_ids](#coregame_source_ids) · [games](#coregames) · [mlb_player_source_ids](#coremlb_player_source_ids) · [pa_source_links](#corepa_source_links) · [people](#corepeople) · [player_game_participation](#coreplayer_game_participation) · [player_source_ids](#coreplayer_source_ids) · [players](#coreplayers) · [rosters](#corerosters) · [schedule](#coreschedule) · [team_games](#coreteam_games) · [team_seasons](#coreteam_seasons) · [team_source_ids](#coreteam_source_ids) · [teams](#coreteams)

### `core.chadwick`

One person identity in a shard of the Chadwick register, identified by key_uuid. Activity years can be incomplete.

Table · 527,990 rows · 41 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `key_person` | `VARCHAR` | Short eight-digit Chadwick hexadecimal key. Its uniqueness applies within a release. |
| `key_uuid` | `VARCHAR` | Full Chadwick UUID for the person identity. |
| `key_mlbam` | `VARCHAR` | Person identifier in MLB Advanced Media. |
| `key_retro` | `VARCHAR` | Person identifier in Retrosheet. |
| `key_bbref` | `VARCHAR` | Person identifier in Baseball-Reference major leagues. |
| `key_bbref_minors` | `VARCHAR` | Person identifier in Baseball-Reference minor leagues. |
| `key_fangraphs` | `VARCHAR` | Person identifier in FanGraphs. |
| `key_npb` | `VARCHAR` | Person identifier in Nippon Professional Baseball. |
| `key_sr_nfl` | `VARCHAR` | Person identifier in Pro Football Reference. |
| `key_sr_nba` | `VARCHAR` | Person identifier in Basketball Reference. |
| `key_sr_nhl` | `VARCHAR` | Person identifier in Hockey Reference. |
| `key_wikidata` | `VARCHAR` | Person identifier in Wikidata. |
| `name_last` | `VARCHAR` | Family name used by the register. |
| `name_first` | `VARCHAR` | Usual first name. |
| `name_given` | `VARCHAR` | Full given names. |
| `name_suffix` | `VARCHAR` | Generational or other name suffix. |
| `name_matrilineal` | `VARCHAR` | Maternal family name where recorded separately. |
| `name_nick` | `VARCHAR` | Nickname recorded by Chadwick. |
| `birth_year` | `VARCHAR` | Year of birth where known. |
| `birth_month` | `VARCHAR` | Month of birth where known. |
| `birth_day` | `VARCHAR` | Day of birth where known. |
| `death_year` | `VARCHAR` | Year of death where known. |
| `death_month` | `VARCHAR` | Month of death where known. |
| `death_day` | `VARCHAR` | Day of death where known. |
| `pro_played_first` | `VARCHAR` | Earliest year in which the register records that the person played in professional baseball. |
| `pro_played_last` | `VARCHAR` | Latest year in which the register records that the person played in professional baseball. |
| `mlb_played_first` | `VARCHAR` | Earliest year in which the register records that the person played in Major League Baseball. |
| `mlb_played_last` | `VARCHAR` | Latest year in which the register records that the person played in Major League Baseball. |
| `col_played_first` | `VARCHAR` | Earliest year in which the register records that the person played in intercollegiate baseball. |
| `col_played_last` | `VARCHAR` | Latest year in which the register records that the person played in intercollegiate baseball. |
| `pro_managed_first` | `VARCHAR` | Earliest year in which the register records that the person managed in professional baseball. |
| `pro_managed_last` | `VARCHAR` | Latest year in which the register records that the person managed in professional baseball. |
| `mlb_managed_first` | `VARCHAR` | Earliest year in which the register records that the person managed in Major League Baseball. |
| `mlb_managed_last` | `VARCHAR` | Latest year in which the register records that the person managed in Major League Baseball. |
| `col_managed_first` | `VARCHAR` | Earliest year in which the register records that the person managed in intercollegiate baseball. |
| `col_managed_last` | `VARCHAR` | Latest year in which the register records that the person managed in intercollegiate baseball. |
| `pro_umpired_first` | `VARCHAR` | Earliest year in which the register records that the person umpired in professional baseball. |
| `pro_umpired_last` | `VARCHAR` | Latest year in which the register records that the person umpired in professional baseball. |
| `mlb_umpired_first` | `VARCHAR` | Earliest year in which the register records that the person umpired in Major League Baseball. |
| `mlb_umpired_last` | `VARCHAR` | Latest year in which the register records that the person umpired in Major League Baseball. |

### `core.completions`

One MLB game with a verified final feed. Its two timestamps bound when the game became final.

Table · 374 rows · 5 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `game_pk` | `VARCHAR` | MLB game identifier. Use core.game_source_ids to find its verified Retrosheet match. |
| `last_play_end` | `TIMESTAMP WITH TIME ZONE` | End of the last completed play. |
| `final_by` | `TIMESTAMP WITH TIME ZONE` | Time by which a retained MLB observation established final status. |
| `finality_basis` | `VARCHAR` | `mlb_timecode` for an archived MLB query or `receipt_observation` for final status at retrieval. |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |

### `core.game_source_ids`

One verified one-to-one match between a Retrosheet gid and an MLB game_pk. The match checks both teams, date, game sequence and final score.

Table · 5,756 rows · 6 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `game_pk` | `VARCHAR` | MLB game identifier. Use core.game_source_ids to find its verified Retrosheet match. |
| `official_date` | `DATE` | Official game date for ordering and schedule matching. |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `mapping_method` | `VARCHAR` | Rule used to match the two identities. |
| `validation_status` | `VARCHAR` | Review or validation state of this mapping. |

### `core.games`

One Retrosheet game, identified by gid. Includes game conditions and flags describing which accounts exist.

Table · 226,221 rows · 44 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `visteam` | `VARCHAR` | Retrosheet ID of the visiting team. |
| `hometeam` | `VARCHAR` | Retrosheet ID of the home team. |
| `site` | `VARCHAR` | Retrosheet ballpark ID. |
| `date` | `VARCHAR` | Retrosheet game date stored as YYYYMMDD. |
| `number` | `INTEGER` | Game sequence on the scheduled date. Zero usually denotes a single game, and 1 and 2 order a doubleheader. |
| `starttime` | `VARCHAR` | Reported local starting time as source text. |
| `daynight` | `VARCHAR` | Source classification of a day or night game. |
| `innings` | `VARCHAR` | Scheduled length in innings. A blank represents the ordinary nine-inning schedule. |
| `tiebreaker` | `VARCHAR` | Flag for the extra-inning tiebreak rule such as an automatic runner. |
| `usedh` | `VARCHAR` | Flag indicating use of the designated hitter. |
| `htbf` | `VARCHAR` | Flag indicating that the designated home team batted first. |
| `timeofgame` | `VARCHAR` | Game duration in minutes. |
| `attendance` | `VARCHAR` | Reported attendance. |
| `fieldcond` | `VARCHAR` | Playing surface condition. |
| `precip` | `VARCHAR` | Precipitation reported for the game. |
| `sky` | `VARCHAR` | Sky conditions reported at the park. |
| `temp` | `VARCHAR` | Reported game temperature in degrees Fahrenheit. |
| `winddir` | `VARCHAR` | Source wind direction relative to the ballpark. |
| `windspeed` | `VARCHAR` | Reported wind speed in miles per hour. |
| `oscorer` | `VARCHAR` | Retrosheet identifier of the official scorer. |
| `forfeit` | `VARCHAR` | Source forfeit designation. A blank indicates no forfeit. |
| `suspend` | `VARCHAR` | Completion date for a suspended game in YYYYMMDD form. |
| `umphome` | `VARCHAR` | Retrosheet ID of the umpire at home plate. |
| `ump1b` | `VARCHAR` | Retrosheet ID of the umpire at first base. |
| `ump2b` | `VARCHAR` | Retrosheet ID of the umpire at second base. |
| `ump3b` | `VARCHAR` | Retrosheet ID of the umpire at third base. |
| `umplf` | `VARCHAR` | Retrosheet ID of the umpire at left field. |
| `umprf` | `VARCHAR` | Retrosheet ID of the umpire at right field. |
| `wp` | `VARCHAR` | Retrosheet ID of the winning pitcher. |
| `lp` | `VARCHAR` | Retrosheet ID of the losing pitcher. |
| `save` | `VARCHAR` | Retrosheet ID of the pitcher awarded a save. |
| `gametype` | `VARCHAR` | Retrosheet competition category. The raw playoff code denotes a regular-season tiebreaker. |
| `vruns` | `INTEGER` | Final runs scored by the visiting team. |
| `hruns` | `INTEGER` | Final runs scored by the home team. |
| `wteam` | `VARCHAR` | Retrosheet team ID of the winner. |
| `lteam` | `VARCHAR` | Retrosheet team ID of the loser. |
| `line` | `VARCHAR` | Flag for availability of inning-by-inning scoring. |
| `batteries` | `VARCHAR` | Extent of known battery information, including pitchers alone or both pitchers and catchers. |
| `lineups` | `VARCHAR` | Flag for availability of the teams' lineups. |
| `box` | `VARCHAR` | Source flag indicating that a box score is available. |
| `pbp` | `VARCHAR` | Retrosheet account availability code, including y for a reported account and d for a deduced account. |
| `season` | `INTEGER` | Season year. |

### `core.mlb_player_source_ids`

One verified MLBAM-to-canonical player mapping, unique on both sides. Uses the Chadwick Retro ID and checks available Baseball-Reference IDs.

View · 23,203 rows · 7 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `provider` | `VARCHAR` | Source or identifier system for this record. |
| `source_id` | `VARCHAR` | Identifier used by the named provider. |
| `player_id` | `VARCHAR` | Canonical player ID formed from the lahman: prefix and the Lahman playerID. |
| `key_uuid` | `VARCHAR` | Full Chadwick UUID for the person identity. |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `mapping_method` | `VARCHAR` | Rule used to match the two identities. |
| `validation_status` | `VARCHAR` | Review or validation state of this mapping. |

### `core.pa_source_links`

One reviewed plate-appearance match for a game and pair of providers. Reserved for explicit matches. This snapshot has no rows.

Table · 0 rows · 8 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `provider_a` | `VARCHAR` | First provider in the reviewed plate-appearance match. |
| `pa_a` | `VARCHAR` | Plate-appearance key in the first provider's namespace. |
| `provider_b` | `VARCHAR` | Second provider in the reviewed plate-appearance match. |
| `pa_b` | `VARCHAR` | Plate-appearance key in the second provider's namespace. |
| `mapping_method` | `VARCHAR` | Rule used to match the two identities. |
| `validation_status` | `VARCHAR` | Review or validation state of this mapping. |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |

### `core.people`

One person in the Lahman People export, identified by playerID.

Table · 24,270 rows · 28 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `rownames` | `VARCHAR` | Row label carried through from the Rdatasets CSV export. |
| `playerID` | `VARCHAR` | Lahman player identifier, shared by its people and season tables. |
| `birthYear` | `VARCHAR` | Year of birth in the Lahman record. |
| `birthMonth` | `VARCHAR` | Month of birth in the Lahman record. |
| `birthDay` | `VARCHAR` | Day of birth in the Lahman record. |
| `birthCity` | `VARCHAR` | City of birth in the Lahman record. |
| `birthCountry` | `VARCHAR` | Country of birth in the Lahman record. |
| `birthState` | `VARCHAR` | State or province of birth. |
| `deathYear` | `VARCHAR` | Year of death in the Lahman record. |
| `deathMonth` | `VARCHAR` | Month of death in the Lahman record. |
| `deathDay` | `VARCHAR` | Day of death in the Lahman record. |
| `deathCountry` | `VARCHAR` | Country of death in the Lahman record. |
| `deathState` | `VARCHAR` | State or province of death. |
| `deathCity` | `VARCHAR` | City of death in the Lahman record. |
| `nameFirst` | `VARCHAR` | Usual first name in the Lahman record. |
| `nameLast` | `VARCHAR` | Family name in the Lahman record. |
| `nameGiven` | `VARCHAR` | Full given names as recorded by Lahman. |
| `weight` | `VARCHAR` | Listed playing weight in pounds. |
| `height` | `VARCHAR` | Listed height in inches. |
| `bats` | `VARCHAR` | Batting side (R, L or B for switch hitter). |
| `throws` | `VARCHAR` | Throwing hand (R or L). |
| `debut` | `VARCHAR` | Date of first major-league appearance. |
| `bbrefID` | `VARCHAR` | Baseball-Reference player identifier. |
| `finalGame` | `VARCHAR` | Date of last recorded major-league appearance. |
| `retroID` | `VARCHAR` | Retrosheet person ID supplied by Lahman. |
| `deathDate` | `VARCHAR` | Date of death in the Lahman record. |
| `birthDate` | `VARCHAR` | Date of birth in the Lahman record. |

### `core.player_game_participation`

One observed player on one team in one game, grouped by gid, id and team. Combines batting, pitching and fielding evidence.

Table · 5,729,824 rows · 7 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `id` | `VARCHAR` | Retrosheet person ID. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `batting` | `BOOLEAN` | True when a value-variant line records a batting-order slot, a plate appearance, or a designated hitter, pinch hitter or pinch runner role. Includes lineup appearances with zero PA. |
| `pitching` | `BOOLEAN` | True when the player has a value-variant pitching line. |
| `pitching_start` | `BOOLEAN` | True when the player's pitching line credits a start. |
| `catching` | `BOOLEAN` | True when a value-variant fielding stint lists position 2 (catcher). |

### `core.player_source_ids`

One native Lahman ID or uniquely mapped Retrosheet ID linked to a canonical player. Look up by provider and source_id.

View · 47,601 rows · 5 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `provider` | `VARCHAR` | Source or identifier system for this record. |
| `source_id` | `VARCHAR` | Identifier used by the named provider. |
| `player_id` | `VARCHAR` | Canonical player ID formed from the lahman: prefix and the Lahman playerID. |
| `mapping_method` | `VARCHAR` | Rule used to match the two identities. |
| `validation_status` | `VARCHAR` | Review or validation state of this mapping. |

### `core.players`

One canonical player record derived from core.people with player_id as the lookup ID.

View · 24,270 rows · 8 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `player_id` | `VARCHAR` | Canonical player ID formed from the lahman: prefix and the Lahman playerID. |
| `nameFirst` | `VARCHAR` | Usual first name in the Lahman record. |
| `nameLast` | `VARCHAR` | Family name in the Lahman record. |
| `nameGiven` | `VARCHAR` | Full given names as recorded by Lahman. |
| `birthDate` | `VARCHAR` | Source date of birth. |
| `bats` | `VARCHAR` | Batting side (R, L or B for switch hitter). |
| `throws` | `VARCHAR` | Throwing hand (R or L). |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |

### `core.rosters`

One Retrosheet player's appearances for one team in a source season, identified by batch, id and team.

Table · 131,208 rows · 25 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `id` | `VARCHAR` | Retrosheet person ID. |
| `last` | `VARCHAR` | Player's last name in the Retrosheet roster. |
| `first` | `VARCHAR` | Player's first name in the Retrosheet roster. |
| `bat` | `VARCHAR` | Batting side, including B for both sides and ? for unknown. |
| `throw` | `VARCHAR` | Throwing hand as recorded on the roster. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `g` | `VARCHAR` | Total appearances for this team in the source season. |
| `g_p` | `VARCHAR` | Games in which the player appeared as a pitcher. |
| `g_sp` | `VARCHAR` | Games in which the player appeared as a starting pitcher. |
| `g_rp` | `VARCHAR` | Games in which the player appeared as a relief pitcher. |
| `g_c` | `VARCHAR` | Games in which the player appeared as a catcher. |
| `g_1b` | `VARCHAR` | Games in which the player appeared as a first baseman. |
| `g_2b` | `VARCHAR` | Games in which the player appeared as a second baseman. |
| `g_3b` | `VARCHAR` | Games in which the player appeared as a third baseman. |
| `g_ss` | `VARCHAR` | Games in which the player appeared as a shortstop. |
| `g_lf` | `VARCHAR` | Games in which the player appeared as a left fielder. |
| `g_cf` | `VARCHAR` | Games in which the player appeared as a center fielder. |
| `g_rf` | `VARCHAR` | Games in which the player appeared as a right fielder. |
| `g_of` | `VARCHAR` | Games in which the player appeared as a outfielder. |
| `g_dh` | `VARCHAR` | Games in which the player appeared as a designated hitter. |
| `g_ph` | `VARCHAR` | Games in which the player appeared as a pinch hitter. |
| `g_pr` | `VARCHAR` | Games in which the player appeared as a pinch runner. |
| `first_g` | `VARCHAR` | Earliest game date with a recorded appearance for this team in the source season. |
| `last_g` | `VARCHAR` | Latest game date with a recorded appearance for this team in the source season. |

### `core.schedule`

One final or completed-early regular-season MLB schedule entry, identified by game_pk.

Table · 5,756 rows · 8 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `game_pk` | `VARCHAR` | MLB game identifier. Use core.game_source_ids to find its verified Retrosheet match. |
| `official_date` | `DATE` | Official game date for ordering and schedule matching. |
| `home` | `VARCHAR` | Home team mapped to the Retrosheet code used for this season. |
| `away` | `VARCHAR` | Away team mapped to the Retrosheet code used for this season. |
| `hruns` | `INTEGER` | Final runs scored by the home team. |
| `vruns` | `INTEGER` | Final runs scored by the visiting team. |
| `game_number` | `INTEGER` | MLB schedule sequence for the day. The first or sole game is 1. |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |

### `core.team_games`

One team's side of one game. The two rows for a gid represent its home and visiting teams. Look up by gid and team.

Table · 452,442 rows · 20 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `opp` | `VARCHAR` | Retrosheet code for the opposing team. |
| `source_vishome` | `VARCHAR` | Source-native Retrosheet side, h for home or v for visitor. |
| `vishome` | `VARCHAR` | Designated side, h for home or v for visitor. An unresolved side is null. |
| `win` | `INTEGER` | Indicator that this team won the game. |
| `loss` | `INTEGER` | Indicator that this team lost the game. |
| `tie` | `INTEGER` | Indicator that this game ended tied. |
| `b_r` | `INTEGER` | Final runs scored by the named team. |
| `allowed` | `INTEGER` | Final runs scored by its opponent. |
| `number` | `INTEGER` | Game sequence on the scheduled date. Zero usually denotes a single game, and 1 and 2 order a doubleheader. |
| `season` | `INTEGER` | Season year. |
| `official_date` | `DATE` | Official game date for ordering and schedule matching. |
| `raw_gametype` | `VARCHAR` | Original Retrosheet classification before normalization. |
| `gametype` | `VARCHAR` | Query classification. Historical tiebreakers labeled playoff in the source are included in regular games. |
| `resumed_completion_date` | `DATE` | Parsed completion date of a suspended game, when supplied by Retrosheet. |
| `last_play_end` | `TIMESTAMP WITH TIME ZONE` | Last completed play from the final MLB feed, if available. |
| `final_by` | `TIMESTAMP WITH TIME ZONE` | Time by which the matched MLB game was observed final. Null when unavailable. |
| `game_pk` | `VARCHAR` | MLB game identifier. Use core.game_source_ids to find its verified Retrosheet match. |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |

### `core.team_seasons`

One Lahman team in a season and league, with its division, franchise and Retrosheet code.

View · 3,614 rows · 8 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `yearID` | `INTEGER` | Lahman season year. |
| `lgID` | `VARCHAR` | Lahman league code for this team and season. |
| `divID` | `VARCHAR` | Division code in this season. |
| `teamID` | `VARCHAR` | Lahman team code within the season and league. |
| `teamIDretro` | `VARCHAR` | Retrosheet team code for this Lahman team-season. |
| `franchID` | `VARCHAR` | Lahman franchise ID for linking seasons across team names. |
| `name` | `VARCHAR` | Team name for this season. |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |

### `core.team_source_ids`

One set of team codes for a Lahman team-season and league. Use the season in joins because codes can change across years.

View · 3,614 rows · 6 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `yearID` | `INTEGER` | Lahman season year. |
| `lgID` | `VARCHAR` | Lahman league code for this team and season. |
| `teamID` | `VARCHAR` | Lahman team code within the season and league. |
| `teamIDretro` | `VARCHAR` | Retrosheet team code for this Lahman team-season. |
| `franchID` | `VARCHAR` | Lahman franchise ID for linking seasons across team names. |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |

### `core.teams`

One distinct Lahman franchise ID appearing in the team-season data.

View · 203 rows · 1 column

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `franchID` | `VARCHAR` | Lahman franchise ID for linking seasons across team names. |

## stats

Box scores and season totals.

[batting_events](#statsbatting_events) · [batting_game](#statsbatting_game) · [batting_season_stints](#statsbatting_season_stints) · [fielding_position_game](#statsfielding_position_game) · [fielding_season_stints](#statsfielding_season_stints) · [fielding_stints](#statsfielding_stints) · [pitching_game](#statspitching_game) · [pitching_season_stints](#statspitching_season_stints) · [team_game](#statsteam_game) · [team_season_totals](#statsteam_season_totals)

### `stats.batting_events`

One Retrosheet play that completed a plate appearance. This view filters events.plays on pa = 1 and preserves its gid and pn.

View · 16,209,670 rows · 178 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `event` | `VARCHAR` | Original Retrosheet event notation, including advances and modifiers. |
| `inning` | `INTEGER` | Inning number, beginning at 1. |
| `top_bot` | `INTEGER` | Half of the inning, 0 for top and 1 for bottom. |
| `vis_home` | `VARCHAR` | Side batting, 0 for the visiting team and 1 for the home team. A home team can bat first. |
| `site` | `VARCHAR` | Ballpark for this play. A resumption can move to another site. |
| `batteam` | `VARCHAR` | Retrosheet team ID on offense. |
| `pitteam` | `VARCHAR` | Retrosheet team ID on defense. |
| `score_v` | `VARCHAR` | Visiting team's runs before this play. |
| `score_h` | `VARCHAR` | Home team's runs before this play. |
| `batter` | `VARCHAR` | Retrosheet ID of the batter in the play record. |
| `pitcher` | `VARCHAR` | Retrosheet ID of the pitcher in the play record. |
| `lp` | `VARCHAR` | Batting-order slot occupied by the batter. |
| `bat_f` | `VARCHAR` | Batter's position code in the lineup. |
| `bathand` | `VARCHAR` | Batting hand recorded by Retrosheet. |
| `pithand` | `VARCHAR` | Throwing hand recorded by Retrosheet. |
| `balls` | `VARCHAR` | Balls in the count just before the final pitch of the play. |
| `strikes` | `VARCHAR` | Strikes in the count just before the final pitch of the play. |
| `count` | `VARCHAR` | Retrosheet count string before the final pitch. Two question marks indicate an unknown count. |
| `pitches` | `VARCHAR` | Source pitch sequence where available, including scoring symbols. |
| `nump` | `VARCHAR` | Source count of pitches where recorded. |
| `pa` | `INTEGER` | Indicator that the play completed a plate appearance. |
| `ab` | `INTEGER` | Official at-bat charged on this play. |
| `single` | `INTEGER` | Batter credited with a one-base hit. |
| `double` | `INTEGER` | Batter credited with a two-base hit. |
| `triple` | `INTEGER` | Batter credited with a three-base hit. |
| `hr` | `INTEGER` | Batter credited with a home run. |
| `sh` | `INTEGER` | Sacrifice bunt credited on the play. |
| `sf` | `INTEGER` | Sacrifice fly credited on the play. |
| `hbp` | `INTEGER` | Batter awarded first after being hit by the pitch. |
| `walk` | `INTEGER` | Walk awarded, including intentional walks. |
| `k` | `INTEGER` | Strikeout charged on the play. |
| `xi` | `VARCHAR` | Batter awarded first on interference or obstruction without an at-bat. |
| `roe` | `VARCHAR` | Batter reached base on an error. |
| `fc` | `VARCHAR` | Batter reached on a fielder's choice. |
| `othout` | `VARCHAR` | Other batting out in Retrosheet's outcome classification. |
| `noout` | `VARCHAR` | Other plate-appearance outcome without a batting out. |
| `oth` | `VARCHAR` | Combined count of the othout and noout classifications. |
| `bip` | `VARCHAR` | The batter put the ball in play. |
| `bunt` | `VARCHAR` | Batted ball classified as a bunt. |
| `ground` | `VARCHAR` | Batted ball classified as a ground ball. |
| `fly` | `VARCHAR` | Batted ball classified as a fly or popup. |
| `line` | `VARCHAR` | Batted ball classified as a line drive. |
| `iw` | `INTEGER` | Intentional walk indicator, also included in walk. |
| `gdp` | `VARCHAR` | Batter charged with grounding into a double play. |
| `othdp` | `VARCHAR` | Double play outside the official grounded-into-double-play category. |
| `tp` | `VARCHAR` | Triple play recorded. |
| `fle` | `VARCHAR` | Error on a foul ball that prolonged the at-bat. |
| `wp` | `VARCHAR` | Wild pitch on the play. |
| `pb` | `VARCHAR` | Passed ball on the play. |
| `bk` | `VARCHAR` | Balk on the play. |
| `oa` | `VARCHAR` | Other advance or out advancing on a play without a completed plate appearance. |
| `di` | `VARCHAR` | Runner advanced on defensive indifference. |
| `sb2` | `VARCHAR` | Successful steal of second base. |
| `sb3` | `VARCHAR` | Successful steal of third base. |
| `sbh` | `VARCHAR` | Successful steal of home plate. |
| `cs2` | `VARCHAR` | Runner caught attempting to steal second base. |
| `cs3` | `VARCHAR` | Runner caught attempting to steal third base. |
| `csh` | `VARCHAR` | Runner caught attempting to steal home plate. |
| `pko1` | `VARCHAR` | Pickoff at first base. |
| `pko2` | `VARCHAR` | Pickoff at second base. |
| `pko3` | `VARCHAR` | Pickoff at third base. |
| `k_safe` | `VARCHAR` | Batter reached safely despite a strikeout. |
| `e1` | `VARCHAR` | Errors charged to the pitcher on this play. |
| `e2` | `VARCHAR` | Errors charged to the catcher on this play. |
| `e3` | `VARCHAR` | Errors charged to the first baseman on this play. |
| `e4` | `VARCHAR` | Errors charged to the second baseman on this play. |
| `e5` | `VARCHAR` | Errors charged to the third baseman on this play. |
| `e6` | `VARCHAR` | Errors charged to the shortstop on this play. |
| `e7` | `VARCHAR` | Errors charged to the left fielder on this play. |
| `e8` | `VARCHAR` | Errors charged to the center fielder on this play. |
| `e9` | `VARCHAR` | Errors charged to the right fielder on this play. |
| `outs_pre` | `INTEGER` | Outs at the start of this play. |
| `outs_post` | `INTEGER` | Outs at the conclusion of this play. |
| `br1_pre` | `VARCHAR` | Retrosheet ID of the runner on first before this play. |
| `br2_pre` | `VARCHAR` | Retrosheet ID of the runner on second before this play. |
| `br3_pre` | `VARCHAR` | Retrosheet ID of the runner on third before this play. |
| `br1_post` | `VARCHAR` | Retrosheet ID of the runner on first after this play. |
| `br2_post` | `VARCHAR` | Retrosheet ID of the runner on second after this play. |
| `br3_post` | `VARCHAR` | Retrosheet ID of the runner on third after this play. |
| `lob_id1` | `VARCHAR` | Retrosheet ID in stranded-runner slot 1 when the half-inning ends. |
| `lob_id2` | `VARCHAR` | Retrosheet ID in stranded-runner slot 2 when the half-inning ends. |
| `lob_id3` | `VARCHAR` | Retrosheet ID in stranded-runner slot 3 when the half-inning ends. |
| `pr1_pre` | `VARCHAR` | Retrosheet ID of the pitcher responsible for the runner on first before this play. |
| `pr2_pre` | `VARCHAR` | Retrosheet ID of the pitcher responsible for the runner on second before this play. |
| `pr3_pre` | `VARCHAR` | Retrosheet ID of the pitcher responsible for the runner on third before this play. |
| `pr1_post` | `VARCHAR` | Retrosheet ID of the pitcher responsible for the runner on first after this play. |
| `pr2_post` | `VARCHAR` | Retrosheet ID of the pitcher responsible for the runner on second after this play. |
| `pr3_post` | `VARCHAR` | Retrosheet ID of the pitcher responsible for the runner on third after this play. |
| `run_b` | `VARCHAR` | Retrosheet ID of the batter if that person scored. |
| `run1` | `VARCHAR` | Retrosheet ID of the runner who started on first if that person scored. |
| `run2` | `VARCHAR` | Retrosheet ID of the runner who started on second if that person scored. |
| `run3` | `VARCHAR` | Retrosheet ID of the runner who started on third if that person scored. |
| `prun_b` | `VARCHAR` | Retrosheet ID of the pitcher charged if the batter scored. |
| `prun1` | `VARCHAR` | Retrosheet ID of the pitcher charged if the runner who started on first scored. |
| `prun2` | `VARCHAR` | Retrosheet ID of the pitcher charged if the runner who started on second scored. |
| `prun3` | `VARCHAR` | Retrosheet ID of the pitcher charged if the runner who started on third scored. |
| `ur_b` | `VARCHAR` | Flag indicating an unearned run scored by the batter. |
| `ur1` | `VARCHAR` | Flag indicating an unearned run scored by the runner who started on first. |
| `ur2` | `VARCHAR` | Flag indicating an unearned run scored by the runner who started on second. |
| `ur3` | `VARCHAR` | Flag indicating an unearned run scored by the runner who started on third. |
| `rbi_b` | `VARCHAR` | Flag indicating RBI credit for the run scored by the batter. |
| `rbi1` | `VARCHAR` | Flag indicating RBI credit for the run scored by the runner who started on first. |
| `rbi2` | `VARCHAR` | Flag indicating RBI credit for the run scored by the runner who started on second. |
| `rbi3` | `VARCHAR` | Flag indicating RBI credit for the run scored by the runner who started on third. |
| `runs` | `INTEGER` | Total runs that scored on the play. |
| `rbi` | `INTEGER` | Runs batted in credited on this play. |
| `er` | `VARCHAR` | Runs scored on this play counted as earned against pitchers. |
| `tur` | `VARCHAR` | Runs classified as team unearned on this play. Team and individual earned-run accounting can differ. |
| `l1` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 1 for the offense. |
| `l2` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 2 for the offense. |
| `l3` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 3 for the offense. |
| `l4` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 4 for the offense. |
| `l5` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 5 for the offense. |
| `l6` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 6 for the offense. |
| `l7` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 7 for the offense. |
| `l8` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 8 for the offense. |
| `l9` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 9 for the offense. |
| `lf1` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 1. |
| `lf2` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 2. |
| `lf3` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 3. |
| `lf4` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 4. |
| `lf5` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 5. |
| `lf6` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 6. |
| `lf7` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 7. |
| `lf8` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 8. |
| `lf9` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 9. |
| `f2` | `VARCHAR` | Retrosheet ID of the defensive catcher on this play. |
| `f3` | `VARCHAR` | Retrosheet ID of the defensive first baseman on this play. |
| `f4` | `VARCHAR` | Retrosheet ID of the defensive second baseman on this play. |
| `f5` | `VARCHAR` | Retrosheet ID of the defensive third baseman on this play. |
| `f6` | `VARCHAR` | Retrosheet ID of the defensive shortstop on this play. |
| `f7` | `VARCHAR` | Retrosheet ID of the defensive left fielder on this play. |
| `f8` | `VARCHAR` | Retrosheet ID of the defensive center fielder on this play. |
| `f9` | `VARCHAR` | Retrosheet ID of the defensive right fielder on this play. |
| `po0` | `VARCHAR` | Putouts for which the play account does not identify a fielder. |
| `po1` | `VARCHAR` | Putouts credited to the pitcher on this play. |
| `po2` | `VARCHAR` | Putouts credited to the catcher on this play. |
| `po3` | `VARCHAR` | Putouts credited to the first baseman on this play. |
| `po4` | `VARCHAR` | Putouts credited to the second baseman on this play. |
| `po5` | `VARCHAR` | Putouts credited to the third baseman on this play. |
| `po6` | `VARCHAR` | Putouts credited to the shortstop on this play. |
| `po7` | `VARCHAR` | Putouts credited to the left fielder on this play. |
| `po8` | `VARCHAR` | Putouts credited to the center fielder on this play. |
| `po9` | `VARCHAR` | Putouts credited to the right fielder on this play. |
| `a1` | `VARCHAR` | Assists credited to the pitcher on this play. |
| `a2` | `VARCHAR` | Assists credited to the catcher on this play. |
| `a3` | `VARCHAR` | Assists credited to the first baseman on this play. |
| `a4` | `VARCHAR` | Assists credited to the second baseman on this play. |
| `a5` | `VARCHAR` | Assists credited to the third baseman on this play. |
| `a6` | `VARCHAR` | Assists credited to the shortstop on this play. |
| `a7` | `VARCHAR` | Assists credited to the left fielder on this play. |
| `a8` | `VARCHAR` | Assists credited to the center fielder on this play. |
| `a9` | `VARCHAR` | Assists credited to the right fielder on this play. |
| `fseq` | `VARCHAR` | Ordered fielding-position codes involved in recording outs, such as 643. Zero marks an unknown fielder. |
| `batout1` | `VARCHAR` | Defensive position that initiated batting out number 1 on the play. |
| `batout2` | `VARCHAR` | Defensive position that initiated batting out number 2 on the play. |
| `batout3` | `VARCHAR` | Defensive position that initiated batting out number 3 on the play. |
| `brout_b` | `VARCHAR` | Defensive position that initiated a baserunning out on the batter. |
| `brout1` | `VARCHAR` | Defensive position that initiated a baserunning out on the runner who started on first. |
| `brout2` | `VARCHAR` | Defensive position that initiated a baserunning out on the runner who started on second. |
| `brout3` | `VARCHAR` | Defensive position that initiated a baserunning out on the runner who started on third. |
| `firstf` | `VARCHAR` | Position code of the first defender to field the batted ball. Zero marks an unidentified position. |
| `loc` | `VARCHAR` | Retrosheet batted-ball location code. |
| `hittype` | `VARCHAR` | Source trajectory code, such as G for ground ball or L for line drive. |
| `dpopp` | `VARCHAR` | Indicator that first base was occupied with fewer than two outs at the start of the play. |
| `pivot` | `VARCHAR` | Position credited with the initial force putout on a double-play opportunity, or the initial ground-ball fielder when no force out occurred. |
| `pn` | `INTEGER` | Play sequence number within gid. |
| `umphome` | `VARCHAR` | Retrosheet ID of the umpire at home plate. |
| `ump1b` | `VARCHAR` | Retrosheet ID of the umpire at first base. |
| `ump2b` | `VARCHAR` | Retrosheet ID of the umpire at second base. |
| `ump3b` | `VARCHAR` | Retrosheet ID of the umpire at third base. |
| `umplf` | `VARCHAR` | Retrosheet ID of the umpire at left field. |
| `umprf` | `VARCHAR` | Retrosheet ID of the umpire at right field. |
| `date` | `VARCHAR` | Date of this play in YYYYMMDD form. Can change when a suspended game resumes. |
| `gametype` | `VARCHAR` | Retrosheet competition category. The raw playoff code denotes a regular-season tiebreaker. |
| `pbp` | `VARCHAR` | Source classification of the play account, such as full or deduced. |

### `stats.batting_game`

One Retrosheet batter line for a team, game, source variant, lineup slot and appearance sequence. Key fields are gid, team, id, stattype, b_lp and b_seq.

Table · 5,771,768 rows · 40 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `id` | `VARCHAR` | Retrosheet person ID. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `b_lp` | `INTEGER` | Batting-order slot. |
| `b_seq` | `INTEGER` | Source order of the batter's appearance in the lineup. |
| `stattype` | `VARCHAR` | Retrosheet version of the line. Use value for the standard line. Official, lower and upper variants can coexist. |
| `b_pa` | `INTEGER` | Plate appearances. |
| `b_ab` | `INTEGER` | Official at-bats. |
| `b_r` | `INTEGER` | Runs scored. |
| `b_h` | `INTEGER` | Hits. |
| `b_d` | `INTEGER` | Doubles. |
| `b_t` | `INTEGER` | Triples. |
| `b_hr` | `INTEGER` | Home runs. |
| `b_rbi` | `INTEGER` | Runs batted in. |
| `b_sh` | `INTEGER` | Sacrifice bunts. |
| `b_sf` | `INTEGER` | Sacrifice flies. |
| `b_hbp` | `INTEGER` | Times hit by a pitch. |
| `b_w` | `INTEGER` | Walks including intentional walks. |
| `b_iw` | `INTEGER` | Intentional walks. |
| `b_k` | `INTEGER` | Strikeouts as a batter. |
| `b_sb` | `INTEGER` | Bases stolen. |
| `b_cs` | `INTEGER` | Times caught stealing. |
| `b_gdp` | `INTEGER` | Ground balls resulting in an official grounded-into-double-play charge. |
| `b_xi` | `INTEGER` | Times awarded first base on interference or obstruction. |
| `b_roe` | `INTEGER` | Times reaching on a fielding error. |
| `dh` | `VARCHAR` | Source flag for a designated-hitter appearance. |
| `ph` | `VARCHAR` | Source flag for a pinch-hitting appearance. |
| `pr` | `VARCHAR` | Source flag for a pinch-running appearance. |
| `date` | `VARCHAR` | Retrosheet game date stored as YYYYMMDD. |
| `number` | `INTEGER` | Game sequence on the scheduled date. Zero usually denotes a single game, and 1 and 2 order a doubleheader. |
| `site` | `VARCHAR` | Retrosheet ballpark ID. |
| `vishome` | `VARCHAR` | Team side, h for home or v for visitor. |
| `opp` | `VARCHAR` | Retrosheet code for the opposing team. |
| `win` | `INTEGER` | Indicator that this team won the game. |
| `loss` | `INTEGER` | Indicator that this team lost the game. |
| `tie` | `INTEGER` | Indicator that this game ended tied. |
| `gametype` | `VARCHAR` | Retrosheet competition category. The raw playoff code denotes a regular-season tiebreaker. |
| `box` | `VARCHAR` | Source flag indicating that a box score is available. |
| `pbp` | `VARCHAR` | Retrosheet account availability code, including y for a reported account and d for a deduced account. |

### `stats.batting_season_stints`

One Lahman batting stint for a player, year, team and league, identified by playerID, yearID, stint, teamID and lgID.

Table · 128,598 rows · 24 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `rownames` | `INTEGER` | Row label carried through from the Rdatasets CSV export. |
| `playerID` | `VARCHAR` | Lahman player identifier, shared by its people and season tables. |
| `yearID` | `INTEGER` | Lahman season year. |
| `stint` | `INTEGER` | Order of this player's team stints within the season. Preserve it when a player leaves and returns. |
| `teamID` | `VARCHAR` | Lahman team code within the season and league. |
| `lgID` | `VARCHAR` | Lahman league code for this team and season. |
| `G` | `INTEGER` | Games played. |
| `AB` | `INTEGER` | Official at-bats. |
| `R` | `INTEGER` | Runs scored. |
| `H` | `INTEGER` | Hits. |
| `X2B` | `INTEGER` | Doubles. |
| `X3B` | `INTEGER` | Triples. |
| `HR` | `INTEGER` | Home runs. |
| `RBI` | `INTEGER` | Runs batted in. |
| `SB` | `INTEGER` | Bases stolen. |
| `CS` | `INTEGER` | Times caught stealing. |
| `BB` | `INTEGER` | Walks, including intentional walks. |
| `SO` | `INTEGER` | Strikeouts. |
| `IBB` | `INTEGER` | Intentional walks. |
| `HBP` | `INTEGER` | Times hit by a pitch. |
| `SH` | `INTEGER` | Sacrifice bunts. |
| `SF` | `INTEGER` | Sacrifice flies. |
| `GIDP` | `INTEGER` | Times grounded into a double play. |

### `stats.fielding_position_game`

One player's fielding totals for a position, team and game in a batch. Multiple value-variant stints at that position are combined.

View · 5,274,431 rows · 10 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `id` | `VARCHAR` | Retrosheet person ID. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `d_pos` | `INTEGER` | Defensive position number. |
| `position_stints` | `BIGINT` | Number of value-variant fielding stints combined for this player and position. |
| `fielding_outs` | `HUGEINT` | Defensive outs across the stints, available when all component values are known. |
| `putouts` | `HUGEINT` | Putouts summed across stints with complete putout data. |
| `assists` | `HUGEINT` | Assists summed across stints with complete assist data. |
| `errors` | `HUGEINT` | Errors summed across stints with complete error data. |

### `stats.fielding_season_stints`

One Lahman player-season-team stint at one position. Its row key adds POS to playerID, yearID, stint, teamID and lgID.

Table · 174,332 rows · 20 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `rownames` | `INTEGER` | Row label carried through from the Rdatasets CSV export. |
| `playerID` | `VARCHAR` | Lahman player identifier, shared by its people and season tables. |
| `yearID` | `INTEGER` | Lahman season year. |
| `stint` | `INTEGER` | Order of this player's team stints within the season. Preserve it when a player leaves and returns. |
| `teamID` | `VARCHAR` | Lahman team code within the season and league. |
| `lgID` | `VARCHAR` | Lahman league code for this team and season. |
| `POS` | `VARCHAR` | Fielding position for this stint. |
| `G` | `INTEGER` | Games played. |
| `GS` | `INTEGER` | Games started. |
| `InnOuts` | `INTEGER` | Outs recorded while the player fielded this position. Three outs equal one inning. |
| `PO` | `INTEGER` | Putouts credited. |
| `A` | `INTEGER` | Fielding assists. |
| `E` | `INTEGER` | Fielding errors. |
| `DP` | `INTEGER` | Double plays in which this fielder participated. |
| `PB` | `INTEGER` | Passed balls. |
| `WP` | `INTEGER` | Wild pitches while this player caught. |
| `SB` | `INTEGER` | Opponents' stolen bases recorded against the catcher. |
| `CS` | `INTEGER` | Opponents caught stealing while this player caught. |
| `ZR` | `INTEGER` | Lahman zone rating field, where reported. |

### `stats.fielding_stints`

One appearance at a defensive position in a game, per Retrosheet variant. The row key is gid, team, id, d_seq, d_pos and stattype.

Table · 5,289,957 rows · 29 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `id` | `VARCHAR` | Retrosheet person ID. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `d_seq` | `INTEGER` | Order of this player's position stints in the game. |
| `d_pos` | `INTEGER` | Defensive position number. |
| `stattype` | `VARCHAR` | Retrosheet version of the line. Use value for the standard line. Official, lower and upper variants can coexist. |
| `d_ifouts` | `INTEGER` | Outs played at this defensive position. |
| `d_po` | `INTEGER` | Putouts credited to the defense. |
| `d_a` | `INTEGER` | Fielding assists. |
| `d_e` | `INTEGER` | Fielding errors. |
| `d_dp` | `INTEGER` | Double plays involving the fielder or completed by the team. |
| `d_tp` | `INTEGER` | Triple plays involving the fielder or completed by the team. |
| `d_pb` | `INTEGER` | Passed balls charged to the defense. |
| `d_wp` | `INTEGER` | Wild pitches during the defensive line. |
| `d_sb` | `INTEGER` | Bases stolen by opponents during the defensive line. |
| `d_cs` | `INTEGER` | Opponents caught stealing during the defensive line. |
| `d_gs` | `INTEGER` | Source flag for starting at this position. |
| `date` | `VARCHAR` | Retrosheet game date stored as YYYYMMDD. |
| `number` | `INTEGER` | Game sequence on the scheduled date. Zero usually denotes a single game, and 1 and 2 order a doubleheader. |
| `site` | `VARCHAR` | Retrosheet ballpark ID. |
| `vishome` | `VARCHAR` | Team side, h for home or v for visitor. |
| `opp` | `VARCHAR` | Retrosheet code for the opposing team. |
| `win` | `INTEGER` | Indicator that this team won the game. |
| `loss` | `INTEGER` | Indicator that this team lost the game. |
| `tie` | `INTEGER` | Indicator that this game ended tied. |
| `gametype` | `VARCHAR` | Retrosheet competition category. The raw playoff code denotes a regular-season tiebreaker. |
| `box` | `VARCHAR` | Source flag indicating that a box score is available. |
| `pbp` | `VARCHAR` | Retrosheet account availability code, including y for a reported account and d for a deduced account. |

### `stats.pitching_game`

One pitcher for a team in a game, per source variant, identified by gid, team, id and stattype.

Table · 1,274,253 rows · 43 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `id` | `VARCHAR` | Retrosheet person ID. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `p_seq` | `INTEGER` | Pitching appearance order for the side. The starter has sequence 1. |
| `stattype` | `VARCHAR` | Retrosheet version of the line. Use value for the standard line. Official, lower and upper variants can coexist. |
| `p_ipouts` | `INTEGER` | Outs credited to pitching. |
| `p_noout` | `INTEGER` | Batters faced in innings in which the pitching line recorded zero outs. |
| `p_bfp` | `INTEGER` | Batters faced by the pitcher or pitching staff. |
| `p_h` | `INTEGER` | Hits allowed. |
| `p_d` | `INTEGER` | Doubles allowed. |
| `p_t` | `INTEGER` | Triples allowed. |
| `p_hr` | `INTEGER` | Home runs allowed. |
| `p_r` | `INTEGER` | Runs charged to pitching. |
| `p_er` | `INTEGER` | Earned runs charged to pitching. |
| `p_w` | `INTEGER` | Walks issued. |
| `p_iw` | `INTEGER` | Intentional walks issued. |
| `p_k` | `INTEGER` | Opponents struck out. |
| `p_hbp` | `INTEGER` | Batters hit by pitches. |
| `p_wp` | `INTEGER` | Wild pitches charged. |
| `p_bk` | `INTEGER` | Balks committed. |
| `p_sh` | `INTEGER` | Opponent sacrifice bunts. |
| `p_sf` | `INTEGER` | Opponent sacrifice flies. |
| `p_sb` | `INTEGER` | Opponent stolen bases during this pitching line. |
| `p_cs` | `INTEGER` | Opponents caught stealing during this pitching line. |
| `p_pb` | `INTEGER` | Passed balls during this pitching line. |
| `wp` | `VARCHAR` | Indicator that this pitcher earned the win. |
| `lp` | `VARCHAR` | Indicator that this pitcher took the loss. |
| `save` | `VARCHAR` | Indicator that this pitcher earned a save. |
| `p_gs` | `INTEGER` | Start credited. |
| `p_gf` | `INTEGER` | Game finished in relief. |
| `p_cg` | `INTEGER` | Complete game credited. |
| `date` | `VARCHAR` | Retrosheet game date stored as YYYYMMDD. |
| `number` | `INTEGER` | Game sequence on the scheduled date. Zero usually denotes a single game, and 1 and 2 order a doubleheader. |
| `site` | `VARCHAR` | Retrosheet ballpark ID. |
| `vishome` | `VARCHAR` | Team side, h for home or v for visitor. |
| `opp` | `VARCHAR` | Retrosheet code for the opposing team. |
| `win` | `INTEGER` | Indicator that this team won the game. |
| `loss` | `INTEGER` | Indicator that this team lost the game. |
| `tie` | `INTEGER` | Indicator that this game ended tied. |
| `gametype` | `VARCHAR` | Retrosheet competition category. The raw playoff code denotes a regular-season tiebreaker. |
| `box` | `VARCHAR` | Source flag indicating that a box score is available. |
| `pbp` | `VARCHAR` | Retrosheet account availability code, including y for a reported account and d for a deduced account. |

### `stats.pitching_season_stints`

One Lahman pitching stint for a player, year, team and league, identified by playerID, yearID, stint, teamID and lgID.

Table · 57,630 rows · 32 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `rownames` | `INTEGER` | Row label carried through from the Rdatasets CSV export. |
| `playerID` | `VARCHAR` | Lahman player identifier, shared by its people and season tables. |
| `yearID` | `INTEGER` | Lahman season year. |
| `stint` | `INTEGER` | Order of this player's team stints within the season. Preserve it when a player leaves and returns. |
| `teamID` | `VARCHAR` | Lahman team code within the season and league. |
| `lgID` | `VARCHAR` | Lahman league code for this team and season. |
| `W` | `INTEGER` | Wins. |
| `L` | `INTEGER` | Losses. |
| `G` | `INTEGER` | Games played. |
| `GS` | `INTEGER` | Games started. |
| `CG` | `INTEGER` | Complete games. |
| `SHO` | `INTEGER` | Shutouts. |
| `SV` | `INTEGER` | Saves. |
| `IPouts` | `INTEGER` | Outs pitched. Divide by three for innings pitched. |
| `H` | `INTEGER` | Hits allowed. |
| `ER` | `INTEGER` | Earned runs allowed. |
| `HR` | `INTEGER` | Home runs allowed. |
| `BB` | `INTEGER` | Walks issued. |
| `SO` | `INTEGER` | Batters struck out. |
| `BAOpp` | `DOUBLE` | Opponents' batting average. |
| `ERA` | `DOUBLE` | Earned runs allowed per nine innings. |
| `IBB` | `INTEGER` | Intentional walks issued. |
| `WP` | `INTEGER` | Wild pitches. |
| `HBP` | `INTEGER` | Batters hit by a pitch. |
| `BK` | `INTEGER` | Balks. |
| `BFP` | `INTEGER` | Batters faced. |
| `GF` | `INTEGER` | Games finished as the final relief pitcher. |
| `R` | `INTEGER` | Runs charged to the pitcher. |
| `SH` | `INTEGER` | Opposing sacrifice bunts. |
| `SF` | `INTEGER` | Opposing sacrifice flies. |
| `GIDP` | `INTEGER` | Opposing batters grounded into double plays. |

### `stats.team_game`

One Retrosheet team box-score line per gid, team and stattype. Choose a single variant before summing counts.

Table · 506,130 rows · 112 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `inn1` | `INTEGER` | Runs scored by this team in inning 1. Unplayed or unavailable inning totals can be NULL. |
| `inn2` | `INTEGER` | Runs scored by this team in inning 2. Unplayed or unavailable inning totals can be NULL. |
| `inn3` | `INTEGER` | Runs scored by this team in inning 3. Unplayed or unavailable inning totals can be NULL. |
| `inn4` | `INTEGER` | Runs scored by this team in inning 4. Unplayed or unavailable inning totals can be NULL. |
| `inn5` | `INTEGER` | Runs scored by this team in inning 5. Unplayed or unavailable inning totals can be NULL. |
| `inn6` | `INTEGER` | Runs scored by this team in inning 6. Unplayed or unavailable inning totals can be NULL. |
| `inn7` | `INTEGER` | Runs scored by this team in inning 7. Unplayed or unavailable inning totals can be NULL. |
| `inn8` | `INTEGER` | Runs scored by this team in inning 8. Unplayed or unavailable inning totals can be NULL. |
| `inn9` | `INTEGER` | Runs scored by this team in inning 9. Unplayed or unavailable inning totals can be NULL. |
| `inn10` | `INTEGER` | Runs scored by this team in inning 10. Unplayed or unavailable inning totals can be NULL. |
| `inn11` | `INTEGER` | Runs scored by this team in inning 11. Unplayed or unavailable inning totals can be NULL. |
| `inn12` | `INTEGER` | Runs scored by this team in inning 12. Unplayed or unavailable inning totals can be NULL. |
| `inn13` | `INTEGER` | Runs scored by this team in inning 13. Unplayed or unavailable inning totals can be NULL. |
| `inn14` | `INTEGER` | Runs scored by this team in inning 14. Unplayed or unavailable inning totals can be NULL. |
| `inn15` | `INTEGER` | Runs scored by this team in inning 15. Unplayed or unavailable inning totals can be NULL. |
| `inn16` | `INTEGER` | Runs scored by this team in inning 16. Unplayed or unavailable inning totals can be NULL. |
| `inn17` | `INTEGER` | Runs scored by this team in inning 17. Unplayed or unavailable inning totals can be NULL. |
| `inn18` | `INTEGER` | Runs scored by this team in inning 18. Unplayed or unavailable inning totals can be NULL. |
| `inn19` | `INTEGER` | Runs scored by this team in inning 19. Unplayed or unavailable inning totals can be NULL. |
| `inn20` | `INTEGER` | Runs scored by this team in inning 20. Unplayed or unavailable inning totals can be NULL. |
| `inn21` | `INTEGER` | Runs scored by this team in inning 21. Unplayed or unavailable inning totals can be NULL. |
| `inn22` | `INTEGER` | Runs scored by this team in inning 22. Unplayed or unavailable inning totals can be NULL. |
| `inn23` | `INTEGER` | Runs scored by this team in inning 23. Unplayed or unavailable inning totals can be NULL. |
| `inn24` | `INTEGER` | Runs scored by this team in inning 24. Unplayed or unavailable inning totals can be NULL. |
| `inn25` | `INTEGER` | Runs scored by this team in inning 25. Unplayed or unavailable inning totals can be NULL. |
| `inn26` | `INTEGER` | Runs scored by this team in inning 26. Unplayed or unavailable inning totals can be NULL. |
| `inn27` | `INTEGER` | Runs scored by this team in inning 27. Unplayed or unavailable inning totals can be NULL. |
| `inn28` | `INTEGER` | Runs scored by this team in inning 28. Unplayed or unavailable inning totals can be NULL. |
| `lob` | `INTEGER` | Runners the team left on base. |
| `mgr` | `VARCHAR` | Retrosheet person ID of the team's manager. |
| `stattype` | `VARCHAR` | Retrosheet version of the line. Use value for the standard line. Official, lower and upper variants can coexist. |
| `b_pa` | `INTEGER` | Plate appearances. |
| `b_ab` | `INTEGER` | Official at-bats. |
| `b_r` | `INTEGER` | Runs scored. |
| `b_h` | `INTEGER` | Hits. |
| `b_d` | `INTEGER` | Doubles. |
| `b_t` | `INTEGER` | Triples. |
| `b_hr` | `INTEGER` | Home runs. |
| `b_rbi` | `INTEGER` | Runs batted in. |
| `b_sh` | `INTEGER` | Sacrifice bunts. |
| `b_sf` | `INTEGER` | Sacrifice flies. |
| `b_hbp` | `INTEGER` | Times hit by a pitch. |
| `b_w` | `INTEGER` | Walks including intentional walks. |
| `b_iw` | `INTEGER` | Intentional walks. |
| `b_k` | `INTEGER` | Strikeouts as a batter. |
| `b_sb` | `INTEGER` | Bases stolen. |
| `b_cs` | `INTEGER` | Times caught stealing. |
| `b_gdp` | `INTEGER` | Ground balls resulting in an official grounded-into-double-play charge. |
| `b_xi` | `INTEGER` | Times awarded first base on interference or obstruction. |
| `b_roe` | `INTEGER` | Times reaching on a fielding error. |
| `p_ipouts` | `INTEGER` | Outs credited to pitching. |
| `p_noout` | `INTEGER` | Batters faced in innings in which the pitching line recorded zero outs. |
| `p_bfp` | `INTEGER` | Batters faced by the pitcher or pitching staff. |
| `p_h` | `INTEGER` | Hits allowed. |
| `p_d` | `INTEGER` | Doubles allowed. |
| `p_t` | `INTEGER` | Triples allowed. |
| `p_hr` | `INTEGER` | Home runs allowed. |
| `p_r` | `INTEGER` | Runs charged to pitching. |
| `p_er` | `INTEGER` | Earned runs charged to pitching. |
| `p_w` | `INTEGER` | Walks issued. |
| `p_iw` | `INTEGER` | Intentional walks issued. |
| `p_k` | `INTEGER` | Opponents struck out. |
| `p_hbp` | `INTEGER` | Batters hit by pitches. |
| `p_wp` | `INTEGER` | Wild pitches charged. |
| `p_bk` | `INTEGER` | Balks committed. |
| `p_sh` | `INTEGER` | Opponent sacrifice bunts. |
| `p_sf` | `INTEGER` | Opponent sacrifice flies. |
| `p_sb` | `INTEGER` | Opponent stolen bases during this pitching line. |
| `p_cs` | `INTEGER` | Opponents caught stealing during this pitching line. |
| `p_pb` | `INTEGER` | Passed balls during this pitching line. |
| `d_po` | `INTEGER` | Putouts credited to the defense. |
| `d_a` | `INTEGER` | Fielding assists. |
| `d_e` | `INTEGER` | Fielding errors. |
| `d_dp` | `INTEGER` | Double plays involving the fielder or completed by the team. |
| `d_tp` | `INTEGER` | Triple plays involving the fielder or completed by the team. |
| `d_pb` | `INTEGER` | Passed balls charged to the defense. |
| `d_wp` | `INTEGER` | Wild pitches during the defensive line. |
| `d_sb` | `INTEGER` | Bases stolen by opponents during the defensive line. |
| `d_cs` | `INTEGER` | Opponents caught stealing during the defensive line. |
| `start_l1` | `VARCHAR` | Retrosheet ID of the starting batter in lineup slot 1. |
| `start_l2` | `VARCHAR` | Retrosheet ID of the starting batter in lineup slot 2. |
| `start_l3` | `VARCHAR` | Retrosheet ID of the starting batter in lineup slot 3. |
| `start_l4` | `VARCHAR` | Retrosheet ID of the starting batter in lineup slot 4. |
| `start_l5` | `VARCHAR` | Retrosheet ID of the starting batter in lineup slot 5. |
| `start_l6` | `VARCHAR` | Retrosheet ID of the starting batter in lineup slot 6. |
| `start_l7` | `VARCHAR` | Retrosheet ID of the starting batter in lineup slot 7. |
| `start_l8` | `VARCHAR` | Retrosheet ID of the starting batter in lineup slot 8. |
| `start_l9` | `VARCHAR` | Retrosheet ID of the starting batter in lineup slot 9. |
| `start_f1` | `VARCHAR` | Retrosheet ID of the starting pitcher. |
| `start_f2` | `VARCHAR` | Retrosheet ID of the starting catcher. |
| `start_f3` | `VARCHAR` | Retrosheet ID of the starting first baseman. |
| `start_f4` | `VARCHAR` | Retrosheet ID of the starting second baseman. |
| `start_f5` | `VARCHAR` | Retrosheet ID of the starting third baseman. |
| `start_f6` | `VARCHAR` | Retrosheet ID of the starting shortstop. |
| `start_f7` | `VARCHAR` | Retrosheet ID of the starting left fielder. |
| `start_f8` | `VARCHAR` | Retrosheet ID of the starting center fielder. |
| `start_f9` | `VARCHAR` | Retrosheet ID of the starting right fielder. |
| `start_f10` | `VARCHAR` | Retrosheet ID of the starting designated hitter. |
| `date` | `VARCHAR` | Retrosheet game date stored as YYYYMMDD. |
| `number` | `INTEGER` | Game sequence on the scheduled date. Zero usually denotes a single game, and 1 and 2 order a doubleheader. |
| `site` | `VARCHAR` | Retrosheet ballpark ID. |
| `vishome` | `VARCHAR` | Team side, h for home or v for visitor. |
| `opp` | `VARCHAR` | Retrosheet code for the opposing team. |
| `win` | `INTEGER` | Indicator that this team won the game. |
| `loss` | `INTEGER` | Indicator that this team lost the game. |
| `tie` | `INTEGER` | Indicator that this game ended tied. |
| `gametype` | `VARCHAR` | Retrosheet competition category. The raw playoff code denotes a regular-season tiebreaker. |
| `box` | `VARCHAR` | Source flag indicating that a box score is available. |
| `pbp` | `VARCHAR` | Retrosheet account availability code, including y for a reported account and d for a deduced account. |

### `stats.team_season_totals`

One Lahman team's published totals for a league and year, identified by yearID, teamID and lgID.

Table · 3,614 rows · 50 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `rownames` | `INTEGER` | Row label carried through from the Rdatasets CSV export. |
| `yearID` | `INTEGER` | Lahman season year. |
| `lgID` | `VARCHAR` | Lahman league code for this team and season. |
| `teamID` | `VARCHAR` | Lahman team code within the season and league. |
| `franchID` | `VARCHAR` | Lahman franchise ID for linking seasons across team names. |
| `divID` | `VARCHAR` | Division code in this season. |
| `Rank` | `INTEGER` | Finishing rank in the division, or league when applicable. |
| `G` | `INTEGER` | Games played. |
| `Ghome` | `INTEGER` | Home games played. |
| `W` | `INTEGER` | Wins. |
| `L` | `INTEGER` | Losses. |
| `DivWin` | `VARCHAR` | Source flag for winning the division. |
| `WCWin` | `VARCHAR` | Source flag for winning a wild-card berth. |
| `LgWin` | `VARCHAR` | Source flag for winning the league pennant. |
| `WSWin` | `VARCHAR` | Source flag for winning the World Series. |
| `R` | `INTEGER` | Runs scored. |
| `AB` | `INTEGER` | Official at-bats. |
| `H` | `INTEGER` | Hits. |
| `X2B` | `INTEGER` | Doubles. |
| `X3B` | `INTEGER` | Triples. |
| `HR` | `INTEGER` | Home runs. |
| `BB` | `INTEGER` | Walks, including intentional walks. |
| `SO` | `INTEGER` | Strikeouts. |
| `SB` | `INTEGER` | Bases stolen. |
| `CS` | `INTEGER` | Times caught stealing. |
| `HBP` | `INTEGER` | Times hit by a pitch. |
| `SF` | `INTEGER` | Sacrifice flies. |
| `RA` | `INTEGER` | Runs allowed by the team. |
| `ER` | `INTEGER` | Earned runs allowed. |
| `ERA` | `DOUBLE` | Earned runs allowed per nine innings. |
| `CG` | `INTEGER` | Complete games. |
| `SHO` | `INTEGER` | Shutouts. |
| `SV` | `INTEGER` | Saves. |
| `IPouts` | `INTEGER` | Outs pitched. Divide by three for innings pitched. |
| `HA` | `INTEGER` | Hits allowed by team pitching. |
| `HRA` | `INTEGER` | Home runs allowed by team pitching. |
| `BBA` | `INTEGER` | Walks issued by team pitching. |
| `SOA` | `INTEGER` | Strikeouts recorded by team pitching. |
| `E` | `INTEGER` | Fielding errors. |
| `DP` | `INTEGER` | Double plays. |
| `FP` | `DOUBLE` | Team fielding percentage. |
| `name` | `VARCHAR` | Team name for this season. |
| `park` | `VARCHAR` | Home ballpark name for the season. |
| `attendance` | `INTEGER` | Reported season home attendance. |
| `BPF` | `INTEGER` | Multi-year batting park factor indexed to 100. |
| `PPF` | `INTEGER` | Multi-year pitching park factor indexed to 100. |
| `teamIDBR` | `VARCHAR` | Team code used by Baseball-Reference. |
| `teamIDlahman45` | `VARCHAR` | Team code from the Lahman 4.5 release. |
| `teamIDretro` | `VARCHAR` | Retrosheet team code for this Lahman team-season. |

## events

Ordered plays.

[plays](#eventsplays)

### `events.plays`

One ordered Retrosheet play, identified by gid and pn. A steal, wild pitch or other intervening action can have its own row.

Table · 17,022,925 rows · 178 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `event` | `VARCHAR` | Original Retrosheet event notation, including advances and modifiers. |
| `inning` | `INTEGER` | Inning number, beginning at 1. |
| `top_bot` | `INTEGER` | Half of the inning, 0 for top and 1 for bottom. |
| `vis_home` | `VARCHAR` | Side batting, 0 for the visiting team and 1 for the home team. A home team can bat first. |
| `site` | `VARCHAR` | Ballpark for this play. A resumption can move to another site. |
| `batteam` | `VARCHAR` | Retrosheet team ID on offense. |
| `pitteam` | `VARCHAR` | Retrosheet team ID on defense. |
| `score_v` | `VARCHAR` | Visiting team's runs before this play. |
| `score_h` | `VARCHAR` | Home team's runs before this play. |
| `batter` | `VARCHAR` | Retrosheet ID of the batter in the play record. |
| `pitcher` | `VARCHAR` | Retrosheet ID of the pitcher in the play record. |
| `lp` | `VARCHAR` | Batting-order slot occupied by the batter. |
| `bat_f` | `VARCHAR` | Batter's position code in the lineup. |
| `bathand` | `VARCHAR` | Batting hand recorded by Retrosheet. |
| `pithand` | `VARCHAR` | Throwing hand recorded by Retrosheet. |
| `balls` | `VARCHAR` | Balls in the count just before the final pitch of the play. |
| `strikes` | `VARCHAR` | Strikes in the count just before the final pitch of the play. |
| `count` | `VARCHAR` | Retrosheet count string before the final pitch. Two question marks indicate an unknown count. |
| `pitches` | `VARCHAR` | Source pitch sequence where available, including scoring symbols. |
| `nump` | `VARCHAR` | Source count of pitches where recorded. |
| `pa` | `INTEGER` | Indicator that the play completed a plate appearance. |
| `ab` | `INTEGER` | Official at-bat charged on this play. |
| `single` | `INTEGER` | Batter credited with a one-base hit. |
| `double` | `INTEGER` | Batter credited with a two-base hit. |
| `triple` | `INTEGER` | Batter credited with a three-base hit. |
| `hr` | `INTEGER` | Batter credited with a home run. |
| `sh` | `INTEGER` | Sacrifice bunt credited on the play. |
| `sf` | `INTEGER` | Sacrifice fly credited on the play. |
| `hbp` | `INTEGER` | Batter awarded first after being hit by the pitch. |
| `walk` | `INTEGER` | Walk awarded, including intentional walks. |
| `k` | `INTEGER` | Strikeout charged on the play. |
| `xi` | `VARCHAR` | Batter awarded first on interference or obstruction without an at-bat. |
| `roe` | `VARCHAR` | Batter reached base on an error. |
| `fc` | `VARCHAR` | Batter reached on a fielder's choice. |
| `othout` | `VARCHAR` | Other batting out in Retrosheet's outcome classification. |
| `noout` | `VARCHAR` | Other plate-appearance outcome without a batting out. |
| `oth` | `VARCHAR` | Combined count of the othout and noout classifications. |
| `bip` | `VARCHAR` | The batter put the ball in play. |
| `bunt` | `VARCHAR` | Batted ball classified as a bunt. |
| `ground` | `VARCHAR` | Batted ball classified as a ground ball. |
| `fly` | `VARCHAR` | Batted ball classified as a fly or popup. |
| `line` | `VARCHAR` | Batted ball classified as a line drive. |
| `iw` | `INTEGER` | Intentional walk indicator, also included in walk. |
| `gdp` | `VARCHAR` | Batter charged with grounding into a double play. |
| `othdp` | `VARCHAR` | Double play outside the official grounded-into-double-play category. |
| `tp` | `VARCHAR` | Triple play recorded. |
| `fle` | `VARCHAR` | Error on a foul ball that prolonged the at-bat. |
| `wp` | `VARCHAR` | Wild pitch on the play. |
| `pb` | `VARCHAR` | Passed ball on the play. |
| `bk` | `VARCHAR` | Balk on the play. |
| `oa` | `VARCHAR` | Other advance or out advancing on a play without a completed plate appearance. |
| `di` | `VARCHAR` | Runner advanced on defensive indifference. |
| `sb2` | `VARCHAR` | Successful steal of second base. |
| `sb3` | `VARCHAR` | Successful steal of third base. |
| `sbh` | `VARCHAR` | Successful steal of home plate. |
| `cs2` | `VARCHAR` | Runner caught attempting to steal second base. |
| `cs3` | `VARCHAR` | Runner caught attempting to steal third base. |
| `csh` | `VARCHAR` | Runner caught attempting to steal home plate. |
| `pko1` | `VARCHAR` | Pickoff at first base. |
| `pko2` | `VARCHAR` | Pickoff at second base. |
| `pko3` | `VARCHAR` | Pickoff at third base. |
| `k_safe` | `VARCHAR` | Batter reached safely despite a strikeout. |
| `e1` | `VARCHAR` | Errors charged to the pitcher on this play. |
| `e2` | `VARCHAR` | Errors charged to the catcher on this play. |
| `e3` | `VARCHAR` | Errors charged to the first baseman on this play. |
| `e4` | `VARCHAR` | Errors charged to the second baseman on this play. |
| `e5` | `VARCHAR` | Errors charged to the third baseman on this play. |
| `e6` | `VARCHAR` | Errors charged to the shortstop on this play. |
| `e7` | `VARCHAR` | Errors charged to the left fielder on this play. |
| `e8` | `VARCHAR` | Errors charged to the center fielder on this play. |
| `e9` | `VARCHAR` | Errors charged to the right fielder on this play. |
| `outs_pre` | `INTEGER` | Outs at the start of this play. |
| `outs_post` | `INTEGER` | Outs at the conclusion of this play. |
| `br1_pre` | `VARCHAR` | Retrosheet ID of the runner on first before this play. |
| `br2_pre` | `VARCHAR` | Retrosheet ID of the runner on second before this play. |
| `br3_pre` | `VARCHAR` | Retrosheet ID of the runner on third before this play. |
| `br1_post` | `VARCHAR` | Retrosheet ID of the runner on first after this play. |
| `br2_post` | `VARCHAR` | Retrosheet ID of the runner on second after this play. |
| `br3_post` | `VARCHAR` | Retrosheet ID of the runner on third after this play. |
| `lob_id1` | `VARCHAR` | Retrosheet ID in stranded-runner slot 1 when the half-inning ends. |
| `lob_id2` | `VARCHAR` | Retrosheet ID in stranded-runner slot 2 when the half-inning ends. |
| `lob_id3` | `VARCHAR` | Retrosheet ID in stranded-runner slot 3 when the half-inning ends. |
| `pr1_pre` | `VARCHAR` | Retrosheet ID of the pitcher responsible for the runner on first before this play. |
| `pr2_pre` | `VARCHAR` | Retrosheet ID of the pitcher responsible for the runner on second before this play. |
| `pr3_pre` | `VARCHAR` | Retrosheet ID of the pitcher responsible for the runner on third before this play. |
| `pr1_post` | `VARCHAR` | Retrosheet ID of the pitcher responsible for the runner on first after this play. |
| `pr2_post` | `VARCHAR` | Retrosheet ID of the pitcher responsible for the runner on second after this play. |
| `pr3_post` | `VARCHAR` | Retrosheet ID of the pitcher responsible for the runner on third after this play. |
| `run_b` | `VARCHAR` | Retrosheet ID of the batter if that person scored. |
| `run1` | `VARCHAR` | Retrosheet ID of the runner who started on first if that person scored. |
| `run2` | `VARCHAR` | Retrosheet ID of the runner who started on second if that person scored. |
| `run3` | `VARCHAR` | Retrosheet ID of the runner who started on third if that person scored. |
| `prun_b` | `VARCHAR` | Retrosheet ID of the pitcher charged if the batter scored. |
| `prun1` | `VARCHAR` | Retrosheet ID of the pitcher charged if the runner who started on first scored. |
| `prun2` | `VARCHAR` | Retrosheet ID of the pitcher charged if the runner who started on second scored. |
| `prun3` | `VARCHAR` | Retrosheet ID of the pitcher charged if the runner who started on third scored. |
| `ur_b` | `VARCHAR` | Flag indicating an unearned run scored by the batter. |
| `ur1` | `VARCHAR` | Flag indicating an unearned run scored by the runner who started on first. |
| `ur2` | `VARCHAR` | Flag indicating an unearned run scored by the runner who started on second. |
| `ur3` | `VARCHAR` | Flag indicating an unearned run scored by the runner who started on third. |
| `rbi_b` | `VARCHAR` | Flag indicating RBI credit for the run scored by the batter. |
| `rbi1` | `VARCHAR` | Flag indicating RBI credit for the run scored by the runner who started on first. |
| `rbi2` | `VARCHAR` | Flag indicating RBI credit for the run scored by the runner who started on second. |
| `rbi3` | `VARCHAR` | Flag indicating RBI credit for the run scored by the runner who started on third. |
| `runs` | `INTEGER` | Total runs that scored on the play. |
| `rbi` | `INTEGER` | Runs batted in credited on this play. |
| `er` | `VARCHAR` | Runs scored on this play counted as earned against pitchers. |
| `tur` | `VARCHAR` | Runs classified as team unearned on this play. Team and individual earned-run accounting can differ. |
| `l1` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 1 for the offense. |
| `l2` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 2 for the offense. |
| `l3` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 3 for the offense. |
| `l4` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 4 for the offense. |
| `l5` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 5 for the offense. |
| `l6` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 6 for the offense. |
| `l7` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 7 for the offense. |
| `l8` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 8 for the offense. |
| `l9` | `VARCHAR` | Retrosheet ID of the player in batting-order slot 9 for the offense. |
| `lf1` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 1. |
| `lf2` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 2. |
| `lf3` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 3. |
| `lf4` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 4. |
| `lf5` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 5. |
| `lf6` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 6. |
| `lf7` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 7. |
| `lf8` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 8. |
| `lf9` | `VARCHAR` | Position code assigned to the offensive player in batting-order slot 9. |
| `f2` | `VARCHAR` | Retrosheet ID of the defensive catcher on this play. |
| `f3` | `VARCHAR` | Retrosheet ID of the defensive first baseman on this play. |
| `f4` | `VARCHAR` | Retrosheet ID of the defensive second baseman on this play. |
| `f5` | `VARCHAR` | Retrosheet ID of the defensive third baseman on this play. |
| `f6` | `VARCHAR` | Retrosheet ID of the defensive shortstop on this play. |
| `f7` | `VARCHAR` | Retrosheet ID of the defensive left fielder on this play. |
| `f8` | `VARCHAR` | Retrosheet ID of the defensive center fielder on this play. |
| `f9` | `VARCHAR` | Retrosheet ID of the defensive right fielder on this play. |
| `po0` | `VARCHAR` | Putouts for which the play account does not identify a fielder. |
| `po1` | `VARCHAR` | Putouts credited to the pitcher on this play. |
| `po2` | `VARCHAR` | Putouts credited to the catcher on this play. |
| `po3` | `VARCHAR` | Putouts credited to the first baseman on this play. |
| `po4` | `VARCHAR` | Putouts credited to the second baseman on this play. |
| `po5` | `VARCHAR` | Putouts credited to the third baseman on this play. |
| `po6` | `VARCHAR` | Putouts credited to the shortstop on this play. |
| `po7` | `VARCHAR` | Putouts credited to the left fielder on this play. |
| `po8` | `VARCHAR` | Putouts credited to the center fielder on this play. |
| `po9` | `VARCHAR` | Putouts credited to the right fielder on this play. |
| `a1` | `VARCHAR` | Assists credited to the pitcher on this play. |
| `a2` | `VARCHAR` | Assists credited to the catcher on this play. |
| `a3` | `VARCHAR` | Assists credited to the first baseman on this play. |
| `a4` | `VARCHAR` | Assists credited to the second baseman on this play. |
| `a5` | `VARCHAR` | Assists credited to the third baseman on this play. |
| `a6` | `VARCHAR` | Assists credited to the shortstop on this play. |
| `a7` | `VARCHAR` | Assists credited to the left fielder on this play. |
| `a8` | `VARCHAR` | Assists credited to the center fielder on this play. |
| `a9` | `VARCHAR` | Assists credited to the right fielder on this play. |
| `fseq` | `VARCHAR` | Ordered fielding-position codes involved in recording outs, such as 643. Zero marks an unknown fielder. |
| `batout1` | `VARCHAR` | Defensive position that initiated batting out number 1 on the play. |
| `batout2` | `VARCHAR` | Defensive position that initiated batting out number 2 on the play. |
| `batout3` | `VARCHAR` | Defensive position that initiated batting out number 3 on the play. |
| `brout_b` | `VARCHAR` | Defensive position that initiated a baserunning out on the batter. |
| `brout1` | `VARCHAR` | Defensive position that initiated a baserunning out on the runner who started on first. |
| `brout2` | `VARCHAR` | Defensive position that initiated a baserunning out on the runner who started on second. |
| `brout3` | `VARCHAR` | Defensive position that initiated a baserunning out on the runner who started on third. |
| `firstf` | `VARCHAR` | Position code of the first defender to field the batted ball. Zero marks an unidentified position. |
| `loc` | `VARCHAR` | Retrosheet batted-ball location code. |
| `hittype` | `VARCHAR` | Source trajectory code, such as G for ground ball or L for line drive. |
| `dpopp` | `VARCHAR` | Indicator that first base was occupied with fewer than two outs at the start of the play. |
| `pivot` | `VARCHAR` | Position credited with the initial force putout on a double-play opportunity, or the initial ground-ball fielder when no force out occurred. |
| `pn` | `INTEGER` | Play sequence number within gid. |
| `umphome` | `VARCHAR` | Retrosheet ID of the umpire at home plate. |
| `ump1b` | `VARCHAR` | Retrosheet ID of the umpire at first base. |
| `ump2b` | `VARCHAR` | Retrosheet ID of the umpire at second base. |
| `ump3b` | `VARCHAR` | Retrosheet ID of the umpire at third base. |
| `umplf` | `VARCHAR` | Retrosheet ID of the umpire at left field. |
| `umprf` | `VARCHAR` | Retrosheet ID of the umpire at right field. |
| `date` | `VARCHAR` | Date of this play in YYYYMMDD form. Can change when a suspended game resumes. |
| `gametype` | `VARCHAR` | Retrosheet competition category. The raw playoff code denotes a regular-season tiebreaker. |
| `pbp` | `VARCHAR` | Source classification of the play account, such as full or deduced. |

## tracking

Pitch tracking.

[outcome_coverage](#trackingoutcome_coverage) · [pitches](#trackingpitches) · [plate_appearances](#trackingplate_appearances) · [trace_coverage](#trackingtrace_coverage)

### `tracking.outcome_coverage`

One team-game with a verified MLB game match, compared with Savant outcomes for its batting half. A matched game may lack tracking.

Table · 11,512 rows · 4 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `game_pk` | `VARCHAR` | MLB game identifier. Use core.game_source_ids to find its verified Retrosheet match. |
| `reconciled` | `BOOLEAN` | True when every included Savant outcome has a classified at-bat value and PA, AB, hits, doubles, triples and home runs match this Retrosheet team line. |

### `tracking.pitches`

One Savant pitch or recorded count action identified by game_pk, at_bat_number and pitch_number. A row can represent an automatic count award.

Table · 723,358 rows · 120 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `pitch_type` | `VARCHAR` | Savant pitch classification code, such as FF for four-seam fastball or SL for slider. |
| `game_date` | `VARCHAR` | Game date supplied by Savant. |
| `release_speed` | `DOUBLE` | Pitch speed in mph. The 2016 data use adjusted PITCHf/x velocity. The 2025 data use Statcast out-of-hand velocity. |
| `release_pos_x` | `VARCHAR` | Horizontal release coordinate in feet, viewed from the catcher. |
| `release_pos_z` | `VARCHAR` | Release height above the ground in feet. |
| `player_name` | `VARCHAR` | Savant display name of the pitcher in this extract. |
| `batter` | `VARCHAR` | MLBAM ID of the hitter. |
| `pitcher` | `VARCHAR` | MLBAM ID of the pitcher. |
| `events` | `VARCHAR` | Savant plate-appearance outcome, typically filled on the terminal action. |
| `description` | `VARCHAR` | Savant action classification, such as called_strike or swinging_strike. |
| `spin_dir` | `VARCHAR` | Retired tracking-system spin direction field. |
| `spin_rate_deprecated` | `VARCHAR` | Retired spin-rate estimate from the legacy system. |
| `break_angle_deprecated` | `VARCHAR` | Retired pitch-break angle from the legacy system. |
| `break_length_deprecated` | `VARCHAR` | Retired pitch-break length from the legacy system. |
| `zone` | `VARCHAR` | Savant location zone number viewed from behind home plate. |
| `des` | `VARCHAR` | Provider's play-by-play narrative. |
| `game_type` | `VARCHAR` | MLB competition code, such as R for regular season. |
| `stand` | `VARCHAR` | Batter's stance on this pitch, L or R. |
| `p_throws` | `VARCHAR` | Pitcher's throwing hand, L or R. |
| `home_team` | `VARCHAR` | Home club abbreviation in the Savant feed. |
| `away_team` | `VARCHAR` | Visiting club abbreviation in the Savant feed. |
| `type` | `VARCHAR` | Broad pitch result code, B for ball, S for strike or X for a ball put into play. |
| `hit_location` | `VARCHAR` | Number of the fielding position associated with the batted ball. |
| `bb_type` | `VARCHAR` | Batted-ball trajectory category, such as ground_ball or line_drive. |
| `balls` | `INTEGER` | Ball count before this action. |
| `strikes` | `INTEGER` | Strike count before this action. |
| `game_year` | `INTEGER` | Season year in the Savant record. |
| `pfx_x` | `VARCHAR` | Horizontal pitch movement in feet from the catcher's perspective. |
| `pfx_z` | `VARCHAR` | Vertical pitch movement in feet. |
| `plate_x` | `VARCHAR` | Horizontal coordinate of the pitch at the front of the plate, in feet, for the seasons in this snapshot. |
| `plate_z` | `VARCHAR` | Pitch height at the front of the plate, in feet, for the seasons in this snapshot. |
| `on_3b` | `VARCHAR` | MLBAM ID of the runner on third before this action. |
| `on_2b` | `VARCHAR` | MLBAM ID of the runner on second before this action. |
| `on_1b` | `VARCHAR` | MLBAM ID of the runner on first before this action. |
| `outs_when_up` | `INTEGER` | Outs before this pitch or action. |
| `inning` | `INTEGER` | Inning number, beginning at 1. |
| `inning_topbot` | `VARCHAR` | Half-inning label, Top or Bot. |
| `hc_x` | `VARCHAR` | Horizontal coordinate of the batted ball on the provider's hit chart. |
| `hc_y` | `VARCHAR` | Vertical coordinate on the provider's two-dimensional hit chart. |
| `tfs_deprecated` | `VARCHAR` | Legacy tracking-system timestamp field. |
| `tfs_zulu_deprecated` | `VARCHAR` | Legacy UTC tracking-system timestamp field. |
| `umpire` | `VARCHAR` | Retired umpire field in the tracking export. |
| `sv_id` | `VARCHAR` | Legacy source pitch identifier. The database identifies a pitch by game, PA number and pitch number. |
| `vx0` | `VARCHAR` | Pitch velocity along the x axis at 50 feet from the plate, in feet per second. |
| `vy0` | `VARCHAR` | Pitch velocity along the y axis at 50 feet from the plate, in feet per second. |
| `vz0` | `VARCHAR` | Pitch velocity along the z axis at 50 feet from the plate, in feet per second. |
| `ax` | `VARCHAR` | Pitch acceleration along the x axis at 50 feet from the plate, in feet per second squared. |
| `ay` | `VARCHAR` | Pitch acceleration along the y axis at 50 feet from the plate, in feet per second squared. |
| `az` | `VARCHAR` | Pitch acceleration along the z axis at 50 feet from the plate, in feet per second squared. |
| `sz_top` | `VARCHAR` | Upper boundary of the batter's strike zone in feet for this pitch. |
| `sz_bot` | `VARCHAR` | Lower boundary of the batter's strike zone in feet for this pitch. |
| `hit_distance_sc` | `VARCHAR` | Estimated batted-ball distance in feet. |
| `launch_speed` | `DOUBLE` | Exit velocity of the batted ball in mph. |
| `launch_angle` | `DOUBLE` | Vertical batted-ball launch angle in degrees. |
| `effective_speed` | `VARCHAR` | Perceived pitch speed in mph adjusted for release extension. |
| `release_spin_rate` | `VARCHAR` | Pitch spin at release in revolutions per minute. |
| `release_extension` | `VARCHAR` | Pitcher's forward extension from the rubber at release in feet. |
| `game_pk` | `VARCHAR` | MLB game identifier. Use core.game_source_ids to find its verified Retrosheet match. |
| `fielder_2` | `VARCHAR` | MLBAM ID of the catcher on defense. |
| `fielder_3` | `VARCHAR` | MLBAM ID of the first baseman on defense. |
| `fielder_4` | `VARCHAR` | MLBAM ID of the second baseman on defense. |
| `fielder_5` | `VARCHAR` | MLBAM ID of the third baseman on defense. |
| `fielder_6` | `VARCHAR` | MLBAM ID of the shortstop on defense. |
| `fielder_7` | `VARCHAR` | MLBAM ID of the left fielder on defense. |
| `fielder_8` | `VARCHAR` | MLBAM ID of the center fielder on defense. |
| `fielder_9` | `VARCHAR` | MLBAM ID of the right fielder on defense. |
| `release_pos_y` | `VARCHAR` | Release coordinate along the plate-to-mound axis in feet. |
| `estimated_ba_using_speedangle` | `VARCHAR` | Savant expected batting average on the batted ball, based on contact characteristics. |
| `estimated_woba_using_speedangle` | `VARCHAR` | Savant expected weighted on-base average for the batted ball. |
| `woba_value` | `VARCHAR` | Provider's weighted on-base contribution for the outcome. |
| `woba_denom` | `VARCHAR` | Denominator contribution for the provider's weighted on-base average. |
| `babip_value` | `VARCHAR` | Provider contribution for a hit on a ball in play in its BABIP calculation. |
| `iso_value` | `VARCHAR` | Extra-base contribution for isolated power on this outcome. |
| `launch_speed_angle` | `VARCHAR` | Contact quality class. Codes 1–6 denote weak, topped, under, flare/burner, solid and barrel. |
| `at_bat_number` | `INTEGER` | Savant plate-appearance sequence within game_pk. |
| `pitch_number` | `INTEGER` | Sequence of the pitch or count action within this plate appearance. |
| `pitch_name` | `VARCHAR` | Expanded Savant pitch name corresponding to pitch_type. |
| `home_score` | `VARCHAR` | Runs scored by the home team before this action. |
| `away_score` | `VARCHAR` | Runs scored by the visiting team before this action. |
| `bat_score` | `VARCHAR` | Runs scored by the batting team before this action. |
| `fld_score` | `VARCHAR` | Runs scored by the fielding team before this action. |
| `post_away_score` | `VARCHAR` | Runs scored by the visiting team after this action. |
| `post_home_score` | `VARCHAR` | Runs scored by the home team after this action. |
| `post_bat_score` | `VARCHAR` | Runs scored by the batting team after this action. |
| `post_fld_score` | `VARCHAR` | Runs scored by the fielding team after this action. |
| `if_fielding_alignment` | `VARCHAR` | Infield positioning category when the pitch was thrown. |
| `of_fielding_alignment` | `VARCHAR` | Outfield positioning category when the pitch was thrown. |
| `spin_axis` | `VARCHAR` | Spin axis in degrees on the provider's horizontal–vertical plane. Pure backspin is 180°. |
| `delta_home_win_exp` | `VARCHAR` | Provider change in the home team's win probability across the plate appearance. |
| `delta_run_exp` | `VARCHAR` | Provider change in run expectancy across the pitch, in runs. |
| `bat_speed` | `VARCHAR` | Speed at the bat's sweet spot in mph. |
| `swing_length` | `VARCHAR` | Tracked distance traveled by the bat head during the swing in feet. |
| `miss_distance` | `VARCHAR` | Minimum separation in inches between the ball and the barrel half of the bat on a miss. |
| `estimated_slg_using_speedangle` | `VARCHAR` | Savant expected slugging value for the batted ball. |
| `delta_pitcher_run_exp` | `VARCHAR` | Pitcher-side run expectancy change supplied by Savant, in runs. |
| `hyper_speed` | `VARCHAR` | Adjusted exit velocity in mph with a floor of 88 mph. |
| `home_score_diff` | `VARCHAR` | Home team's score minus the visiting team's score before the pitch. |
| `bat_score_diff` | `VARCHAR` | Batting team's score minus fielding team's score before the pitch. |
| `home_win_exp` | `VARCHAR` | Savant estimate of the home team's probability of winning. |
| `bat_win_exp` | `VARCHAR` | Savant estimate of the batting team's probability of winning. |
| `age_pit_legacy` | `VARCHAR` | Pitcher's age on June 30 of the season. |
| `age_bat_legacy` | `VARCHAR` | Batter's age on June 30 of the season. |
| `age_pit` | `VARCHAR` | Pitcher's age on December 31 of the season. |
| `age_bat` | `VARCHAR` | Batter's age on December 31 of the season. |
| `n_thruorder_pitcher` | `VARCHAR` | Which trip through the batting order the pitcher is facing. |
| `n_priorpa_thisgame_player_at_bat` | `VARCHAR` | Earlier plate appearances by this hitter in this game. |
| `pitcher_days_since_prev_game` | `VARCHAR` | Calendar days since the previous game appearance by this pitcher. |
| `batter_days_since_prev_game` | `VARCHAR` | Calendar days since the previous game appearance by this batter. |
| `pitcher_days_until_next_game` | `VARCHAR` | Calendar days until the next game appearance by this pitcher. |
| `batter_days_until_next_game` | `VARCHAR` | Calendar days until the next game appearance by this batter. |
| `api_break_z_with_gravity` | `VARCHAR` | Vertical pitch break including gravity, in inches. |
| `api_break_x_arm` | `VARCHAR` | Horizontal pitch break toward the pitcher's arm side, in inches. |
| `api_break_x_batter_in` | `VARCHAR` | Horizontal break toward the hitter's side of the plate, in inches. |
| `arm_angle` | `VARCHAR` | Angle of the pitcher's shoulder-to-ball line relative to horizontal at release, in degrees. |
| `attack_angle` | `VARCHAR` | Vertical angle in degrees of the bat's sweet-spot motion at impact. |
| `attack_direction` | `VARCHAR` | Horizontal direction in degrees of the bat's sweet-spot motion at impact relative to straightaway center. |
| `swing_path_tilt` | `VARCHAR` | Angle in degrees between the swing plane over the last 40 milliseconds before contact and the ground. |
| `intercept_ball_minus_batter_pos_x_inches` | `VARCHAR` | Side-to-side offset in inches of the bat–ball intercept from the batter's center of mass. |
| `intercept_ball_minus_batter_pos_y_inches` | `VARCHAR` | Mound-to-plate offset in inches of the bat–ball intercept from the batter's center of mass. |

### `tracking.plate_appearances`

One Savant batting turn with exactly one recorded outcome on its highest-numbered action and a consistent half-inning. Identified by game_pk and at_bat_number. Truncated outcomes are excluded.

Table · 185,656 rows · 21 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `game_pk` | `VARCHAR` | MLB game identifier. Use core.game_source_ids to find its verified Retrosheet match. |
| `at_bat_number` | `INTEGER` | Savant plate-appearance sequence within game_pk. |
| `terminal` | `INTEGER` | Highest pitch_number in the group, used to select the terminal action. |
| `endings` | `BIGINT` | Count of actions with a non-NULL events field. Accepted groups have exactly one. |
| `numbered` | `BOOLEAN` | True when action numbering runs from 1 through the row count. |
| `same_half` | `BOOLEAN` | True when the observed half-inning labels in the group all agree. |
| `events` | `VARCHAR` | Savant plate-appearance outcome, typically filled on the terminal action. |
| `inning_topbot` | `VARCHAR` | Half-inning label, Top or Bot. |
| `terminal_type` | `VARCHAR` | Pitch classification code on the terminal action. |
| `description` | `VARCHAR` | Action classification on the terminal row. |
| `ab` | `INTEGER` | At-bat value assigned by the local outcome mapping. NULL for an unclassified outcome. |
| `h` | `INTEGER` | Terminal outcome was a hit of any kind (0 or 1). |
| `doubles` | `INTEGER` | Terminal outcome was a double (0 or 1). |
| `triples` | `INTEGER` | Terminal outcome was a triple (0 or 1). |
| `hr` | `INTEGER` | Terminal outcome was a home run (0 or 1). |
| `bb` | `INTEGER` | Terminal outcome was a walk, including an intentional walk (0 or 1). |
| `hbp` | `INTEGER` | Terminal outcome was hit-by-pitch (0 or 1). |
| `sf` | `INTEGER` | Terminal outcome was a sacrifice fly (0 or 1). |
| `sh` | `INTEGER` | Terminal outcome was a sacrifice bunt (0 or 1). |
| `so` | `INTEGER` | Terminal outcome was a strikeout, including a strikeout double play (0 or 1). |

### `tracking.trace_coverage`

One game and batting side (game_pk and inning_topbot), with a numbering check across its observed pitch sequences.

Table · 4,934 rows · 3 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `game_pk` | `VARCHAR` | MLB game identifier. Use core.game_source_ids to find its verified Retrosheet match. |
| `inning_topbot` | `VARCHAR` | Half-inning label, Top or Bot. |
| `numbered` | `BOOLEAN` | True when every observed plate appearance for this batting side has consecutively numbered actions starting at 1. |

## metrics

Metric definitions.

[definitions](#metricsdefinitions) · [reference_values](#metricsreference_values)

### `metrics.definitions`

One named statistic in one domain, keyed by domain and name. The service uses these components to calculate the metric for the requested sample.

Table · 51 rows · 5 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `domain` | `VARCHAR` | Statistics family used in a request, such as batting or pitching. |
| `name` | `VARCHAR` | Metric identifier accepted by the service, such as slg. |
| `unit` | `VARCHAR` | Unit of the result, such as count, ratio, mph or runs_per_9. |
| `components` | `VARCHAR[]` | Ordered list of input component names needed to compute this metric. |
| `version` | `INTEGER` | Version of this metric definition. |

### `metrics.reference_values`

One provider's numeric constant for a metric, season, competition, context and input batch. This snapshot has no rows.

Table · 0 rows · 7 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `metric` | `VARCHAR` | Name of the metric to which the reference value applies. |
| `provider` | `VARCHAR` | Source or identifier system for this record. |
| `season` | `INTEGER` | Season year. |
| `competition` | `VARCHAR` | League or competition for which this reference value is valid. |
| `context` | `VARCHAR` | Scope or circumstances that qualify the reference value. |
| `value` | `DOUBLE` | Numeric reference constant in the named metric's scale. |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |

## meta

Provenance and coverage.

[batting_exceptions](#metabatting_exceptions) · [dataset_scope](#metadataset_scope) · [dependencies](#metadependencies) · [event_component_coverage](#metaevent_component_coverage) · [field_coverage](#metafield_coverage) · [game_coverage](#metagame_coverage) · [identity_exceptions](#metaidentity_exceptions) · [import_batches](#metaimport_batches) · [player_box_coverage](#metaplayer_box_coverage) · [season_stint_coverage](#metaseason_stint_coverage) · [season_team_coverage](#metaseason_team_coverage) · [snapshot](#metasnapshot) · [validation_results](#metavalidation_results)

### `meta.batting_exceptions`

One Lahman batting stint where hits exceed at-bats or extra-base hits exceed total hits. Carries the source counts for inspection.

View · 1 row · 11 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `playerID` | `VARCHAR` | Lahman player identifier, shared by its people and season tables. |
| `yearID` | `INTEGER` | Lahman season year. |
| `stint` | `INTEGER` | Order of this player's team stints within the season. Preserve it when a player leaves and returns. |
| `teamID` | `VARCHAR` | Lahman team code within the season and league. |
| `lgID` | `VARCHAR` | Lahman league code for this team and season. |
| `AB` | `INTEGER` | Official at-bats. |
| `H` | `INTEGER` | Hits. |
| `X2B` | `INTEGER` | Doubles. |
| `X3B` | `INTEGER` | Triples. |
| `HR` | `INTEGER` | Home runs. |

### `meta.dataset_scope`

One batch's accepted input for one native relation, recording its row count, original columns and key.

Table · 1,109 rows · 5 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `relation` | `VARCHAR` | Schema-qualified name of the database object being described or checked. |
| `rows` | `BIGINT` | Number of accepted rows for the batch in this relation after import handling. |
| `native_key` | `VARCHAR` | Space-separated names of the columns used to check source row identity. |
| `columns_json` | `JSON` | Ordered list of original source header names encoded as JSON. |

### `meta.dependencies`

One build dependency file and the hash recorded when fingerprinted.

Table · 13 rows · 2 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `name` | `VARCHAR` | Filename of a build input whose content was fingerprinted. |
| `sha256` | `VARCHAR` | SHA-256 digest, in hexadecimal. |

### `meta.event_component_coverage`

One Retrosheet team-game value line compared with completed batting events, with separate checks for six batting totals.

Table · 452,442 rows · 8 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `bb` | `BOOLEAN` | Whether the sum of walks on completed Retrosheet plate appearances equals the team batting line. NULL if the comparison lacks data. |
| `so` | `BOOLEAN` | Whether the sum of strikeouts on completed Retrosheet plate appearances equals the team batting line. NULL if the comparison lacks data. |
| `sh` | `BOOLEAN` | Whether the sum of sacrifice bunts on completed Retrosheet plate appearances equals the team batting line. NULL if the comparison lacks data. |
| `sf` | `BOOLEAN` | Whether the sum of sacrifice flies on completed Retrosheet plate appearances equals the team batting line. NULL if the comparison lacks data. |
| `hbp` | `BOOLEAN` | Whether the sum of hit batters on completed Retrosheet plate appearances equals the team batting line. NULL if the comparison lacks data. |
| `rbi` | `BOOLEAN` | Whether the sum of runs batted in on completed Retrosheet plate appearances equals the team batting line. NULL if the comparison lacks data. |

### `meta.field_coverage`

One Savant batch with observed counts for pitch classifications, velocity and exit velocity.

View · 185 rows · 5 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `eligible` | `BIGINT` | All pitch and action rows in this Savant batch. |
| `typed` | `BIGINT` | Rows with a classified pitch type. Missing, blank and Savant `UN` codes are excluded. |
| `velocity_known` | `BIGINT` | Rows with a non-NULL release speed. |
| `exit_velocity_known` | `BIGINT` | Rows with a non-NULL batted-ball exit velocity. |

### `meta.game_coverage`

One Retrosheet team-game value line with an overall verdict on the ordered play account.

Table · 452,442 rows · 5 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `plays` | `BIGINT` | Number of ordered events observed for this batting side, including non-PA actions. |
| `reconciled` | `BOOLEAN` | True when the full play account has contiguous sequence numbers and its PA, AB, hit breakdown and run totals match the value-variant team box. |

### `meta.identity_exceptions`

One distinct unmapped Retrosheet roster ID within one source batch. The same ID can occur in several seasons.

View · 2,401 rows · 4 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `source_id` | `VARCHAR` | Identifier used by the named provider. |
| `provider` | `VARCHAR` | Source or identifier system for this record. |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `reason` | `VARCHAR` | Why this roster identity lacks a mapping. The current view emits unmapped_player. |

### `meta.import_batches`

One input batch admitted to the snapshot, identified by batch.

Table · 712 rows · 3 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `sha256` | `VARCHAR` | SHA-256 digest, in hexadecimal. |
| `manifest` | `JSON` | JSON acquisition receipt with provider, scope, release, original location, stored file path and checksum as supplied. |

### `meta.player_box_coverage`

One Retrosheet team-game value line compared with the sums of its individual batting and pitching lines.

Table · 452,442 rows · 5 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `gid` | `VARCHAR` | Retrosheet game ID. Join to core.games.gid. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `batting` | `BOOLEAN` | True when summed player hits, at-bats and plate appearances equal the corresponding team totals. |
| `pitching` | `BOOLEAN` | True when the individual pitching lines reconcile to team outs and batters faced. Individual and team earned runs are scored separately. |

### `meta.season_stint_coverage`

One Lahman team-season and league, with measures of how completely the batting stints reproduce team totals.

View · 3,614 rows · 10 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `yearID` | `INTEGER` | Lahman season year. |
| `lgID` | `VARCHAR` | Lahman league code for this team and season. |
| `teamID` | `VARCHAR` | Lahman team code within the season and league. |
| `stints` | `BIGINT` | Count of batting stint rows for this team-season. |
| `ab_known` | `BIGINT` | Number of batting stints with non-NULL at-bats. |
| `h_known` | `BIGINT` | Number of batting stints with non-NULL hits. |
| `hr_known` | `BIGINT` | Number of batting stints with non-NULL home runs. |
| `ab_reconciled` | `BOOLEAN` | Whether at-bats are present for every batting stint and sum to the Lahman team total. |
| `h_reconciled` | `BOOLEAN` | Whether hits are present for every batting stint and sum to the Lahman team total. |
| `hr_reconciled` | `BOOLEAN` | Whether home runs are present for every batting stint and sum to the Lahman team total. |

### `meta.season_team_coverage`

One Lahman team-season and league checked against the observed Retrosheet regular-season team-games.

Table · 3,614 rows · 6 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `season` | `INTEGER` | Season year. |
| `team` | `VARCHAR` | Retrosheet code for this team. |
| `lgID` | `VARCHAR` | Lahman league code for this team and season. |
| `expected` | `INTEGER` | Games in the Lahman team-season total. |
| `observed` | `BIGINT` | Regular-season team-game rows found for this Retrosheet team and year. |
| `verified` | `BOOLEAN` | True when games, wins, losses and runs scored agree with the Lahman totals. |

### `meta.snapshot`

One version record for this database file.

Table · 1 row · 4 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `id` | `VARCHAR` | Identifier embedded in this DuckDB snapshot. |
| `schema_version` | `INTEGER` | Version of the database schema recorded by the builder. |
| `catalog_version` | `INTEGER` | Version of the metric catalog recorded by the builder. |
| `duckdb_version` | `VARCHAR` | DuckDB engine version recorded at build time. |

### `meta.validation_results`

One recorded validation check for a relation and input batch. A check can record known source discrepancies or zero violations.

Table · 1,504 rows · 4 columns

| Column | DuckDB type | Meaning |
| --- | --- | --- |
| `batch` | `VARCHAR` | Source batch key. Match to meta.import_batches.batch for its receipt and file checksum. |
| `relation` | `VARCHAR` | Schema-qualified name of the database object being described or checked. |
| `check_name` | `VARCHAR` | Name of the check, sometimes including the affected game ID. |
| `violations` | `BIGINT` | Count recorded by the named check. Its unit depends on the check, such as rows, duplicate copies or team-games. |
