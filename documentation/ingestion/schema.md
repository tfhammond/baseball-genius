# Statistical schema and identity

The application database stores Django users and sessions. The statistical database stores source observations at the grain shown below. A player's stint and team-game membership determine historical affiliation. The preliminary Design Specification ERD on page 12 predates these relations.

| Relation | One row represents | Link to other data |
|---|---|---|
| core.people / core.players | A Lahman player and the stable `lahman:` identity | core.player_source_ids maps unique explicit Retro IDs. Ambiguous or absent mappings remain unresolved. |
| core.team_seasons / core.team_source_ids | Team identity and league in a season | teamIDretro and yearID connect team-games to season metadata. franchID represents franchise continuity. |
| core.games | A Retrosheet game with raw date, sequence, venue, teams, game type, score and suspension fields | gid is the source-native canonical key. |
| core.schedule / core.game_source_ids | A completed MLB schedule game and its verified association | Date, both team codes, sequence and scores must agree uniquely in both directions. |
| core.completions | MLB final observation and last completed play | `game_pk`. `final_by` is the upper bound used for a UTC cutoff. `last_play_end` is a lower bound. |
| core.team_games | One designated side of a game | Together gid and team select the side. `source_vishome` preserves Retrosheet’s side. `vishome` gives the designated side and can be null for an unresolved home-bats-first game. A historical playoff tiebreaker counts toward regular-season totals. |
| core.player_game_participation | Roles for one player on one side of a game | Union of batting, fielding and pitching evidence, including appearances with zero production. |
| stats.batting_season_stints / stats.pitching_season_stints | Native player, year, team, league and stint | Components are additive within compatible scope. Pitching duration is integer outs. |
| stats.fielding_season_stints | Same stint and source position | Fielding components retain position. |
| stats.team_season_totals | Published team/season/league totals | Separate from team-season identity. |
| stats.team_game | Published components for one side and source variant | `value` is the serving method. Official and bound variants remain available for audit. |
| stats.batting_game / stats.pitching_game | Player, team, game and variant | Historical batting can contain separate source lineup slots and sequences. Use player-game aggregation for totals. |
| stats.fielding_stints | A player's fielding position and sequence in a game | Includes returns to a position. |
| events.plays / stats.batting_events | An ordered play / a completed PA | Retain batter, opposing pitcher, hand and base/out state and original runner responsibility. The PA view selects pa=1. |
| tracking.pitches / tracking.plate_appearances | A pitch/action / a reviewed terminal outcome | game_pk, at_bat_number and pitch_number are provider-native. Cross-source joins operate at the verified game or team-game level. |
| meta.import_batches / meta.dataset_scope | Pinned input and its native keys, columns and observed rows | Every source table has a batch column. Follow its receipt and native key back to the immutable raw file. |
| meta.game_coverage / tracking.outcome_coverage | Reconciliation verdict for a team-game | Ordered account, contiguous sequence and additive components gate event methods. PA counts, AB, H and hit-type breakdowns gate tracking outcomes. |
| meta.field_coverage / meta.identity_exceptions | Tracking field counts / unresolved player IDs | Query results also report missing component counts. |
| meta.validation_results / meta.snapshot | Executed check and scope / immutable database version | Publication registry records checksum and prior generation. |
| metrics.definitions | Named versioned metric, unit and required components | Arithmetic and source-specific mappings live in ingestion/queries/metrics.py. |
| Filesystem evidence | One analysis with immutable result and paged source detail | The sample reference is scoped to a principal and snapshot. Saved display values survive database replacement. |

The source notation, identities and raw CSVs are retained for future runner movements and credit enrichment. No cross-provider PA identity or official replacement-player credit is inferred from play order. A fielding sequence shared by two different positions preserves both positions. The source cannot establish their relative order from that sequence alone.

core.mlb_player_source_ids stores the reviewed Chadwick UUID, source shard, MLBAM ID and canonical player link. The full Chadwick source columns remain available in core.chadwick. core.pa_source_links is reserved for reviewed PA-level bridges. The current pitch templates use native Savant associations.
