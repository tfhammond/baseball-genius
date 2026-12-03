CREATE TABLE core.game_source_ids AS
SELECT g.gid,s.game_pk,s.official_date,s.batch,
'teams_date_sequence_scores_v2' AS mapping_method,'validated' AS validation_status
FROM core.games g JOIN core.schedule s
ON strptime(g.date,'%Y%m%d')::DATE=s.official_date AND greatest(g.number,1)=s.game_number
AND ((g.hometeam=s.home AND g.visteam=s.away AND g.hruns=s.hruns AND g.vruns=s.vruns)
  OR (g.hometeam=s.away AND g.visteam=s.home AND g.hruns=s.vruns AND g.vruns=s.hruns))
WHERE g.gametype in ('regular','playoff')
QUALIFY count(*) OVER (PARTITION BY g.gid)=1 AND count(*) OVER (PARTITION BY s.game_pk)=1;

CREATE TABLE core.team_games AS
SELECT g.gid,side.team,side.opp,side.vishome AS source_vishome,
CASE WHEN s.home=side.team THEN 'h' WHEN s.away=side.team THEN 'v'
     WHEN NOT coalesce(try_cast(g.htbf AS BOOLEAN),false) THEN side.vishome END AS vishome,
t.win,t.loss,t.tie,side.runs AS b_r,side.allowed,
g.number,g.season,strptime(g.date,'%Y%m%d')::DATE AS official_date, g.gametype AS raw_gametype,
CASE WHEN g.gametype='playoff' THEN 'regular' ELSE g.gametype END AS gametype,
try_strptime(g.suspend,'%Y%m%d')::DATE AS resumed_completion_date,c.last_play_end,c.final_by,m.game_pk,g.batch
FROM core.games g
CROSS JOIN LATERAL (VALUES(g.hometeam,g.visteam,'h',g.hruns,g.vruns),
(g.visteam,g.hometeam,'v',g.vruns,g.hruns)) AS side(team,opp,vishome,runs,allowed)
LEFT JOIN stats.team_game t ON t.gid=g.gid AND t.team=side.team AND t.stattype='value'
LEFT JOIN core.game_source_ids m ON m.gid=g.gid LEFT JOIN core.schedule s USING(game_pk)
LEFT JOIN core.completions c USING(game_pk);

CREATE TABLE core.player_game_participation AS
SELECT gid,id,team,bool_or(bat) AS batting,bool_or(pit) AS pitching,
bool_or(gs) AS pitching_start,bool_or(catcher) AS catching FROM (
 SELECT gid,id,team,
 coalesce(b_lp BETWEEN 1 AND 9 OR b_pa>0 OR dh='1' OR ph='1' OR pr='1',false) bat,
 false pit,false gs,false catcher FROM stats.batting_game WHERE stattype='value'
 UNION ALL SELECT gid,id,team,false,true,p_gs=1,false FROM stats.pitching_game WHERE stattype='value'
 UNION ALL SELECT gid,id,team,false,false,false,d_pos=2 FROM stats.fielding_stints WHERE stattype='value'
) GROUP BY ALL;

CREATE VIEW core.team_seasons AS SELECT yearID,lgID,divID,teamID,teamIDretro,franchID,name,batch FROM stats.team_season_totals;
CREATE VIEW core.player_source_ids AS
SELECT 'lahman' AS provider, playerID AS source_id, 'lahman:'||playerID AS player_id,'native' AS mapping_method,'validated' AS validation_status FROM core.people
UNION ALL SELECT 'retrosheet',retroID,'lahman:'||playerID,'explicit_retro_id','validated' FROM core.people WHERE retroID IS NOT NULL
QUALIFY count(*) OVER(PARTITION BY retroID)=1;
CREATE VIEW stats.batting_events AS SELECT * FROM events.plays WHERE pa=1;
CREATE TABLE meta.game_coverage AS
WITH plays AS (
 SELECT gid,batteam AS team,count(*) AS plays,count(distinct pn) AS n,
 sum(pa) AS b_pa,sum(ab) AS b_ab,sum(single+double+triple+hr) AS b_h,sum(double) AS b_d,
 sum(triple) AS b_t,sum(hr) AS b_hr,sum(runs) AS b_r,bool_and(pbp IS NOT DISTINCT FROM 'full') AS full_account,
 count(*) FILTER(WHERE pa IS NULL OR ab IS NULL OR single IS NULL OR double IS NULL
 OR triple IS NULL OR hr IS NULL OR runs IS NULL) AS missing FROM events.plays GROUP BY ALL
), sequences AS (
 SELECT gid,min(pn)=1 AND max(pn)=count(*) AS contiguous FROM events.plays GROUP BY gid
)
SELECT t.gid,t.team,t.batch,p.plays,coalesce(p.full_account AND s.contiguous AND p.missing=0
 AND p.b_pa=t.b_pa AND p.b_ab=t.b_ab AND p.b_h=t.b_h AND p.b_d=t.b_d AND p.b_t=t.b_t
 AND p.b_hr=t.b_hr AND p.b_r=t.b_r,false) AS reconciled
FROM stats.team_game t LEFT JOIN plays p USING(gid,team) LEFT JOIN sequences s USING(gid)
WHERE t.stattype='value';

CREATE VIEW meta.field_coverage AS SELECT batch,count(*) AS eligible,
count(*) FILTER (WHERE upper(trim(pitch_type)) NOT IN ('','UN')) AS typed,
count(release_speed) AS velocity_known,count(launch_speed) AS exit_velocity_known FROM tracking.pitches GROUP BY batch;

CREATE TABLE tracking.plate_appearances AS
WITH groups AS (
 SELECT batch,game_pk,at_bat_number,max(pitch_number) AS terminal,
 count(events) AS endings, count(*)=max(pitch_number) AND min(pitch_number)=1 AS numbered,
 count(inning_topbot)=count(*) AND min(inning_topbot)=max(inning_topbot) AS same_half
 FROM tracking.pitches GROUP BY ALL
)
SELECT g.*,p.events,p.inning_topbot,p.pitch_type AS terminal_type,p.description,
CASE WHEN p.events IN ('single','double','triple','home_run','strikeout','strikeout_double_play',
'field_out','force_out','field_error','fielders_choice','fielders_choice_out','double_play',
'grounded_into_double_play','triple_play') THEN 1
WHEN p.events IN ('walk','intent_walk','hit_by_pitch','sac_fly','sac_bunt','catcher_interf') THEN 0 END AS ab,
(p.events IN ('single','double','triple','home_run'))::INT AS h,(p.events='double')::INT AS doubles,
(p.events='triple')::INT AS triples,(p.events='home_run')::INT AS hr,
(p.events IN ('walk','intent_walk'))::INT AS bb,(p.events='hit_by_pitch')::INT AS hbp,
(p.events='sac_fly')::INT AS sf,(p.events='sac_bunt')::INT AS sh,
(p.events IN ('strikeout','strikeout_double_play'))::INT AS so
FROM groups g JOIN tracking.pitches p USING(batch,game_pk,at_bat_number)
WHERE g.terminal=p.pitch_number AND g.endings=1 AND g.same_half AND p.events IS NOT NULL AND p.events<>'truncated_pa';

CREATE TABLE tracking.outcome_coverage AS
WITH totals AS (
 SELECT game_pk,inning_topbot,count(*) AS n,count(ab) AS classified,sum(ab) AS ab,sum(h) AS h,
 sum(doubles) AS d,sum(triples) AS t,sum(hr) AS hr
 FROM tracking.plate_appearances GROUP BY ALL
)
SELECT t.gid,t.team,s.game_pk,
coalesce(n=classified AND n=t.b_pa AND ab=t.b_ab AND h=t.b_h AND d=t.b_d AND t=t.b_t AND hr=t.b_hr,false) AS reconciled
FROM stats.team_game t JOIN core.team_games s USING(gid,team)
LEFT JOIN totals p ON p.game_pk=s.game_pk AND p.inning_topbot=CASE s.vishome WHEN 'h' THEN 'Bot' WHEN 'v' THEN 'Top' END
WHERE t.stattype='value' AND s.game_pk IS NOT NULL;

CREATE VIEW core.players AS SELECT 'lahman:'||playerID AS player_id,nameFirst,nameLast,nameGiven,birthDate,bats,throws,batch FROM core.people;
CREATE VIEW core.teams AS SELECT DISTINCT franchID FROM core.team_seasons;
CREATE VIEW core.team_source_ids AS SELECT yearID,lgID,teamID,teamIDretro,franchID,batch FROM core.team_seasons;
CREATE VIEW meta.identity_exceptions AS
SELECT DISTINCT r.id AS source_id,'retrosheet' AS provider,r.batch,'unmapped_player' AS reason
FROM core.rosters r ANTI JOIN core.player_source_ids i ON i.provider='retrosheet' AND i.source_id=r.id;

CREATE TABLE meta.player_box_coverage AS
WITH batting AS (SELECT gid,team,count(*)=count(b_h+b_ab+b_pa) AS known,sum(b_h) AS hits,sum(b_ab) AS ab,sum(b_pa) AS pa
 FROM stats.batting_game WHERE stattype='value' GROUP BY ALL),
pitching AS (SELECT gid,team,count(*)=count(p_ipouts+p_bfp) AS known,sum(p_ipouts) AS outs,sum(p_bfp) AS bf
 FROM stats.pitching_game WHERE stattype='value' GROUP BY ALL)
SELECT t.batch,t.gid,t.team,coalesce(b.known AND b.hits=t.b_h AND b.ab=t.b_ab AND b.pa=t.b_pa,false) AS batting,
coalesce(p.known AND p.outs=t.p_ipouts AND p.bf=t.p_bfp,false) AS pitching FROM stats.team_game t
LEFT JOIN batting b USING(gid,team) LEFT JOIN pitching p USING(gid,team) WHERE t.stattype='value';

CREATE TABLE meta.season_team_coverage AS
WITH observed AS (SELECT season,team,count(*) AS g,count(*)=count(win+loss+b_r) AS known,sum(win) AS w,sum(loss) AS l,sum(b_r) AS r
 FROM core.team_games WHERE gametype='regular' GROUP BY ALL)
SELECT ts.yearID AS season,ts.teamIDretro AS team,ts.lgID,ts.G AS expected,o.g AS observed,
coalesce(o.known AND ts.G=o.g AND ts.W=o.w AND ts.L=o.l AND ts.R=o.r,false) AS verified
FROM stats.team_season_totals ts LEFT JOIN observed o ON ts.yearID=o.season AND ts.teamIDretro=o.team;

CREATE TABLE tracking.trace_coverage AS
WITH traces AS (
 SELECT game_pk,inning_topbot,at_bat_number,min(pitch_number)=1 AND max(pitch_number)=count(*) AS contiguous
 FROM tracking.pitches GROUP BY ALL)
SELECT game_pk,inning_topbot,bool_and(contiguous) AS numbered FROM traces GROUP BY ALL;

CREATE TABLE meta.event_component_coverage AS
WITH components AS (
 SELECT gid,batteam AS team,
 CASE WHEN count(walk)=count(*) THEN sum(walk) END AS bb,
 CASE WHEN count(k)=count(*) THEN sum(k) END AS so,
 CASE WHEN count(sh)=count(*) THEN sum(sh) END AS sh,
 CASE WHEN count(sf)=count(*) THEN sum(sf) END AS sf,
 CASE WHEN count(hbp)=count(*) THEN sum(hbp) END AS hbp,
 CASE WHEN count(rbi)=count(*) THEN sum(rbi) END AS rbi FROM stats.batting_events GROUP BY ALL
)
SELECT t.gid,t.team,p.bb=t.b_w AS bb,p.so=t.b_k AS so,p.sh=t.b_sh AS sh,
p.sf=t.b_sf AS sf,p.hbp=t.b_hbp AS hbp,p.rbi=t.b_rbi AS rbi
FROM stats.team_game t LEFT JOIN components p USING(gid,team) WHERE t.stattype='value';

CREATE VIEW meta.batting_exceptions AS SELECT batch,playerID,yearID,stint,teamID,lgID,AB,H,X2B,X3B,HR
FROM stats.batting_season_stints WHERE H>AB OR X2B+X3B+HR>H;

CREATE VIEW stats.fielding_position_game AS
SELECT batch,gid,id,team,d_pos,count(*) AS position_stints,
CASE WHEN count(d_ifouts)=count(*) THEN sum(d_ifouts) END AS fielding_outs,
CASE WHEN count(d_po)=count(*) THEN sum(d_po) END AS putouts,
CASE WHEN count(d_a)=count(*) THEN sum(d_a) END AS assists,
CASE WHEN count(d_e)=count(*) THEN sum(d_e) END AS errors
FROM stats.fielding_stints WHERE stattype='value' GROUP BY ALL;

CREATE VIEW meta.season_stint_coverage AS
WITH counts AS (
 SELECT yearID,teamID,lgID,count(*) AS stints,sum(AB) AS ab,sum(H) AS h,sum(HR) AS hr,
 count(AB) AS ab_known,count(H) AS h_known,count(HR) AS hr_known
 FROM stats.batting_season_stints GROUP BY ALL)
SELECT t.yearID,t.lgID,t.teamID,c.stints,c.ab_known,c.h_known,c.hr_known,
c.ab=t.AB AND c.ab_known=c.stints AS ab_reconciled,
c.h=t.H AND c.h_known=c.stints AS h_reconciled,
c.hr=t.HR AND c.hr_known=c.stints AS hr_reconciled
FROM stats.team_season_totals t LEFT JOIN counts c USING(yearID,teamID,lgID);

CREATE VIEW core.mlb_player_source_ids AS
SELECT 'mlbam' AS provider,r.key_mlbam AS source_id,i.player_id,r.key_uuid,r.batch,
'register_retro_crosswalk' AS mapping_method,'validated' AS validation_status
FROM core.chadwick r JOIN core.player_source_ids i ON i.provider='retrosheet' AND i.source_id=r.key_retro
JOIN core.people p ON i.player_id='lahman:'||p.playerID
WHERE r.key_mlbam IS NOT NULL AND (r.key_bbref IS NULL OR p.bbrefID IS NULL OR r.key_bbref=p.bbrefID)
QUALIFY count(*) OVER(PARTITION BY r.key_mlbam)=1 AND count(*) OVER(PARTITION BY i.player_id)=1;
