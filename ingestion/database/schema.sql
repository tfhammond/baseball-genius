CREATE SCHEMA core;
CREATE SCHEMA stats;
CREATE SCHEMA events;
CREATE SCHEMA tracking;
CREATE SCHEMA meta;
CREATE SCHEMA metrics;
CREATE TABLE meta.import_batches(batch VARCHAR PRIMARY KEY, sha256 VARCHAR, manifest JSON);
CREATE TABLE meta.dataset_scope(batch VARCHAR, relation VARCHAR, rows BIGINT, native_key VARCHAR, columns_json JSON);
CREATE TABLE meta.validation_results(batch VARCHAR, relation VARCHAR, check_name VARCHAR, violations BIGINT);
CREATE TABLE core.schedule(game_pk VARCHAR PRIMARY KEY, official_date DATE, home VARCHAR, away VARCHAR,
    hruns INT, vruns INT, game_number INT, batch VARCHAR);
CREATE TABLE core.completions(game_pk VARCHAR PRIMARY KEY, last_play_end TIMESTAMPTZ,
    final_by TIMESTAMPTZ, finality_basis VARCHAR, batch VARCHAR);
CREATE TABLE core.pa_source_links (
    gid VARCHAR NOT NULL, provider_a VARCHAR NOT NULL, pa_a VARCHAR NOT NULL,
    provider_b VARCHAR NOT NULL, pa_b VARCHAR NOT NULL, mapping_method VARCHAR NOT NULL,
    validation_status VARCHAR NOT NULL, batch VARCHAR NOT NULL,
    PRIMARY KEY(gid,provider_a,pa_a,provider_b,pa_b)
);
CREATE TABLE metrics.reference_values (
    metric VARCHAR NOT NULL, provider VARCHAR NOT NULL, season INTEGER NOT NULL,
    competition VARCHAR NOT NULL, context VARCHAR NOT NULL, value DOUBLE NOT NULL,
    batch VARCHAR NOT NULL, PRIMARY KEY(metric,provider,season,competition,context,batch)
);
