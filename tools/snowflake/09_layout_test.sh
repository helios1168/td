#!/bin/sh
# Runs 09_layout.sql (and 09_layout_export.sql) in DuckDB on made-up tables with the real column names (territories_tableau, td_gap_cell, td_gap_person,
# td_assignments, td_holder_key, CRBG_WH_ADDR, EQH_WH_ADDR, a city table) and checks TD_LAYOUT and the masked result against answers worked out by hand.
# Every name is fake (all end in zzq).  People: R10 Quillzzq CRBG WH MA (two address rows, WH and FI, written First Last) / R11 Marshzzq CRBG WH MA (address
# rows IFA and EDJ only, one written "LAST,  FIRST", ZIPs 2301 and 2302 without the leading zero) / R12 Nestzzq CRBG WH NH (no address) / R20 Brindlezzq
# CRBG WIFI MA NH VT (address row FI only, a no-break space between the names, ZIP+4) / R30 Thaddeus Fnordzzq EQH NATIONAL MA (EQH address as Last, First,
# POSTAL the number 2134) / Outsiderzzq holds ZIPs and is assigned nothing, Valezzq is R41 WIFI VT with an IFA piece only (not a holder).  EQH_WH_ADDR also has a row for FENWICK QUILLZZQ (Wrongzzq), which a
# CRBG person must never read.  Cells (TD_GAP_CELL) and the held ZIPs are in the fixture below, the worked rows in the three WANT files.
# Six runs on the first world: main (all three layout channels, scenario ' ca1 ' against 'CA1', no city table), mismatch (scenario ca2: no rows, the CHECK row),
# person (scenario ca1 as the gap table has it, every TD_GAP_PERSON row of another scenario: TD_LAYOUT empty, the PERSON TABLE CHECK row),
# and extra (WH only, a city table, a second EQH holder, a stray scenario in TD_GAP_PERSON, keys with no name, two sources resolving one ZIP differently, a ZIP shared by an EQH
# and a CRBG assignee whose key order (R30 EQH, R41 CRBG) is not the alphabetical order of the sources).
# blank (SET scenario blank: the gap table's one scenario CA1, the main answers, the SCENARIO setting says it was read) and blank2 (blank, the gap table holds
# CA1 and CA2: two mismatch rows naming the scenarios, TD_LAYOUT empty).  TD_LAYOUT's first column is SCENARIO, the export's too.
# GRAIN (2026-12-16): one row per scenario x source x ZIP x layout channel, the WH and FI holders are columns on every layout channel (two holders joined
# " / " in key order, homes joined the same way, "-" for a holder with no home), ORIGINAL_WHSLR_NM and the home columns are the primary original (WH layout: the
# WH holder, NATIONAL and REGIONAL: the FI holder if any else the WH holder), COUNTED_ESTIMATE is MM_OPP on the counted source's rows (main: CRBG, extra: EQH)
# else 0, and the masked result's COUNTED section and checks tie its sum to the gap cells.  The main fixture has a ZIP with different WH and FI holders (02101),
# one with two WH holders (02106), the extra run an FI-only ZIP (02180) and a two-holder ZIP whose second holder has no key and no home (EQH 02101).
# The layout also carries the five subchannel columns (MM_OPP split by NEW_DIST) and SUBCHANNELS, and the export is the whole table by default (blank layout channel)
# or one channel when named.  The subchannel columns of each ROW are appended to the worked rows by subs() from a hand-worked table (layout channel|source|ZIP|
# chase|wells WH|wells FI|WH|FI, absent = 0), MM_OPP must be their sum (SUMDIFF), the summary has a SUBCHANNEL section.
# ONE FLAT TABLE (owner, 2026-12-16): five more runs on a second, small world (mini(), world(): a California and a Texas ZIP set, worked in the comments there) in
# sequences of builds that share one TD_LAYOUT: CA2 then CA1 then CA2B then CA1B (both scenarios stay, a rebuild replaces only its own rows, CHANGED_VS_BASE and
# BASE_RESOLVED_WHOLESALER are right on the California and Texas rows that differ in person, status and source, blank before the base exists and again when the base
# row goes, the counted total of each scenario ties, the export holds every scenario and narrows to one), CA1 then CA2 (the same table whatever the order, the base
# typed in lower case), a run whose SET scenario is not the gap tables' (the table is kept), a counted source other than the table's (flagged), and a table with
# other columns (made again, the CHECK row).  The summary has the SCENARIO column and reports every scenario in the table.
# Then the script is broken 122 ways and each broken script must fail a check.
# Prints "09_layout_test: ok" or stops at the first failure.  Run from anywhere: sh 09_layout_test.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
L=ssdb_integration.lr_strategy

# fake names and homes, as the layout shows them
Q='Quillzzq, Fenwick'; QW='Wrenzzq/MA/02201'; QF='Fizzq/RI/02901'
QM="Quillzzq, Fenwick / Marshzzq, Odalys"; QMH='Wrenzzq / Aardzzq/MA / MA/02201 / 02302'
TD='Thaddeus Fnordzzq / Dupzzq, Dee'; TDH='Fnordhamzzq / -/MA / -/02134 / -'
M='Marshzzq, Odalys'; MH='Aardzzq/MA/02302'
N='Nestzzq, Wren'; B='Brindlezzq, Marguerite'; BH='Brindtonzzq/NH/03101'
T='Thaddeus Fnordzzq'; TH='Fnordhamzzq/MA/02134'; O='Outsiderzzq, Ned'; V='Valezzq, Ivo'
SB="$B / $V"
SH="$Q / $M"
SS='CRBG / CRBG'; SX="$T / $V"
COLS='scenario,original_source,territory_zip,territory_city,territory_state,original_whslr_nm,original_home_city,original_home_state,original_home_zip,resolved_source,resolved_wholesaler,resolved_home_city,resolved_home_state,resolved_home_zip,layout_channel,resolved_status,original_wh_whslr,original_wh_home_city,original_wh_home_state,original_wh_home_zip,original_fi_whslr,original_fi_home_city,original_fi_home_state,original_fi_home_zip,mm_opp,mm_opp_national_chase,mm_opp_wells_wh,mm_opp_wells_fi,mm_opp_wh,mm_opp_fi,subchannels,counted_source,counted_estimate,changed_vs_base,base_resolved_wholesaler'
RESCOLS='scenario,section,layout_channel,source,item,n,n_zips,mm_opp,pct,must_be_zero'

fixture() {
cat <<'SQL'
ATTACH ':memory:' AS ssdb_integration; CREATE SCHEMA ssdb_integration.lr_strategy;
CREATE MACRO UUID_STRING(ns, nm) AS md5(ns || nm);
CREATE TABLE ssdb_integration.lr_strategy.terr_t (source TEXT, name TEXT, zip_code TEXT, state TEXT, channel TEXT, clean_name TEXT, clean_id TEXT);
INSERT INTO ssdb_integration.lr_strategy.terr_t VALUES
  ('CRBG','Quillzzq, Fenwick','02101','MA','WH',NULL,NULL), ('CRBG','Brindlezzq, Marguerite','02101','MA','FI',NULL,NULL),
  ('CRBG','MARSHZZQ, ODALYS OLD','02102','MA','WH','Marshzzq, Odalys',NULL), ('CRBG','Quillzzq, Fenwick','02103','ma','WH',NULL,NULL),
  ('CRBG','Quillzzq, Fenwick','02104','MA','WH','',NULL), ('CRBG','Quillzzq, Fenwick','02105','MA',' wh ',NULL,NULL),
  ('CRBG','Quillzzq, Fenwick','02106','MA','WH',NULL,NULL), ('CRBG','Marshzzq, Odalys','02106','MA','WH',NULL,NULL),
  ('CRBG','Marshzzq, Odalys','02107','MA','WH','  ',NULL), ('CRBG','Outsiderzzq, Ned','02108','MA','WH',NULL,NULL),
  ('CRBG','Outsiderzzq, Ned','02109','VT','WH',NULL,NULL), ('CRBG','Nestzzq, Wren','02110','NH','WH',NULL,NULL),
  ('CRBG','Nestzzq, Wren','2111','NH','WH',NULL,NULL),
  ('CRBG','Quillzzq, Fenwick','02120','MA','WH',NULL,NULL), ('CRBG','Brindlezzq, Marguerite','02120','MA','FI',NULL,NULL),
  ('CRBG','Brindlezzq, Marguerite','02130','MA','WH',NULL,NULL), ('CRBG','Quillzzq, Fenwick','02130-1234','MA','FI',NULL,NULL),
  ('CRBG','Valezzq, Ivo','02109','VT','IFA',NULL,NULL), ('CRBG','Outsiderzzq, Ned','02151','MA','EDJ',NULL,NULL),
  ('EQH','Thaddeus Fnordzzq','02101','MA','WH',NULL,NULL), ('EQH','Thaddeus Fnordzzq','02120','MA','WH',NULL,NULL),
  ('EQH','OPEN','02112','MA','WH',NULL,NULL);
CREATE TABLE ssdb_integration.lr_strategy.assign_t (status TEXT, source TEXT, wholesaler TEXT, kept TEXT, role TEXT, assigned_states TEXT);
INSERT INTO ssdb_integration.lr_strategy.assign_t VALUES
  ('EDITED','CRBG','Quillzzq, Fenwick','Y','WH','MA'), ('DEFAULT','CRBG','Marshzzq, Odalys','Y','WH','MA'), ('EDITED','CRBG','Nestzzq, Wren','Y','WH','NH'),
  ('EDITED','CRBG','Brindlezzq, Marguerite','Y','WIFI','MA NH VT'), ('EDITED','EQH','Thaddeus Fnordzzq','Y','NATIONAL','MA'),
  ('DEFAULT','CRBG','Outsiderzzq, Ned','N',NULL,NULL), ('DEFAULT','CRBG','Valezzq, Ivo','N',NULL,NULL);
CREATE TABLE ssdb_integration.lr_strategy.hk_t (source TEXT, holder_id TEXT, holder_n INTEGER);
INSERT INTO ssdb_integration.lr_strategy.hk_t SELECT source, UUID_STRING('6ba7b810-9dad-11d1-80b4-00c04fd430c8', nm), n
FROM (VALUES ('CRBG','QUILLZZQ, FENWICK',10), ('CRBG','MARSHZZQ, ODALYS',11), ('CRBG','NESTZZQ, WREN',12), ('CRBG','BRINDLEZZQ, MARGUERITE',20),
             ('EQH','THADDEUS FNORDZZQ',30), ('CRBG','OUTSIDERZZQ, NED',40), ('CRBG','VALEZZQ, IVO',41)) v(source, nm, n);
CREATE TABLE ssdb_integration.lr_strategy.gap_t (scenario TEXT, est_source TEXT, zip_code TEXT, state TEXT, new_dist TEXT, mm_opp DOUBLE, channel TEXT,
  assigned TEXT, class TEXT, n_holders INTEGER, holders TEXT);
INSERT INTO ssdb_integration.lr_strategy.gap_t VALUES
  ('CA1','CRBG','02101','MA','WH',100,'WH','R10 R11','COVERED',1,'R10'),
  ('CA1','EQH','02101','MA','WH',90,'WH','R10 R11','COVERED',1,'R10'),
  ('CA1','CRBG','02102','MA','WH',400,'WH','R10 R11','COVERED',1,'R11'),
  ('CA1','CRBG','02102','MA','FI',40,'REGIONAL','R20','GAP (HELD TODAY)',0,NULL),
  ('CA1','CRBG','02103','MA','WH',300,' wh ','R10 R11','GAP (UNHELD)',0,NULL),
  ('CA1','CRBG','02104','MA','WH',200,'WH','R10 R11','OVERLAP',2,'R10 R11'),
  ('CA1','CRBG','02105','MA','WH',50,'WH','R10 R11','HELD BY ANOTHER',1,'R20'),
  ('CA1','CRBG','02110','NH','WH',60,'WH','R12','COVERED',1,'R12'),
  ('CA1','EQH','2112','MA','WH',70,'WH','R10 R11','GAP (UNHELD)',0,NULL),
  ('CA1','CRBG','02120','MA','NATIONAL (CHASE)',300,'NATIONAL','R30','COVERED',1,'R30'),
  ('CA1','CRBG','02120','MA','WELLS FI',200,'NATIONAL','R30','COVERED',1,'R30'),
  ('CA1','EQH','02120','MA','NATIONAL (CHASE)',450,'NATIONAL','R30','COVERED',1,'R30'),
  ('CA1','CRBG','02140','VT','WH',40,'OPEN',NULL,'OPEN SEAT UNHELD',0,NULL),
  ('CA1','CRBG','02141','CT','WELLS FI',15,'OPEN',NULL,'OPEN SEAT UNHELD',0,NULL),
  ('CA1','CRBG','02141','CT','NATIONAL (CHASE)',5,'OPEN',NULL,'OPEN SEAT UNHELD',0,NULL),
  ('CA1','CRBG','02142','CT','FI',25,'OPEN',NULL,'OPEN SEAT UNHELD',0,NULL);
CREATE TABLE ssdb_integration.lr_strategy.person_t (scenario TEXT, est_source TEXT, holder TEXT, source TEXT, role TEXT, assigned_states TEXT);
INSERT INTO ssdb_integration.lr_strategy.person_t SELECT 'CA1', e, h, s, r, a
FROM (VALUES ('CRBG'), ('EQH')) es(e)
CROSS JOIN (VALUES ('R10','CRBG','WH','MA'), ('R11','CRBG','WH','MA'), ('R12','CRBG','WH','NH'), ('R20','CRBG','WIFI','MA NH VT'),
                   ('R30','EQH','NATIONAL','MA'), ('R41','CRBG','WIFI','VT'), ('R13','CRBG','WH',NULL)) p(h, s, r, a);
CREATE TABLE ssdb_integration.lr_strategy.crbg_t (channel TEXT, agent TEXT, ad TEXT, city TEXT, st TEXT, postal TEXT, mobile_number TEXT);
INSERT INTO ssdb_integration.lr_strategy.crbg_t VALUES
  ('WH','Fenwick Quillzzq','1 Hidden St','Wrenzzq','MA','02201','555-0101'), ('FI','Fenwick Quillzzq','2 Hidden St','Fizzq','RI','02901','555-0102'),
  ('IFA','MARSHZZQ,  ODALYS','3 Hidden St','Marshtownzzq','MA','2301','555-0103'), ('EDJ','Odalys Marshzzq','3b Hidden St','Aardzzq','MA','2302','555-0104'),
  ('FI','Marguerite' || chr(160) || 'Brindlezzq','4 Hidden St','Brindtonzzq','NH','03101-4455','555-0105');
CREATE TABLE ssdb_integration.lr_strategy.eqh_t (manager TEXT, wh TEXT, address1 TEXT, address2 TEXT, home_city TEXT, home_state TEXT, postal INTEGER);
INSERT INTO ssdb_integration.lr_strategy.eqh_t VALUES
  ('Mgrzzq','Fnordzzq, Thaddeus','5 Hidden Rd',NULL,'Fnordhamzzq','MA',2134), ('Mgrzzq','FENWICK QUILLZZQ','6 Hidden Rd',NULL,'Wrongzzq','XX',99999);
SQL
}

# the script under test ($1) as DuckDB runs it: $2 scenario text, $3 layout channels, $4 city_tbl text, $5 the city table object
script() {
  sed -e "s/^SET drop_tbl = (\(.*\));\$/CREATE OR REPLACE TABLE drop_var AS \1;/" -e "s/IDENTIFIER([\$]drop_tbl)/$L.${DROPT:-tmp_l_none}/" \
      -e "s/^SET work_tbl = (\(.*\));\$/CREATE OR REPLACE TABLE work_var AS \1;/" -e "s/IDENTIFIER([\$]work_tbl)/$L.${WORKT:-td_layout}/g" \
      -e "s|LISTAGG(\(DISTINCT \)\{0,1\}\([a-z_]*\), '\([^']*\)') WITHIN GROUP (ORDER BY \([a-z_, ]*\))|string_agg(\1\2, '\3' ORDER BY \4)|g" \
      -e "s/\\\\\\\\s+', ' ')/\\\\s+', ' ', 'g')/g" -e '/^use /d' -e '/^SET /d' -e 's/TEMPORARY TABLE/TABLE/' \
      -e "s/^WITH\$/CREATE OR REPLACE TABLE full_result AS WITH/" \
      -e "s/ssdb_integration[.]information_schema[.]columns/information_schema.columns/" -e "s/[\$]base_scenario/'${BASE:-CA1}'/g" \
      -e "s/LATERAL SPLIT_TO_TABLE(\(c\.[a-z_]*\), ' ') p/LATERAL (SELECT unnest(string_split(\1, ' ')) AS value) p/" \
      -e "s/[\$]scenario/'$2'/g" -e "s/[\$]layout_channels/'$3'/g" -e "s/[\$]city_tbl/'$4'/g" -e "s/[\$]counted_source/'${CS:-CRBG}'/g" -e "s/IDENTIFIER([\$]city_src)/$5/" \
      -e "s/IDENTIFIER([\$]terr_tbl)/$L.terr_t/g" -e "s/IDENTIFIER([\$]gap_tbl)/$L.gap_t/g" -e "s/IDENTIFIER([\$]person_tbl)/$L.person_t/g" \
      -e "s/IDENTIFIER([\$]assign_tbl)/$L.assign_t/g" -e "s/IDENTIFIER([\$]holder_tbl)/$L.hk_t/g" -e "s/IDENTIFIER([\$]crbg_addr_tbl)/$L.crbg_t/g" \
      -e "s/IDENTIFIER([\$]eqh_addr_tbl)/$L.eqh_t/g" -e "s/IDENTIFIER([\$]layout_tbl)/$L.td_layout/g" -e "s/[\$]layout_tbl/'$L.td_layout'/g" "$1"
}

# what a run prints: the columns, the rows ($1 a WHERE on TD_LAYOUT), the masked result and whether anything in it is a fake name, city or ZIP
probes() {
cat <<SQL
CREATE MACRO hm(c, s, z) AS CASE WHEN c IS NULL AND s IS NULL AND z IS NULL THEN '-' ELSE concat_ws('/', COALESCE(c, '~'), COALESCE(s, '~'), COALESCE(z, '~')) END;
CREATE MACRO d(x) AS COALESCE(CAST(x AS VARCHAR), '-');
SELECT 'COLS|' || string_agg(column_name, ',' ORDER BY column_index) FROM duckdb_columns() WHERE table_name = 'td_layout';
SELECT 'SCN|' || COUNT(*) || '|' || COUNT(scenario) || '|' || COALESCE(string_agg(DISTINCT scenario, ','), '-') FROM $L.td_layout WHERE $1;
SELECT 'ROW|' || concat_ws('|', layout_channel, original_source, territory_zip, d(territory_state), d(original_whslr_nm),
  hm(original_home_city, original_home_state, original_home_zip), d(resolved_source), d(resolved_wholesaler),
  hm(resolved_home_city, resolved_home_state, resolved_home_zip), resolved_status, CAST(mm_opp AS BIGINT),
  d(counted_source) || ':' || CAST(counted_estimate AS BIGINT), d(original_wh_whslr), hm(original_wh_home_city, original_wh_home_state, original_wh_home_zip),
  d(original_fi_whslr), hm(original_fi_home_city, original_fi_home_state, original_fi_home_zip), d(territory_city),
  concat_ws('/', CAST(mm_opp_national_chase AS BIGINT), CAST(mm_opp_wells_wh AS BIGINT), CAST(mm_opp_wells_fi AS BIGINT), CAST(mm_opp_wh AS BIGINT), CAST(mm_opp_fi AS BIGINT)),
  d(subchannels), d(changed_vs_base), d(base_resolved_wholesaler))
FROM $L.td_layout WHERE $1
ORDER BY layout_channel, original_source, territory_zip;
SELECT 'DUP|' || (COUNT(*) - COUNT(DISTINCT (scenario, original_source, territory_zip, layout_channel))) FROM $L.td_layout WHERE $1;
SELECT 'SUMDIFF|' || COUNT(*) FROM $L.td_layout WHERE $1 AND abs(mm_opp - (mm_opp_national_chase + mm_opp_wells_wh + mm_opp_wells_fi + mm_opp_wh + mm_opp_fi)) > 0.000001;
SELECT 'RESCOLS|' || string_agg(column_name, ',' ORDER BY column_index) FROM duckdb_columns() WHERE table_name = 'full_result';
SELECT 'RES|' || concat_ws('|', d(scenario), section, d(layout_channel), d(source), item, d(n), d(n_zips), d(CAST(round(mm_opp) AS BIGINT)), d(CAST(round(pct) AS BIGINT)), must_be_zero)
FROM full_result ORDER BY scenario, section, layout_channel, source, item;
SELECT 'MASK|' || COUNT(*) FROM full_result f WHERE regexp_matches(CAST(f AS VARCHAR), 'zzq|0220|0290|0230|0310|02134', 'i');
SQL
}

# the export file on the same TD_LAYOUT: $1 a name, $2 the layout channel text.  Prints rows and columns, the first column, and for the blank one the first 5 and last 2 keys
export_probe() {
  sed -e '/^use /d' -e '/^SET /d' -e "s/IDENTIFIER([\$]layout_tbl)/$L.td_layout/" -e "s/[\$]layout_channel/'$2'/g" -e "s/[\$]scenario/'${3:-}'/g" \
      -e "s/^SELECT \(.*\) FROM /CREATE TABLE export_$1 AS SELECT \1 FROM /" "$EXPORT_SQL"
  echo "SELECT 'EXPORT_$1|' || (SELECT COUNT(*) FROM export_$1) || '|' || (SELECT COUNT(*) FROM duckdb_columns() WHERE table_name = 'export_$1');"
  echo "SELECT 'EXPORT_${1}1|' || (SELECT column_name FROM duckdb_columns() WHERE table_name = 'export_$1' ORDER BY column_index LIMIT 1);"
  [ "$1" != ALL ] || cat <<SQL
SELECT 'EXPORT_ALLFIRST|' || string_agg(k, ',' ORDER BY r) FROM (SELECT concat_ws(':', #1, layout_channel, territory_state, territory_zip, original_source) AS k, rowid AS r FROM export_ALL ORDER BY rowid LIMIT 5);
SELECT 'EXPORT_ALLLAST|' || string_agg(k, ',' ORDER BY r) FROM (SELECT concat_ws(':', #1, layout_channel, territory_state, territory_zip, original_source) AS k, rowid AS r FROM export_ALL ORDER BY rowid DESC LIMIT 2);
SQL
}

# adds the subchannel amounts and SUBCHANNELS to the ROW lines of a want file ($2) from the hand-worked table $1: lines layout channel|source|ZIP|chase|wells WH|wells FI|WH|FI
subs() {
  awk -F'|' -v mapf="$1" 'BEGIN { split("NATIONAL_CHASE WELLS_WH WELLS_FI WH FI", nm, " ")
      while ((getline l < mapf) > 0) { split(l, a, "|"); m[a[1] "|" a[2] "|" a[3]] = l } }
    $1 == "ROW" { split(m[$2 "|" $3 "|" $4], a, "|"); s = ""; names = ""
      for (i = 1; i <= 5; i++) { v = (a[i + 3] == "" ? 0 : a[i + 3]); s = s (i > 1 ? "/" : "") v; if (v != 0) names = names (names == "" ? "" : " ") nm[i] }
      print $0 "|" s "|" (names == "" ? "-" : names) "|N|" $9; next }
    { print }' "$2"
}

# one run: $1 name, $2 script file, $3 scenario, $4 layout channels, $5 city_tbl text, $6 extra SQL after the fixture, $7 WHERE for the rows, $8 the WANT file, $9 1 to add the export
check() {
  cobj=$L.tmp_l_city0; [ -z "$5" ] || cobj=$L.city_t
  if ! { fixture; echo "$6"; script "$2" "$3" "$4" "$5" "$cobj"; probes "$7"; [ "$9" != 1 ] || { export_probe ALL ''; export_probe WH ' wh '; }; } \
       | duckdb -bail -noheader -list > "$tmp/got" 2> "$tmp/err"; then
    echo "09_layout_test: $1: DuckDB error"; cat "$tmp/err"; exit 1
  fi
  if ! cmp -s "$tmp/got" "$8"; then
    echo "09_layout_test: $1: got (< is got, > is want):"; diff "$tmp/got" "$8" || true; exit 1
  fi
  echo "09_layout_test: $1 ok"
}

EXTRA="
CREATE TABLE $L.city_t (zip_code TEXT, city TEXT);
INSERT INTO $L.city_t VALUES ('02101','Cityzzq0'), ('02101','Cityzzq'), ('2102','Cityzzq2'), ('02103','  '), ('02110','Cityzzq3');
INSERT INTO $L.terr_t VALUES ('EQH','Dupzzq, Dee','02101','MA','WH',NULL,NULL), ('CRBG','Brindlezzq, Marguerite','02180','MA','FI',NULL,NULL);
INSERT INTO $L.person_t VALUES ('CA2','CRBG','R10','CRBG','WH','NH');
INSERT INTO $L.hk_t SELECT 'CRBG', UUID_STRING('6ba7b810-9dad-11d1-80b4-00c04fd430c8', 'GHOSTZZQ, GIL'), 98;
INSERT INTO $L.gap_t VALUES
  ('CA1','CRBG','02160','MA','WH',10,'WH','R98','COVERED',1,'R98'), ('CA1','CRBG','02161','MA','WH',7,'WH','R99','COVERED',1,'R99'),
  ('CA1','CRBG','02160','MA','WELLS WH',4,'WH','R98','COVERED',1,'R98'), ('CA1','CRBG','02161','MA','OTHERZZQ',3,'WH','R99','COVERED',1,'R99'),
  ('CA1','EQH','02104','MA','WH',5,'WH','R11','COVERED',1,'R11'),
  ('CA1','CRBG','02170','MA','WH',30,'WH','R41 R30','COVERED',0,NULL);"
XROWS="territory_zip IN ('02101','02104','02106','02110','02160','02161','02170','02180')"

# ---------- the answers
# the shorthand of the rows: name|home of the original WH or FI holder (rX), "-|-" none
rQ="$Q|$QW"; rM="$M|$MH"; rN="$N|-"; rO="$O|-"; rB="$B|$BH"; rT="$T|$TH"; rQF="$Q|$QF"; rQM="$QM|$QMH"; nil='-|-'
cat > "$tmp/want_main0" <<EOF
COLS|$COLS
SCN|49|49|CA1
ROW|NATIONAL|CRBG|02101|MA|$rB|EQH|$T|$TH|ASSIGNED|0|CRBG:0|$rQ|$rB|-
ROW|NATIONAL|CRBG|02102|MA|$rM|EQH|$T|$TH|ASSIGNED|0|CRBG:0|$rM|$nil|-
ROW|NATIONAL|CRBG|02103|MA|$rQ|EQH|$T|$TH|ASSIGNED|0|CRBG:0|$rQ|$nil|-
ROW|NATIONAL|CRBG|02104|MA|$rQ|EQH|$T|$TH|ASSIGNED|0|CRBG:0|$rQ|$nil|-
ROW|NATIONAL|CRBG|02105|MA|$rQ|EQH|$T|$TH|ASSIGNED|0|CRBG:0|$rQ|$nil|-
ROW|NATIONAL|CRBG|02106|MA|$rQM|EQH|$T|$TH|ASSIGNED|0|CRBG:0|$rQM|$nil|-
ROW|NATIONAL|CRBG|02107|MA|$rM|EQH|$T|$TH|ASSIGNED|0|CRBG:0|$rM|$nil|-
ROW|NATIONAL|CRBG|02108|MA|$rO|EQH|$T|$TH|ASSIGNED|0|CRBG:0|$rO|$nil|-
ROW|NATIONAL|CRBG|02109|VT|$rO|-|-|-|OPEN|0|CRBG:0|$rO|$nil|-
ROW|NATIONAL|CRBG|02110|NH|$rN|-|-|-|OPEN|0|CRBG:0|$rN|$nil|-
ROW|NATIONAL|CRBG|02111|NH|$rN|-|-|-|OPEN|0|CRBG:0|$rN|$nil|-
ROW|NATIONAL|CRBG|02120|MA|$rB|EQH|$T|$TH|ASSIGNED|500|CRBG:500|$rQ|$rB|-
ROW|NATIONAL|CRBG|02130|MA|$rQF|EQH|$T|$TH|ASSIGNED|0|CRBG:0|$rB|$rQF|-
ROW|NATIONAL|CRBG|02141|CT|$nil|-|-|-|OPEN|20|CRBG:20|$nil|$nil|-
ROW|NATIONAL|EQH|02101|MA|$rT|EQH|$T|$TH|ASSIGNED|0|CRBG:0|$rT|$nil|-
ROW|NATIONAL|EQH|02120|MA|$rT|EQH|$T|$TH|ASSIGNED|450|CRBG:0|$rT|$nil|-
ROW|REGIONAL|CRBG|02101|MA|$rB|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rQ|$rB|-
ROW|REGIONAL|CRBG|02102|MA|$rM|CRBG|$B|$BH|ASSIGNED|40|CRBG:40|$rM|$nil|-
ROW|REGIONAL|CRBG|02103|MA|$rQ|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rQ|$nil|-
ROW|REGIONAL|CRBG|02104|MA|$rQ|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rQ|$nil|-
ROW|REGIONAL|CRBG|02105|MA|$rQ|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rQ|$nil|-
ROW|REGIONAL|CRBG|02106|MA|$rQM|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rQM|$nil|-
ROW|REGIONAL|CRBG|02107|MA|$rM|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rM|$nil|-
ROW|REGIONAL|CRBG|02108|MA|$rO|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rO|$nil|-
ROW|REGIONAL|CRBG|02109|VT|$rO|$SS|$SB|-|SHARED NOT SPLIT|0|CRBG:0|$rO|$nil|-
ROW|REGIONAL|CRBG|02110|NH|$rN|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rN|$nil|-
ROW|REGIONAL|CRBG|02111|NH|$rN|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rN|$nil|-
ROW|REGIONAL|CRBG|02120|MA|$rB|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rQ|$rB|-
ROW|REGIONAL|CRBG|02130|MA|$rQF|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rB|$rQF|-
ROW|REGIONAL|CRBG|02142|CT|$nil|-|-|-|OPEN|25|CRBG:25|$nil|$nil|-
ROW|REGIONAL|EQH|02101|MA|$rT|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rT|$nil|-
ROW|REGIONAL|EQH|02120|MA|$rT|CRBG|$B|$BH|ASSIGNED|0|CRBG:0|$rT|$nil|-
ROW|WH|CRBG|02101|MA|$rQ|CRBG|$Q|$QW|HELD|100|CRBG:100|$rQ|$rB|-
ROW|WH|CRBG|02102|MA|$rM|CRBG|$M|$MH|HELD|400|CRBG:400|$rM|$nil|-
ROW|WH|CRBG|02103|MA|$rQ|$SS|$SH|-|SHARED NOT SPLIT|300|CRBG:300|$rQ|$nil|-
ROW|WH|CRBG|02104|MA|$rQ|$SS|$SH|-|SHARED NOT SPLIT|200|CRBG:200|$rQ|$nil|-
ROW|WH|CRBG|02105|MA|$rQ|$SS|$SH|-|SHARED NOT SPLIT|50|CRBG:50|$rQ|$nil|-
ROW|WH|CRBG|02106|MA|$rQM|$SS|$SH|-|SHARED NOT SPLIT|0|CRBG:0|$rQM|$nil|-
ROW|WH|CRBG|02107|MA|$rM|CRBG|$M|$MH|HELD|0|CRBG:0|$rM|$nil|-
ROW|WH|CRBG|02108|MA|$rO|$SS|$SH|-|SHARED NOT SPLIT|0|CRBG:0|$rO|$nil|-
ROW|WH|CRBG|02109|VT|$rO|-|-|-|OPEN|0|CRBG:0|$rO|$nil|-
ROW|WH|CRBG|02110|NH|$rN|CRBG|$N|-|ASSIGNED|60|CRBG:60|$rN|$nil|-
ROW|WH|CRBG|02111|NH|$rN|CRBG|$N|-|ASSIGNED|0|CRBG:0|$rN|$nil|-
ROW|WH|CRBG|02120|MA|$rQ|CRBG|$Q|$QW|HELD|0|CRBG:0|$rQ|$rB|-
ROW|WH|CRBG|02130|MA|$rB|$SS|$SH|-|SHARED NOT SPLIT|0|CRBG:0|$rB|$rQF|-
ROW|WH|CRBG|02140|VT|$nil|-|-|-|OPEN|40|CRBG:40|$nil|$nil|-
ROW|WH|EQH|02101|MA|$rT|CRBG|$Q|$QW|HELD|90|CRBG:0|$rT|$nil|-
ROW|WH|EQH|02112|MA|$nil|$SS|$SH|-|SHARED NOT SPLIT|70|CRBG:0|$nil|$nil|-
ROW|WH|EQH|02120|MA|$rT|CRBG|$Q|$QW|HELD|0|CRBG:0|$rT|$nil|-
DUP|0
SUMDIFF|0
RESCOLS|$RESCOLS
RES|CA1|CHANGED|ALL|CRBG|CHANGED_VS_BASE N|49|17|1735|100|0
RES|CA1|CHANGED|NATIONAL|CRBG|CHANGED_VS_BASE N|16|14|520|100|0
RES|CA1|CHANGED|REGIONAL|CRBG|CHANGED_VS_BASE N|16|14|65|100|0
RES|CA1|CHANGED|WH|CRBG|CHANGED_VS_BASE N|17|15|1150|100|0
RES|CA1|CHECK|-|-|MM_OPP NOT THE SUM OF THE SUBCHANNELS|0|-|-|-|1
RES|CA1|CHECK|-|-|NO city_tbl: TERRITORY_CITY IS NULL ON EVERY ROW (INFORMATION)|1|-|-|-|0
RES|CA1|CHECK|-|-|RESOLVED KEY WITH NO NAME|0|-|-|-|1
RES|CA1|CHECK|-|-|ROW TWICE AT THE GRAIN (SCENARIO, ORIGINAL_SOURCE, TERRITORY_ZIP, LAYOUT_CHANNEL)|0|-|-|-|1
RES|CA1|CHECK|-|-|ROWS WITH ANOTHER COUNTED_SOURCE THAN SET counted_source (BUILD THE SCENARIO AGAIN)|0|-|-|-|1
RES|CA1|CHECK|-|-|SCENARIO MISMATCH: SET [CA1] GAP TABLE [CA1]|0|-|-|-|1
RES|CA1|CHECK|-|-|SCENARIO MISMATCH: SET [CA1] PERSON TABLE [CA1]|0|-|-|-|1
RES|CA1|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL ALL|0|-|-|-|1
RES|CA1|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL NATIONAL|0|-|-|-|1
RES|CA1|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL REGIONAL|0|-|-|-|1
RES|CA1|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL WH|0|-|-|-|1
RES|CA1|CHECK|-|-|TD_GAP_PERSON ROWS OF ANOTHER SCENARIO|0|-|-|-|1
RES|CA1|CHECK|-|-|TD_LAYOUT HAD OTHER COLUMNS AND WAS MADE AGAIN: THE OTHER SCENARIOS ARE GONE, BUILD THEM AGAIN (INFORMATION)|0|-|-|-|0
RES|CA1|CHECK|-|-|TD_LAYOUT HAS NO ROWS OF THE SCENARIO|0|-|-|-|1
RES|CA1|CHECK|-|-|ZIP X LAYOUT CHANNEL WITH TWO RESOLVED VALUES ACROSS SOURCES|0|-|-|-|1
RES|CA1|CHECK|-|-|ZIP X TERRITORY CHANNEL WITH 2 OR MORE HOLDERS (INFORMATION)|1|-|-|-|0
RES|CA1|CITY|NATIONAL|CRBG|TERRITORY_CITY FILLED (PCT OF ROWS)|0|-|-|0|0
RES|CA1|CITY|NATIONAL|EQH|TERRITORY_CITY FILLED (PCT OF ROWS)|0|-|-|0|0
RES|CA1|CITY|REGIONAL|CRBG|TERRITORY_CITY FILLED (PCT OF ROWS)|0|-|-|0|0
RES|CA1|CITY|REGIONAL|EQH|TERRITORY_CITY FILLED (PCT OF ROWS)|0|-|-|0|0
RES|CA1|CITY|WH|CRBG|TERRITORY_CITY FILLED (PCT OF ROWS)|0|-|-|0|0
RES|CA1|CITY|WH|EQH|TERRITORY_CITY FILLED (PCT OF ROWS)|0|-|-|0|0
RES|CA1|COUNTED|ALL|CRBG|SUM COUNTED_ESTIMATE|-|-|1735|-|0
RES|CA1|COUNTED|ALL|CRBG|TD_GAP_CELL TOTAL|-|-|1735|-|0
RES|CA1|COUNTED|NATIONAL|CRBG|SUM COUNTED_ESTIMATE|-|-|520|-|0
RES|CA1|COUNTED|NATIONAL|CRBG|TD_GAP_CELL TOTAL|-|-|520|-|0
RES|CA1|COUNTED|REGIONAL|CRBG|SUM COUNTED_ESTIMATE|-|-|65|-|0
RES|CA1|COUNTED|REGIONAL|CRBG|TD_GAP_CELL TOTAL|-|-|65|-|0
RES|CA1|COUNTED|WH|CRBG|SUM COUNTED_ESTIMATE|-|-|1150|-|0
RES|CA1|COUNTED|WH|CRBG|TD_GAP_CELL TOTAL|-|-|1150|-|0
RES|CA1|HOME|NATIONAL|CRBG|ORIGINAL HOME FOUND (PCT OF ROWS WITH AN ORIGINAL)|9|-|-|69|0
RES|CA1|HOME|NATIONAL|CRBG|RESOLVED HOME FOUND (PCT OF ROWS WITH ONE RESOLVED PERSON)|10|-|-|100|0
RES|CA1|HOME|NATIONAL|EQH|ORIGINAL HOME FOUND (PCT OF ROWS WITH AN ORIGINAL)|2|-|-|100|0
RES|CA1|HOME|NATIONAL|EQH|RESOLVED HOME FOUND (PCT OF ROWS WITH ONE RESOLVED PERSON)|2|-|-|100|0
RES|CA1|HOME|REGIONAL|CRBG|ORIGINAL HOME FOUND (PCT OF ROWS WITH AN ORIGINAL)|9|-|-|69|0
RES|CA1|HOME|REGIONAL|CRBG|RESOLVED HOME FOUND (PCT OF ROWS WITH ONE RESOLVED PERSON)|12|-|-|100|0
RES|CA1|HOME|REGIONAL|EQH|ORIGINAL HOME FOUND (PCT OF ROWS WITH AN ORIGINAL)|2|-|-|100|0
RES|CA1|HOME|REGIONAL|EQH|RESOLVED HOME FOUND (PCT OF ROWS WITH ONE RESOLVED PERSON)|2|-|-|100|0
RES|CA1|HOME|WH|CRBG|ORIGINAL HOME FOUND (PCT OF ROWS WITH AN ORIGINAL)|9|-|-|69|0
RES|CA1|HOME|WH|CRBG|RESOLVED HOME FOUND (PCT OF ROWS WITH ONE RESOLVED PERSON)|4|-|-|67|0
RES|CA1|HOME|WH|EQH|ORIGINAL HOME FOUND (PCT OF ROWS WITH AN ORIGINAL)|2|-|-|100|0
RES|CA1|HOME|WH|EQH|RESOLVED HOME FOUND (PCT OF ROWS WITH ONE RESOLVED PERSON)|2|-|-|100|0
RES|CA1|PEOPLE|NATIONAL|CRBG|DISTINCT ORIGINALS|6|-|-|-|0
RES|CA1|PEOPLE|NATIONAL|CRBG|DISTINCT RESOLVED|1|-|-|-|0
RES|CA1|PEOPLE|NATIONAL|EQH|DISTINCT ORIGINALS|1|-|-|-|0
RES|CA1|PEOPLE|NATIONAL|EQH|DISTINCT RESOLVED|1|-|-|-|0
RES|CA1|PEOPLE|REGIONAL|CRBG|DISTINCT ORIGINALS|6|-|-|-|0
RES|CA1|PEOPLE|REGIONAL|CRBG|DISTINCT RESOLVED|2|-|-|-|0
RES|CA1|PEOPLE|REGIONAL|EQH|DISTINCT ORIGINALS|1|-|-|-|0
RES|CA1|PEOPLE|REGIONAL|EQH|DISTINCT RESOLVED|1|-|-|-|0
RES|CA1|PEOPLE|WH|CRBG|DISTINCT ORIGINALS|6|-|-|-|0
RES|CA1|PEOPLE|WH|CRBG|DISTINCT RESOLVED|4|-|-|-|0
RES|CA1|PEOPLE|WH|EQH|DISTINCT ORIGINALS|1|-|-|-|0
RES|CA1|PEOPLE|WH|EQH|DISTINCT RESOLVED|2|-|-|-|0
RES|CA1|ROWS|NATIONAL|CRBG|ROWS|14|14|-|-|0
RES|CA1|ROWS|NATIONAL|EQH|ROWS|2|2|-|-|0
RES|CA1|ROWS|REGIONAL|CRBG|ROWS|14|14|-|-|0
RES|CA1|ROWS|REGIONAL|EQH|ROWS|2|2|-|-|0
RES|CA1|ROWS|WH|CRBG|ROWS|14|14|-|-|0
RES|CA1|ROWS|WH|EQH|ROWS|3|3|-|-|0
RES|CA1|SETTINGS|-|-|BASE_SCENARIO: CA1 (IN TD_LAYOUT)|-|-|-|-|0
RES|CA1|SETTINGS|-|-|LAYOUT_CHANNELS: NATIONAL WH REGIONAL|-|-|-|-|0
RES|CA1|SETTINGS|-|-|SCENARIO: CA1|-|-|-|-|0
RES|CA1|STATUS|NATIONAL|CRBG|ASSIGNED|10|10|500|96|0
RES|CA1|STATUS|NATIONAL|CRBG|OPEN|4|4|20|4|0
RES|CA1|STATUS|NATIONAL|EQH|ASSIGNED|2|2|450|100|0
RES|CA1|STATUS|REGIONAL|CRBG|ASSIGNED|12|12|40|62|0
RES|CA1|STATUS|REGIONAL|CRBG|OPEN|1|1|25|38|0
RES|CA1|STATUS|REGIONAL|CRBG|SHARED NOT SPLIT|1|1|0|0|0
RES|CA1|STATUS|REGIONAL|EQH|ASSIGNED|2|2|0|-|0
RES|CA1|STATUS|WH|CRBG|ASSIGNED|2|2|60|5|0
RES|CA1|STATUS|WH|CRBG|HELD|4|4|500|43|0
RES|CA1|STATUS|WH|CRBG|OPEN|2|2|40|3|0
RES|CA1|STATUS|WH|CRBG|SHARED NOT SPLIT|6|6|550|48|0
RES|CA1|STATUS|WH|EQH|HELD|2|2|90|56|0
RES|CA1|STATUS|WH|EQH|SHARED NOT SPLIT|1|1|70|44|0
RES|CA1|SUBCHANNEL|NATIONAL|CRBG|NATIONAL_CHASE|-|2|305|-|0
RES|CA1|SUBCHANNEL|NATIONAL|CRBG|WELLS_FI|-|2|215|-|0
RES|CA1|SUBCHANNEL|NATIONAL|EQH|NATIONAL_CHASE|-|1|450|-|0
RES|CA1|SUBCHANNEL|REGIONAL|CRBG|FI|-|2|65|-|0
RES|CA1|SUBCHANNEL|WH|CRBG|WH|-|7|1150|-|0
RES|CA1|SUBCHANNEL|WH|EQH|WH|-|2|160|-|0
MASK|0
EXPORT_ALL|49|35
EXPORT_ALL1|scenario
EXPORT_ALLFIRST|CA1:NATIONAL:CT:02141:CRBG,CA1:NATIONAL:MA:02101:CRBG,CA1:NATIONAL:MA:02101:EQH,CA1:NATIONAL:MA:02102:CRBG,CA1:NATIONAL:MA:02103:CRBG
EXPORT_ALLLAST|CA1:WH:VT:02109:CRBG,CA1:WH:VT:02140:CRBG
EXPORT_WH|17|35
EXPORT_WH1|scenario
EOF

cat > "$tmp/want_mismatch" <<EOF
COLS|$COLS
SCN|0|0|-
DUP|0
SUMDIFF|0
RESCOLS|$RESCOLS
RES|CA2|CHECK|-|-|MM_OPP NOT THE SUM OF THE SUBCHANNELS|0|-|-|-|1
RES|CA2|CHECK|-|-|NO city_tbl: TERRITORY_CITY IS NULL ON EVERY ROW (INFORMATION)|1|-|-|-|0
RES|CA2|CHECK|-|-|RESOLVED KEY WITH NO NAME|0|-|-|-|1
RES|CA2|CHECK|-|-|ROW TWICE AT THE GRAIN (SCENARIO, ORIGINAL_SOURCE, TERRITORY_ZIP, LAYOUT_CHANNEL)|0|-|-|-|1
RES|CA2|CHECK|-|-|ROWS WITH ANOTHER COUNTED_SOURCE THAN SET counted_source (BUILD THE SCENARIO AGAIN)|0|-|-|-|1
RES|CA2|CHECK|-|-|SCENARIO MISMATCH: SET [CA2] GAP TABLE [CA1]|1|-|-|-|1
RES|CA2|CHECK|-|-|SCENARIO MISMATCH: SET [CA2] PERSON TABLE [CA1]|1|-|-|-|1
RES|CA2|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL ALL|1|-|-|-|1
RES|CA2|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL NATIONAL|1|-|-|-|1
RES|CA2|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL REGIONAL|1|-|-|-|1
RES|CA2|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL WH|1|-|-|-|1
RES|CA2|CHECK|-|-|TD_GAP_PERSON ROWS OF ANOTHER SCENARIO|14|-|-|-|1
RES|CA2|CHECK|-|-|TD_LAYOUT HAD OTHER COLUMNS AND WAS MADE AGAIN: THE OTHER SCENARIOS ARE GONE, BUILD THEM AGAIN (INFORMATION)|0|-|-|-|0
RES|CA2|CHECK|-|-|TD_LAYOUT HAS NO ROWS OF THE SCENARIO|1|-|-|-|1
RES|CA2|CHECK|-|-|ZIP X LAYOUT CHANNEL WITH TWO RESOLVED VALUES ACROSS SOURCES|0|-|-|-|1
RES|CA2|CHECK|-|-|ZIP X TERRITORY CHANNEL WITH 2 OR MORE HOLDERS (INFORMATION)|1|-|-|-|0
RES|CA2|COUNTED|ALL|CRBG|SUM COUNTED_ESTIMATE|-|-|0|-|0
RES|CA2|COUNTED|ALL|CRBG|TD_GAP_CELL TOTAL|-|-|1735|-|0
RES|CA2|COUNTED|NATIONAL|CRBG|SUM COUNTED_ESTIMATE|-|-|0|-|0
RES|CA2|COUNTED|NATIONAL|CRBG|TD_GAP_CELL TOTAL|-|-|520|-|0
RES|CA2|COUNTED|REGIONAL|CRBG|SUM COUNTED_ESTIMATE|-|-|0|-|0
RES|CA2|COUNTED|REGIONAL|CRBG|TD_GAP_CELL TOTAL|-|-|65|-|0
RES|CA2|COUNTED|WH|CRBG|SUM COUNTED_ESTIMATE|-|-|0|-|0
RES|CA2|COUNTED|WH|CRBG|TD_GAP_CELL TOTAL|-|-|1150|-|0
RES|CA2|SETTINGS|-|-|BASE_SCENARIO: CA1 (NOT IN TD_LAYOUT YET: CHANGED_VS_BASE BLANK)|-|-|-|-|0
RES|CA2|SETTINGS|-|-|LAYOUT_CHANNELS: NATIONAL WH REGIONAL|-|-|-|-|0
RES|CA2|SETTINGS|-|-|SCENARIO: CA2|-|-|-|-|0
MASK|0
EOF

cat > "$tmp/want_person" <<EOF
COLS|$COLS
SCN|0|0|-
DUP|0
SUMDIFF|0
RESCOLS|$RESCOLS
RES|CA1|CHECK|-|-|MM_OPP NOT THE SUM OF THE SUBCHANNELS|0|-|-|-|1
RES|CA1|CHECK|-|-|NO city_tbl: TERRITORY_CITY IS NULL ON EVERY ROW (INFORMATION)|1|-|-|-|0
RES|CA1|CHECK|-|-|RESOLVED KEY WITH NO NAME|0|-|-|-|1
RES|CA1|CHECK|-|-|ROW TWICE AT THE GRAIN (SCENARIO, ORIGINAL_SOURCE, TERRITORY_ZIP, LAYOUT_CHANNEL)|0|-|-|-|1
RES|CA1|CHECK|-|-|ROWS WITH ANOTHER COUNTED_SOURCE THAN SET counted_source (BUILD THE SCENARIO AGAIN)|0|-|-|-|1
RES|CA1|CHECK|-|-|SCENARIO MISMATCH: SET [CA1] GAP TABLE [CA1]|0|-|-|-|1
RES|CA1|CHECK|-|-|SCENARIO MISMATCH: SET [CA1] PERSON TABLE [CA2]|1|-|-|-|1
RES|CA1|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL ALL|1|-|-|-|1
RES|CA1|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL NATIONAL|1|-|-|-|1
RES|CA1|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL REGIONAL|1|-|-|-|1
RES|CA1|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL WH|1|-|-|-|1
RES|CA1|CHECK|-|-|TD_GAP_PERSON ROWS OF ANOTHER SCENARIO|14|-|-|-|1
RES|CA1|CHECK|-|-|TD_LAYOUT HAD OTHER COLUMNS AND WAS MADE AGAIN: THE OTHER SCENARIOS ARE GONE, BUILD THEM AGAIN (INFORMATION)|0|-|-|-|0
RES|CA1|CHECK|-|-|TD_LAYOUT HAS NO ROWS OF THE SCENARIO|1|-|-|-|1
RES|CA1|CHECK|-|-|ZIP X LAYOUT CHANNEL WITH TWO RESOLVED VALUES ACROSS SOURCES|0|-|-|-|1
RES|CA1|CHECK|-|-|ZIP X TERRITORY CHANNEL WITH 2 OR MORE HOLDERS (INFORMATION)|1|-|-|-|0
RES|CA1|COUNTED|ALL|CRBG|SUM COUNTED_ESTIMATE|-|-|0|-|0
RES|CA1|COUNTED|ALL|CRBG|TD_GAP_CELL TOTAL|-|-|1735|-|0
RES|CA1|COUNTED|NATIONAL|CRBG|SUM COUNTED_ESTIMATE|-|-|0|-|0
RES|CA1|COUNTED|NATIONAL|CRBG|TD_GAP_CELL TOTAL|-|-|520|-|0
RES|CA1|COUNTED|REGIONAL|CRBG|SUM COUNTED_ESTIMATE|-|-|0|-|0
RES|CA1|COUNTED|REGIONAL|CRBG|TD_GAP_CELL TOTAL|-|-|65|-|0
RES|CA1|COUNTED|WH|CRBG|SUM COUNTED_ESTIMATE|-|-|0|-|0
RES|CA1|COUNTED|WH|CRBG|TD_GAP_CELL TOTAL|-|-|1150|-|0
RES|CA1|SETTINGS|-|-|BASE_SCENARIO: CA1 (NOT IN TD_LAYOUT YET: CHANGED_VS_BASE BLANK)|-|-|-|-|0
RES|CA1|SETTINGS|-|-|LAYOUT_CHANNELS: NATIONAL WH REGIONAL|-|-|-|-|0
RES|CA1|SETTINGS|-|-|SCENARIO: CA1|-|-|-|-|0
MASK|0
EOF

# the hand-worked subchannel amounts (layout channel|source|ZIP|chase|wells WH|wells FI|WH|FI), every other ROW is 0
cat > "$tmp/subs_main" <<EOF
NATIONAL|CRBG|02120|300|0|200|0|0
NATIONAL|CRBG|02141|5|0|15|0|0
NATIONAL|EQH|02120|450|0|0|0|0
REGIONAL|CRBG|02102|0|0|0|0|40
REGIONAL|CRBG|02142|0|0|0|0|25
WH|CRBG|02101|0|0|0|100|0
WH|CRBG|02102|0|0|0|400|0
WH|CRBG|02103|0|0|0|300|0
WH|CRBG|02104|0|0|0|200|0
WH|CRBG|02105|0|0|0|50|0
WH|CRBG|02110|0|0|0|60|0
WH|CRBG|02140|0|0|0|40|0
WH|EQH|02101|0|0|0|90|0
WH|EQH|02112|0|0|0|70|0
EOF
cat > "$tmp/subs_extra" <<EOF
WH|CRBG|02101|0|0|0|100|0
WH|CRBG|02104|0|0|0|200|0
WH|CRBG|02110|0|0|0|60|0
WH|CRBG|02160|0|4|0|10|0
WH|CRBG|02161|0|0|0|7|0
WH|CRBG|02170|0|0|0|30|0
WH|EQH|02101|0|0|0|90|0
WH|EQH|02104|0|0|0|5|0
EOF
subs "$tmp/subs_main" "$tmp/want_main0" > "$tmp/want_main"

# blank SET scenario, the gap table holds CA1 only: the main answers, the SCENARIO setting says it was read
sed -e 's/^RES|CA1|SETTINGS|-|-|SCENARIO: CA1|/RES|CA1|SETTINGS|-|-|SCENARIO: CA1 (SET scenario blank, read from the gap table)|/' "$tmp/want_main" > "$tmp/want_blank"

# blank SET scenario, the gap table holds CA1 and CA2: a mismatch row for each table, no layout, nothing counted as another scenario
cat > "$tmp/want_blank2" <<EOF
COLS|$COLS
SCN|0|0|-
DUP|0
SUMDIFF|0
RESCOLS|$RESCOLS
RES|(NONE)|CHECK|-|-|MM_OPP NOT THE SUM OF THE SUBCHANNELS|0|-|-|-|1
RES|(NONE)|CHECK|-|-|NO city_tbl: TERRITORY_CITY IS NULL ON EVERY ROW (INFORMATION)|1|-|-|-|0
RES|(NONE)|CHECK|-|-|RESOLVED KEY WITH NO NAME|0|-|-|-|1
RES|(NONE)|CHECK|-|-|ROW TWICE AT THE GRAIN (SCENARIO, ORIGINAL_SOURCE, TERRITORY_ZIP, LAYOUT_CHANNEL)|0|-|-|-|1
RES|(NONE)|CHECK|-|-|ROWS WITH ANOTHER COUNTED_SOURCE THAN SET counted_source (BUILD THE SCENARIO AGAIN)|0|-|-|-|1
RES|(NONE)|CHECK|-|-|SCENARIO MISMATCH: SET scenario blank and the gap table holds [CA1, CA2]|1|-|-|-|1
RES|(NONE)|CHECK|-|-|SCENARIO MISMATCH: SET scenario blank and the person table holds [CA1]|1|-|-|-|1
RES|(NONE)|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL ALL|1|-|-|-|1
RES|(NONE)|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL NATIONAL|1|-|-|-|1
RES|(NONE)|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL REGIONAL|1|-|-|-|1
RES|(NONE)|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL WH|1|-|-|-|1
RES|(NONE)|CHECK|-|-|TD_GAP_PERSON ROWS OF ANOTHER SCENARIO|0|-|-|-|1
RES|(NONE)|CHECK|-|-|TD_LAYOUT HAD OTHER COLUMNS AND WAS MADE AGAIN: THE OTHER SCENARIOS ARE GONE, BUILD THEM AGAIN (INFORMATION)|0|-|-|-|0
RES|(NONE)|CHECK|-|-|TD_LAYOUT HAS NO ROWS OF THE SCENARIO|1|-|-|-|1
RES|(NONE)|CHECK|-|-|ZIP X LAYOUT CHANNEL WITH TWO RESOLVED VALUES ACROSS SOURCES|0|-|-|-|1
RES|(NONE)|CHECK|-|-|ZIP X TERRITORY CHANNEL WITH 2 OR MORE HOLDERS (INFORMATION)|1|-|-|-|0
RES|(NONE)|COUNTED|ALL|CRBG|SUM COUNTED_ESTIMATE|-|-|0|-|0
RES|(NONE)|COUNTED|ALL|CRBG|TD_GAP_CELL TOTAL|-|-|1736|-|0
RES|(NONE)|COUNTED|NATIONAL|CRBG|SUM COUNTED_ESTIMATE|-|-|0|-|0
RES|(NONE)|COUNTED|NATIONAL|CRBG|TD_GAP_CELL TOTAL|-|-|520|-|0
RES|(NONE)|COUNTED|REGIONAL|CRBG|SUM COUNTED_ESTIMATE|-|-|0|-|0
RES|(NONE)|COUNTED|REGIONAL|CRBG|TD_GAP_CELL TOTAL|-|-|65|-|0
RES|(NONE)|COUNTED|WH|CRBG|SUM COUNTED_ESTIMATE|-|-|0|-|0
RES|(NONE)|COUNTED|WH|CRBG|TD_GAP_CELL TOTAL|-|-|1151|-|0
RES|(NONE)|SETTINGS|-|-|BASE_SCENARIO: CA1 (NOT IN TD_LAYOUT YET: CHANGED_VS_BASE BLANK)|-|-|-|-|0
RES|(NONE)|SETTINGS|-|-|LAYOUT_CHANNELS: NATIONAL WH REGIONAL|-|-|-|-|0
RES|(NONE)|SETTINGS|-|-|SCENARIO: (NONE) (SET scenario blank, read from the gap table)|-|-|-|-|0
MASK|0
EOF

cat > "$tmp/want_extra0" <<EOF
COLS|$COLS
SCN|10|10|CA1
ROW|WH|CRBG|02101|MA|$rQ|CRBG|$Q|$QW|HELD|100|EQH:0|$rQ|$rB|Cityzzq
ROW|WH|CRBG|02104|MA|$rQ|$SS|$SH|-|SHARED NOT SPLIT|200|EQH:0|$rQ|$nil|-
ROW|WH|CRBG|02106|MA|$rQM|$SS|$SH|-|SHARED NOT SPLIT|0|EQH:0|$rQM|$nil|-
ROW|WH|CRBG|02110|NH|$rN|CRBG|$N|-|ASSIGNED|60|EQH:0|$rN|$nil|Cityzzq3
ROW|WH|CRBG|02160|MA|$nil|-|-|-|ASSIGNED|14|EQH:0|$nil|$nil|-
ROW|WH|CRBG|02161|MA|$nil|-|-|-|ASSIGNED|10|EQH:0|$nil|$nil|-
ROW|WH|CRBG|02170|MA|$nil|EQH / CRBG|$SX|-|SHARED NOT SPLIT|30|EQH:0|$nil|$nil|-
ROW|WH|CRBG|02180|MA|$nil|$SS|$SH|-|SHARED NOT SPLIT|0|EQH:0|$nil|$rB|-
ROW|WH|EQH|02101|MA|$TD|$TDH|CRBG|$Q|$QW|HELD|90|EQH:90|$TD|$TDH|$nil|Cityzzq
ROW|WH|EQH|02104|MA|$nil|CRBG|$M|$MH|ASSIGNED|5|EQH:5|$nil|$nil|-
DUP|0
SUMDIFF|1
RESCOLS|$RESCOLS
RES|CA1|CHANGED|ALL|EQH|CHANGED_VS_BASE N|22|19|165|100|0
RES|CA1|CHANGED|WH|EQH|CHANGED_VS_BASE N|22|19|165|100|0
RES|CA1|CHECK|-|-|MM_OPP NOT THE SUM OF THE SUBCHANNELS|1|-|-|-|1
RES|CA1|CHECK|-|-|NO city_tbl: TERRITORY_CITY IS NULL ON EVERY ROW (INFORMATION)|0|-|-|-|0
RES|CA1|CHECK|-|-|RESOLVED KEY WITH NO NAME|2|-|-|-|1
RES|CA1|CHECK|-|-|ROW TWICE AT THE GRAIN (SCENARIO, ORIGINAL_SOURCE, TERRITORY_ZIP, LAYOUT_CHANNEL)|0|-|-|-|1
RES|CA1|CHECK|-|-|ROWS WITH ANOTHER COUNTED_SOURCE THAN SET counted_source (BUILD THE SCENARIO AGAIN)|0|-|-|-|1
RES|CA1|CHECK|-|-|SCENARIO MISMATCH: SET [CA1] GAP TABLE [CA1]|0|-|-|-|1
RES|CA1|CHECK|-|-|SCENARIO MISMATCH: SET [CA1] PERSON TABLE [CA1]|0|-|-|-|1
RES|CA1|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL ALL|0|-|-|-|1
RES|CA1|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL WH|0|-|-|-|1
RES|CA1|CHECK|-|-|TD_GAP_PERSON ROWS OF ANOTHER SCENARIO|1|-|-|-|1
RES|CA1|CHECK|-|-|TD_LAYOUT HAD OTHER COLUMNS AND WAS MADE AGAIN: THE OTHER SCENARIOS ARE GONE, BUILD THEM AGAIN (INFORMATION)|0|-|-|-|0
RES|CA1|CHECK|-|-|TD_LAYOUT HAS NO ROWS OF THE SCENARIO|0|-|-|-|1
RES|CA1|CHECK|-|-|ZIP X LAYOUT CHANNEL WITH TWO RESOLVED VALUES ACROSS SOURCES|1|-|-|-|1
RES|CA1|CHECK|-|-|ZIP X TERRITORY CHANNEL WITH 2 OR MORE HOLDERS (INFORMATION)|2|-|-|-|0
RES|CA1|CITY|WH|CRBG|TERRITORY_CITY FILLED (PCT OF ROWS)|3|-|-|17|0
RES|CA1|CITY|WH|EQH|TERRITORY_CITY FILLED (PCT OF ROWS)|1|-|-|25|0
RES|CA1|COUNTED|ALL|EQH|SUM COUNTED_ESTIMATE|-|-|165|-|0
RES|CA1|COUNTED|ALL|EQH|TD_GAP_CELL TOTAL|-|-|165|-|0
RES|CA1|COUNTED|WH|EQH|SUM COUNTED_ESTIMATE|-|-|165|-|0
RES|CA1|COUNTED|WH|EQH|TD_GAP_CELL TOTAL|-|-|165|-|0
RES|CA1|HOME|WH|CRBG|ORIGINAL HOME FOUND (PCT OF ROWS WITH AN ORIGINAL)|9|-|-|69|0
RES|CA1|HOME|WH|CRBG|RESOLVED HOME FOUND (PCT OF ROWS WITH ONE RESOLVED PERSON)|4|-|-|50|0
RES|CA1|HOME|WH|EQH|ORIGINAL HOME FOUND (PCT OF ROWS WITH AN ORIGINAL)|2|-|-|100|0
RES|CA1|HOME|WH|EQH|RESOLVED HOME FOUND (PCT OF ROWS WITH ONE RESOLVED PERSON)|3|-|-|100|0
RES|CA1|PEOPLE|WH|CRBG|DISTINCT ORIGINALS|6|-|-|-|0
RES|CA1|PEOPLE|WH|CRBG|DISTINCT RESOLVED|5|-|-|-|0
RES|CA1|PEOPLE|WH|EQH|DISTINCT ORIGINALS|2|-|-|-|0
RES|CA1|PEOPLE|WH|EQH|DISTINCT RESOLVED|3|-|-|-|0
RES|CA1|ROWS|WH|CRBG|ROWS|18|18|-|-|0
RES|CA1|ROWS|WH|EQH|ROWS|4|4|-|-|0
RES|CA1|SETTINGS|-|-|BASE_SCENARIO: CA1 (IN TD_LAYOUT)|-|-|-|-|0
RES|CA1|SETTINGS|-|-|LAYOUT_CHANNELS: WH|-|-|-|-|0
RES|CA1|SETTINGS|-|-|SCENARIO: CA1|-|-|-|-|0
RES|CA1|STATUS|WH|CRBG|ASSIGNED|4|4|84|7|0
RES|CA1|STATUS|WH|CRBG|HELD|4|4|500|42|0
RES|CA1|STATUS|WH|CRBG|OPEN|2|2|40|3|0
RES|CA1|STATUS|WH|CRBG|SHARED NOT SPLIT|8|8|580|48|0
RES|CA1|STATUS|WH|EQH|ASSIGNED|1|1|5|3|0
RES|CA1|STATUS|WH|EQH|HELD|2|2|90|55|0
RES|CA1|STATUS|WH|EQH|SHARED NOT SPLIT|1|1|70|42|0
RES|CA1|SUBCHANNEL|WH|CRBG|WELLS_WH|-|1|4|-|0
RES|CA1|SUBCHANNEL|WH|CRBG|WH|-|10|1197|-|0
RES|CA1|SUBCHANNEL|WH|EQH|WH|-|3|165|-|0
MASK|0
EOF

subs "$tmp/subs_extra" "$tmp/want_extra0" > "$tmp/want_extra"

# ---------- one flat table of every scenario: a second, small world (a California and a Texas ZIP set, hand-worked)
# People (CRBG WH, no address rows): R50 Calzzq, Cal CA (holds 90001) / R51 Texzzq, Tex TX (holds 75001 and 75002) / R52 Beazzq, Bea CA TX / R53 EQH Texzzq, Tex (the same
# name as R51, the other source).  WH layout only, no city table, counted source CRBG, the base scenario CA1.  Each world replaces the gap and person tables, as 07 does.
#   CA1 (the base): 90001 100 R50 / 90002 50 R50 / 75001 200 R51 / 75002 300 R51 / 75004 25 R51 / 75005 10 R51                          (685)
#   CA2: 90001 100 R52 (CA person differs) / 75001 200 "R51 R52" held by R51 (same person, status HELD) / 75002 300 R52 (TX person differs) /
#        75003 40 R51 (no base row) / 75004 25 R53 (same name, source EQH) / 75005 10 R51 (the same)                                    (675)
#   CA2B: CA2 with 75002 back to R51.  CA1B: CA1 without 75004.
mini() {
cat <<SQL
CREATE MACRO d(x) AS COALESCE(CAST(x AS VARCHAR), '-');
DELETE FROM $L.terr_t;
INSERT INTO $L.terr_t VALUES ('CRBG','Calzzq, Cal','90001','CA','WH',NULL,NULL), ('CRBG','Texzzq, Tex','75001','TX','WH',NULL,NULL), ('CRBG','Texzzq, Tex','75002','TX','WH',NULL,NULL);
INSERT INTO $L.assign_t VALUES ('EDITED','CRBG','Calzzq, Cal','Y','WH','CA'), ('EDITED','CRBG','Texzzq, Tex','Y','WH','TX'), ('EDITED','CRBG','Beazzq, Bea','Y','WH','CA TX'),
  ('EDITED','EQH','Texzzq, Tex','Y','WH','TX');
INSERT INTO $L.hk_t SELECT source, UUID_STRING('6ba7b810-9dad-11d1-80b4-00c04fd430c8', nm), n
FROM (VALUES ('CRBG','CALZZQ, CAL',50), ('CRBG','TEXZZQ, TEX',51), ('CRBG','BEAZZQ, BEA',52), ('EQH','TEXZZQ, TEX',53)) v(source, nm, n);
SQL
}
world() { # $1 CA1, CA2, CA2B or CA1B
  sc=$(echo "$1" | cut -c1-3)
  echo "DELETE FROM $L.gap_t; DELETE FROM $L.person_t;"
  echo "INSERT INTO $L.person_t VALUES ('$sc','CRBG','R50','CRBG','WH','CA'), ('$sc','CRBG','R51','CRBG','WH','TX'), ('$sc','CRBG','R52','CRBG','WH','CA TX');"
  c() { echo "('$sc','CRBG','$1','$2','WH',$3,'WH','$4','COVERED',1,$5)"; }
  case $1 in
    CA1|CA1B) rows="$(c 90001 CA 100 R50 "'R50'"), $(c 90002 CA 50 R50 NULL), $(c 75001 TX 200 R51 "'R51'"), $(c 75002 TX 300 R51 "'R51'"), $(c 75005 TX 10 R51 NULL)"
              [ "$1" = CA1 ] && rows="$rows, $(c 75004 TX 25 R51 NULL)" ;;
    CA2|CA2B) rows="$(c 90001 CA 100 R52 "'R50'"), $(c 75001 TX 200 'R51 R52' "'R51'"), $(c 75003 TX 40 R51 NULL), $(c 75004 TX 25 R53 NULL), $(c 75005 TX 10 R51 NULL)"
              [ "$1" = CA2 ] && rows="$rows, $(c 75002 TX 300 R52 "'R51'")"
              [ "$1" = CA2B ] && rows="$rows, $(c 75002 TX 300 R51 "'R51'")" ;;
  esac
  echo "INSERT INTO $L.gap_t VALUES $rows;"
}
# the table after a step: what it holds (the layout's rows, one per line), and the drop target the run chose
snap() {
cat <<SQL
SELECT 'DROP|$1|' || v FROM drop_var;
SELECT 'WORK|$1|' || v FROM work_var WHERE v <> '$L.td_layout';
SELECT 'SNAP|$1|' || concat_ws('|', scenario, territory_zip, d(resolved_source), d(resolved_wholesaler), resolved_status, d(changed_vs_base), d(base_resolved_wholesaler),
  CAST(mm_opp AS BIGINT)) FROM $L.td_layout ORDER BY scenario, territory_zip;
SQL
}
# the end: rows per scenario, the grain, the masked result ($1 a WHERE on it) and any name in it
seq_probes() {
cat <<SQL
SELECT 'SCN|' || scenario || '|' || COUNT(*) FROM $L.td_layout GROUP BY scenario ORDER BY scenario;
SELECT 'DUP|' || (COUNT(*) - COUNT(DISTINCT (scenario, original_source, territory_zip, layout_channel))) FROM $L.td_layout;
SELECT 'RES|' || concat_ws('|', d(scenario), section, d(layout_channel), d(source), item, d(n), d(n_zips), d(CAST(round(mm_opp) AS BIGINT)), d(CAST(round(pct) AS BIGINT)), must_be_zero)
FROM full_result WHERE $1 ORDER BY scenario, section, layout_channel, source, item;
SELECT 'MASK|' || COUNT(*) FROM full_result f WHERE regexp_matches(CAST(f AS VARCHAR), 'zzq', 'i');
SQL
}
# $1 name, $2 script file, $3 want file, $4 the steps one per line (label|scenario text|world|drop target|counted source), $5 WHERE on the result, $6 1 to add the export, $7 extra SQL before the first step
check_seq() {
  if ! { fixture; mini; echo "$7"
         echo "$4" | while IFS='|' read -r lab sc world dropt cs workt; do
           echo "$(world "$world")"; DROPT=$dropt; CS=$cs; WORKT=$workt; script "$2" "$sc" WH '' "$L.tmp_l_city0"; DROPT=; CS=; WORKT=; snap "$lab"
         done
         seq_probes "$5"; [ "$6" != 1 ] || { export_probe ALL '' ''; export_probe CA2 '' ' ca2 '; }; } \
       | duckdb -bail -noheader -list > "$tmp/got" 2> "$tmp/err"; then
    echo "09_layout_test: $1: DuckDB error"; cat "$tmp/err"; exit 1
  fi
  if ! cmp -s "$tmp/got" "$3"; then
    echo "09_layout_test: $1: got (< is got, > is want):"; diff "$tmp/got" "$3" || true; exit 1
  fi
  echo "09_layout_test: $1 ok"
}

# the answers of the flat table.  Hand-worked (the worlds above): CA1 6 rows 685 - 25 (75004 dropped in CA1B) = 660, CA2 6 rows 675.  CA2's rows against the base CA1:
# 90001 Y (Bea for Cal) / 75001 Y (HELD, same person) / 75002 Y (Bea for Tex) then N after CA2B / 75003 blank (no base row) / 75004 Y (EQH for CRBG, the same name)
# then blank once CA1B drops it / 75005 N.  Y 300 (200 + 100), N 310 (300 + 10), blank 65 (40 + 25) of 675 = 44, 46, 10 per cent.
cat > "$tmp/want_s2_ca1" <<EOF
DROP|1|ssdb_integration.lr_strategy.tmp_l_none
SNAP|1|CA1|75001|CRBG|Texzzq, Tex|ASSIGNED|N|Texzzq, Tex|200
SNAP|1|CA1|75002|CRBG|Texzzq, Tex|ASSIGNED|N|Texzzq, Tex|300
SNAP|1|CA1|75004|CRBG|Texzzq, Tex|ASSIGNED|N|Texzzq, Tex|25
SNAP|1|CA1|75005|CRBG|Texzzq, Tex|ASSIGNED|N|Texzzq, Tex|10
SNAP|1|CA1|90001|CRBG|Calzzq, Cal|ASSIGNED|N|Calzzq, Cal|100
SNAP|1|CA1|90002|CRBG|Calzzq, Cal|ASSIGNED|N|Calzzq, Cal|50
EOF
snap_ca1() { sed "s/^SNAP|1|/SNAP|$1|/" "$tmp/want_s2_ca1" | grep '^SNAP'; }
snap_ca1_b() { snap_ca1 "$1" | grep -v '|75004|'; }
snap_ca2_1() { cat <<SQL
SNAP|$1|CA2|75001|CRBG|Texzzq, Tex|HELD|-|-|200
SNAP|$1|CA2|75002|CRBG|Beazzq, Bea|ASSIGNED|-|-|300
SNAP|$1|CA2|75003|CRBG|Texzzq, Tex|ASSIGNED|-|-|40
SNAP|$1|CA2|75004|EQH|Texzzq, Tex|ASSIGNED|-|-|25
SNAP|$1|CA2|75005|CRBG|Texzzq, Tex|ASSIGNED|-|-|10
SNAP|$1|CA2|90001|CRBG|Beazzq, Bea|ASSIGNED|-|-|100
SQL
}
snap_ca2_2() { cat <<SQL
SNAP|$1|CA2|75001|CRBG|Texzzq, Tex|HELD|Y|Texzzq, Tex|200
SNAP|$1|CA2|75002|CRBG|Beazzq, Bea|ASSIGNED|Y|Texzzq, Tex|300
SNAP|$1|CA2|75003|CRBG|Texzzq, Tex|ASSIGNED|-|-|40
SNAP|$1|CA2|75004|EQH|Texzzq, Tex|ASSIGNED|Y|Texzzq, Tex|25
SNAP|$1|CA2|75005|CRBG|Texzzq, Tex|ASSIGNED|N|Texzzq, Tex|10
SNAP|$1|CA2|90001|CRBG|Beazzq, Bea|ASSIGNED|Y|Calzzq, Cal|100
SQL
}
snap_ca2_3() { snap_ca2_2 "$1" | sed "s/^SNAP|$1|CA2|75002|.*/SNAP|$1|CA2|75002|CRBG|Texzzq, Tex|ASSIGNED|N|Texzzq, Tex|300/"; }
snap_ca2_4() { snap_ca2_3 "$1" | sed "s/^SNAP|$1|CA2|75004|.*/SNAP|$1|CA2|75004|EQH|Texzzq, Tex|ASSIGNED|-|-|25/"; }
# CA2 (the base missing), CA1 (the base: CA2 is filled in), CA2B (75002 is the same as the base), CA1B (the base loses 75004: CA2's 75004 is blank again)
{
  echo "DROP|1|ssdb_integration.lr_strategy.tmp_l_none"; snap_ca2_1 1
  echo "DROP|2|ssdb_integration.lr_strategy.tmp_l_none"; snap_ca1 2; snap_ca2_2 2
  echo "DROP|3|ssdb_integration.lr_strategy.tmp_l_none"; snap_ca1 3; snap_ca2_3 3
  echo "DROP|4|ssdb_integration.lr_strategy.tmp_l_none"; snap_ca1_b 4; snap_ca2_4 4
  cat <<SQL
SCN|CA1|5
SCN|CA2|6
DUP|0
RES|CA1|CHANGED|ALL|CRBG|CHANGED_VS_BASE N|5|5|660|100|0
RES|CA1|CHANGED|WH|CRBG|CHANGED_VS_BASE N|5|5|660|100|0
RES|CA1|CHECK|-|-|MM_OPP NOT THE SUM OF THE SUBCHANNELS|0|-|-|-|1
RES|CA1|CHECK|-|-|NO city_tbl: TERRITORY_CITY IS NULL ON EVERY ROW (INFORMATION)|1|-|-|-|0
RES|CA1|CHECK|-|-|RESOLVED KEY WITH NO NAME|0|-|-|-|1
RES|CA1|CHECK|-|-|ROW TWICE AT THE GRAIN (SCENARIO, ORIGINAL_SOURCE, TERRITORY_ZIP, LAYOUT_CHANNEL)|0|-|-|-|1
RES|CA1|CHECK|-|-|ROWS WITH ANOTHER COUNTED_SOURCE THAN SET counted_source (BUILD THE SCENARIO AGAIN)|0|-|-|-|1
RES|CA1|CHECK|-|-|SCENARIO MISMATCH: SET [CA1] GAP TABLE [CA1]|0|-|-|-|1
RES|CA1|CHECK|-|-|SCENARIO MISMATCH: SET [CA1] PERSON TABLE [CA1]|0|-|-|-|1
RES|CA1|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL ALL|0|-|-|-|1
RES|CA1|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL WH|0|-|-|-|1
RES|CA1|CHECK|-|-|TD_GAP_PERSON ROWS OF ANOTHER SCENARIO|0|-|-|-|1
RES|CA1|CHECK|-|-|TD_LAYOUT HAD OTHER COLUMNS AND WAS MADE AGAIN: THE OTHER SCENARIOS ARE GONE, BUILD THEM AGAIN (INFORMATION)|0|-|-|-|0
RES|CA1|CHECK|-|-|TD_LAYOUT HAS NO ROWS OF THE SCENARIO|0|-|-|-|1
RES|CA1|CHECK|-|-|ZIP X LAYOUT CHANNEL WITH TWO RESOLVED VALUES ACROSS SOURCES|0|-|-|-|1
RES|CA1|CHECK|-|-|ZIP X TERRITORY CHANNEL WITH 2 OR MORE HOLDERS (INFORMATION)|0|-|-|-|0
RES|CA1|COUNTED|ALL|CRBG|SUM COUNTED_ESTIMATE|-|-|660|-|0
RES|CA1|COUNTED|ALL|CRBG|TD_GAP_CELL TOTAL|-|-|660|-|0
RES|CA1|COUNTED|WH|CRBG|SUM COUNTED_ESTIMATE|-|-|660|-|0
RES|CA1|COUNTED|WH|CRBG|TD_GAP_CELL TOTAL|-|-|660|-|0
RES|CA1|ROWS|WH|CRBG|ROWS|5|5|-|-|0
RES|CA1|SETTINGS|-|-|BASE_SCENARIO: CA1 (IN TD_LAYOUT)|-|-|-|-|0
RES|CA1|SETTINGS|-|-|LAYOUT_CHANNELS: WH|-|-|-|-|0
RES|CA1|SETTINGS|-|-|SCENARIO: CA1|-|-|-|-|0
RES|CA2|CHANGED|ALL|CRBG|CHANGED_VS_BASE (BLANK)|2|2|65|10|0
RES|CA2|CHANGED|ALL|CRBG|CHANGED_VS_BASE N|2|2|310|46|0
RES|CA2|CHANGED|ALL|CRBG|CHANGED_VS_BASE Y|2|2|300|44|0
RES|CA2|CHANGED|WH|CRBG|CHANGED_VS_BASE (BLANK)|2|2|65|10|0
RES|CA2|CHANGED|WH|CRBG|CHANGED_VS_BASE N|2|2|310|46|0
RES|CA2|CHANGED|WH|CRBG|CHANGED_VS_BASE Y|2|2|300|44|0
RES|CA2|CHECK|-|-|MM_OPP NOT THE SUM OF THE SUBCHANNELS|0|-|-|-|1
RES|CA2|CHECK|-|-|ROW TWICE AT THE GRAIN (SCENARIO, ORIGINAL_SOURCE, TERRITORY_ZIP, LAYOUT_CHANNEL)|0|-|-|-|1
RES|CA2|CHECK|-|-|ROWS WITH ANOTHER COUNTED_SOURCE THAN SET counted_source (BUILD THE SCENARIO AGAIN)|0|-|-|-|1
RES|CA2|CHECK|-|-|ZIP X LAYOUT CHANNEL WITH TWO RESOLVED VALUES ACROSS SOURCES|0|-|-|-|1
RES|CA2|COUNTED|ALL|CRBG|SUM COUNTED_ESTIMATE|-|-|675|-|0
RES|CA2|COUNTED|WH|CRBG|SUM COUNTED_ESTIMATE|-|-|675|-|0
RES|CA2|ROWS|WH|CRBG|ROWS|6|6|-|-|0
MASK|0
EXPORT_ALL|11|35
EXPORT_ALL1|scenario
EXPORT_ALLFIRST|CA1:WH:CA:90001:CRBG,CA1:WH:CA:90002:CRBG,CA1:WH:TX:75001:CRBG,CA1:WH:TX:75002:CRBG,CA1:WH:TX:75005:CRBG
EXPORT_ALLLAST|CA2:WH:TX:75004:CRBG,CA2:WH:TX:75005:CRBG
EXPORT_CA2|6|35
EXPORT_CA21|scenario
SQL
} > "$tmp/want_s1"
# CA1 then CA2: the same table as CA2 then CA1, whatever the order
{ echo "DROP|1|ssdb_integration.lr_strategy.tmp_l_none"; snap_ca1 1; echo "DROP|2|ssdb_integration.lr_strategy.tmp_l_none"; snap_ca1 2; snap_ca2_2 2; printf 'SCN|CA1|6\nSCN|CA2|6\nDUP|0\nMASK|0\n'; } > "$tmp/want_s2"
# a run whose SET scenario (CA2, built before) is not the gap tables' scenario (CA1) leaves the table as it is and says so
{ echo "DROP|1|ssdb_integration.lr_strategy.tmp_l_none"; snap_ca2_1 1; echo "DROP|2|ssdb_integration.lr_strategy.tmp_l_none"; snap_ca2_1 2; cat <<SQL
SCN|CA2|6
DUP|0
RES|CA2|CHECK|-|-|NO city_tbl: TERRITORY_CITY IS NULL ON EVERY ROW (INFORMATION)|1|-|-|-|0
RES|CA2|CHECK|-|-|SCENARIO MISMATCH: SET [CA2] GAP TABLE [CA1]|1|-|-|-|1
RES|CA2|CHECK|-|-|SCENARIO MISMATCH: SET [CA2] PERSON TABLE [CA1]|1|-|-|-|1
RES|CA2|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL ALL|1|-|-|-|1
RES|CA2|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL WH|1|-|-|-|1
RES|CA2|CHECK|-|-|TD_GAP_PERSON ROWS OF ANOTHER SCENARIO|3|-|-|-|1
MASK|0
SQL
} > "$tmp/want_keep"
# a table with other columns is made again (the drop target is TD_LAYOUT), only the built scenario is in it, a CHECK row says so
{ echo "DROP|1|ssdb_integration.lr_strategy.td_layout"; snap_ca1 1; cat <<SQL
SCN|CA1|6
DUP|0
RES|CA1|CHECK|-|-|NO city_tbl: TERRITORY_CITY IS NULL ON EVERY ROW (INFORMATION)|1|-|-|-|0
RES|CA1|CHECK|-|-|TD_LAYOUT HAD OTHER COLUMNS AND WAS MADE AGAIN: THE OTHER SCENARIOS ARE GONE, BUILD THEM AGAIN (INFORMATION)|1|-|-|-|0
MASK|0
SQL
} > "$tmp/want_stale"

# a table with other columns and a scenario mismatch (SET ca2, the gap tables CA1): no drop, no delete, no insert, the old table and its row are as they were, the
# result is read from the empty TMP_L_NEW (WORK) and says the scenario did not match
{ echo "DROP|1|ssdb_integration.lr_strategy.tmp_l_none"; echo "WORK|1|ssdb_integration.lr_strategy.tmp_l_new"
  echo "SNAP|1|OLD|99999|CRBG|Oldzzq, Ola|ASSIGNED|N|Oldzzq, Ola|5"; cat <<SQL
SCN|OLD|1
DUP|0
RES|CA2|CHECK|-|-|NO city_tbl: TERRITORY_CITY IS NULL ON EVERY ROW (INFORMATION)|1|-|-|-|0
RES|CA2|CHECK|-|-|SCENARIO MISMATCH: SET [CA2] GAP TABLE [CA1]|1|-|-|-|1
RES|CA2|CHECK|-|-|SCENARIO MISMATCH: SET [CA2] PERSON TABLE [CA1]|1|-|-|-|1
RES|CA2|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL ALL|1|-|-|-|1
RES|CA2|CHECK|-|-|SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL OF THE ESTIMATE, LAYOUT CHANNEL WH|1|-|-|-|1
RES|CA2|CHECK|-|-|TD_GAP_PERSON ROWS OF ANOTHER SCENARIO|3|-|-|-|1
RES|CA2|CHECK|-|-|TD_LAYOUT HAS NO ROWS OF THE SCENARIO|1|-|-|-|1
MASK|0
SQL
} > "$tmp/want_drift_keep"

# CA1 built with counted source CRBG, then CA2 with EQH: the table mixes the two, so its 6 CA1 rows are flagged (CA2's rows are counted 0, no CRBG row is EQH)
{ echo "DROP|1|ssdb_integration.lr_strategy.tmp_l_none"; snap_ca1 1; echo "DROP|2|ssdb_integration.lr_strategy.tmp_l_none"; snap_ca1 2
  snap_ca2_2 2; cat <<SQL
SCN|CA1|6
SCN|CA2|6
DUP|0
RES|CA1|CHECK|-|-|ROWS WITH ANOTHER COUNTED_SOURCE THAN SET counted_source (BUILD THE SCENARIO AGAIN)|6|-|-|-|1
RES|CA2|CHECK|-|-|NO city_tbl: TERRITORY_CITY IS NULL ON EVERY ROW (INFORMATION)|1|-|-|-|0
MASK|0
SQL
} > "$tmp/want_cs"
# all runs of a script ($1) and the export file ($EXPORT_SQL)
all_runs() {
  check "main" "$1" ' ca1 ' 'NATIONAL WH REGIONAL' '' '' '1 = 1' "$tmp/want_main" 1
  check "mismatch" "$1" ' ca2 ' 'NATIONAL WH REGIONAL' '' '' '1 = 1' "$tmp/want_mismatch" 0
  check "person" "$1" ' ca1 ' 'NATIONAL WH REGIONAL' '' "UPDATE $L.person_t SET scenario = 'CA2';" '1 = 1' "$tmp/want_person" 0
  check "blank" "$1" '  ' 'NATIONAL WH REGIONAL' '' '' '1 = 1' "$tmp/want_blank" 1
  check "blank2" "$1" '' 'NATIONAL WH REGIONAL' '' "INSERT INTO $L.gap_t VALUES ('CA2','CRBG','02999','MA','WH',1,'WH',NULL,'OPEN SEAT UNHELD',0,NULL);" '1 = 1' "$tmp/want_blank2" 0
  CS=EQH
  check "extra" "$1" ' ca1 ' ' wh ' 'ssdb_integration.lr_strategy.city_t' "$EXTRA" "$XROWS" "$tmp/want_extra" 0
  CS=CRBG
  RESNOISE="section NOT IN ('PEOPLE','STATUS','SUBCHANNEL','HOME','CITY')"
  check_seq "flat (CA2, CA1, CA2B, CA1B)" "$1" "$tmp/want_s1" '1| ca2 |CA2|
2| ca1 |CA1|
3|CA2|CA2B|
4|ca1|CA1B|' "$RESNOISE" 1
  BASE=' ca1 '        # the base scenario as typed: lower case and spaces
  check_seq "flat order (CA1, CA2)" "$1" "$tmp/want_s2" '1|ca1|CA1|
2|ca2|CA2|' '1 = 0' 0
  BASE=
  check_seq "flat mismatch keeps the rows" "$1" "$tmp/want_keep" '1| ca2 |CA2|
2| ca2 |CA1|' "section = 'CHECK' AND COALESCE(n, 0) <> 0" 0
  check_seq "flat other columns and a mismatch keep the table" "$1" "$tmp/want_drift_keep" '1| ca2 |CA1|||tmp_l_new' "section = 'CHECK' AND COALESCE(n, 0) <> 0" 0 "CREATE TABLE $L.td_layout AS SELECT 'OLD' AS scenario, 'CRBG' AS original_source, '99999' AS territory_zip, 'WH' AS layout_channel, 'CRBG' AS resolved_source, 'Oldzzq, Ola' AS resolved_wholesaler, 'ASSIGNED' AS resolved_status, 'N' AS changed_vs_base, 'Oldzzq, Ola' AS base_resolved_wholesaler, 5 AS mm_opp, 1 AS x;"
  check_seq "flat counted source" "$1" "$tmp/want_cs" '1|ca1|CA1||CRBG
2|ca2|CA2||EQH' "section = 'CHECK' AND COALESCE(n, 0) <> 0" 0
  check_seq "flat other columns" "$1" "$tmp/want_stale" '1|ca1|CA1|td_layout' "section = 'CHECK' AND COALESCE(n, 0) <> 0" 0 "CREATE TABLE $L.td_layout AS SELECT 'OLD' AS scenario, 1 AS x;"
}
EXPORT_SQL="$here/09_layout_export.sql"
all_runs "$here/09_layout.sql"

# ---------- static checks on both files
for f in 09_layout.sql 09_layout_export.sql; do
  [ "$(grep -v '^--' "$here/$f" | grep -v '^ *$' | sed -n '1,3p' | tr '\n' ' ')" = \
    "use role rl_ssdb_Integration_Lr_Strategy_Rw; use database ssdb_Integration; use schema lr_strategy; " ] || { echo "09_layout_test: $f: the 3-line header is wrong"; exit 1; }
  grep '^--' "$here/$f" | grep -q ';' && { echo "09_layout_test: $f: a semicolon in a comment"; exit 1; }
  grep -v '^--' "$here/$f" | grep -q ';.*--' && { echo "09_layout_test: $f: a semicolon before a comment"; exit 1; }
  # every $variable has its SET line, every permanent table is a variable
  for v in $(grep -v '^--' "$here/$f" | grep -o '[$][a-z_0-9]*' | tr -d '$' | sort -u); do
    grep -q "^SET $v " "$here/$f" || { echo "09_layout_test: $f: \$$v has no SET line"; exit 1; }
  done
  bad=$(grep -v '^--' "$here/$f" | grep -v '^SET ' | grep -o 'ssdb_integration\.lr_strategy\.[a-z_0-9]*' | grep -v 'lr_strategy\.tmp_l_' || true)
  [ -z "$bad" ] || { echo "09_layout_test: $f: a table not behind a SET variable: $bad"; exit 1; }
done
# the last statement is the result SELECT, one statement ends the file
[ "$(grep -v '^--' "$here/09_layout.sql" | grep -v '^ *$' | tail -1)" = "ORDER BY scenario, section, layout_channel, source, item;" ] || { echo "09_layout_test: the last statement is not the result"; exit 1; }
[ "$(grep -c '^WITH$' "$here/09_layout.sql")" = 1 ] || { echo "09_layout_test: not exactly one WITH result"; exit 1; }
# no street, second address line or mobile number is read
grep -v '^--' "$here/09_layout.sql" | grep -iE 'mobile|address1|address2|[^a-z_]ad[^a-z_]' && { echo "09_layout_test: a private column is read"; exit 1; }
# one flat table: no per-scenario copy in the header, the summing rule and the owner's words in both, the base scenario is one 03 has
grep -qi 'CLONE' "$here/09_layout.sql" && { echo "09_layout_test: the header still shows a table per scenario"; exit 1; }
for f in 09_layout.sql 09_layout_export.sql; do
  grep -q 'THE SUMMING RULE: filter ONE SCENARIO, then SUM(COUNTED_ESTIMATE)' "$here/$f" || { echo "09_layout_test: $f: the summing rule is missing"; exit 1; }
done
grep -q 'this should all be one flat file' "$here/09_layout.sql" || { echo "09_layout_test: the owner's words are missing"; exit 1; }
grep -q "^SET base_scenario   = 'CA1_R105R';" "$here/09_layout.sql" || { echo "09_layout_test: the base scenario is not CA1_R105R"; exit 1; }
grep -q "^SET scenario       = '';" "$here/09_layout_export.sql" || { echo "09_layout_test: the export's SET scenario is not blank (every scenario)"; exit 1; }
grep -qE "^  *'(CA1_R105R)'|CA1_R105R" "$here/03_assignments.sql" || { echo "09_layout_test: 03_assignments.sql has no scenario CA1_R105R"; exit 1; }
# the export's order is the owner's (the line is checked as text as well as by the first and last rows)
grep -q '^ORDER BY scenario, layout_channel, territory_state, territory_zip, original_source;$' "$here/09_layout_export.sql" || { echo "09_layout_test: the export's ORDER BY is not the owner's"; exit 1; }
# the export names its content as private
grep -q "OWNER'S SCREEN ONLY" "$here/09_layout_export.sql" || { echo "09_layout_test: the export header lacks the screen-only notice"; exit 1; }
echo "09_layout_test: static checks ok"

# ---------- mutations: each broken script must fail a check ("got ... want"), not a syntax error
flagged_by() { grep -q "$1" "$tmp/out" || { echo "09_layout_test: the broken script was not flagged by $1:"; cat "$tmp/out"; exit 1; }; }
mut() { # name, sed expression, optional file (default 09_layout.sql)
  f=${3:-09_layout.sql}
  sed -e "$2" "$here/$f" > "$tmp/$1.sql"
  cmp -s "$tmp/$1.sql" "$here/$f" && { echo "09_layout_test: mutation $1 changed nothing"; exit 1; }
  if [ "$f" = 09_layout_export.sql ]; then EXPORT_SQL="$tmp/$1.sql"; s="$here/09_layout.sql"; else EXPORT_SQL="$here/09_layout_export.sql"; s="$tmp/$1.sql"; fi
  if ( all_runs "$s" ) > "$tmp/out" 2>&1; then echo "09_layout_test: mutation $1 was not flagged"; exit 1; fi
  grep -q ': got ' "$tmp/out" || { echo "09_layout_test: mutation $1 failed for another reason:"; cat "$tmp/out"; exit 1; }
  echo "09_layout_test: mutation $1 flagged"
}
mut no_flip "s/POSITION(',' IN s.v) > 0/POSITION(',' IN s.v) > 99/"
mut no_nbsp "s/CHR(160)/CHR(161)/"
mut eqh_postal_unpadded "s/LPAD(CAST(CAST(postal AS BIGINT) AS VARCHAR), 5, '0')/CAST(CAST(postal AS BIGINT) AS VARCHAR)/"
mut crbg_postal_unpadded "s/LPAD(LEFT(NULLIF(TRIM(postal), ''), 5), 5, '0')/LEFT(NULLIF(TRIM(postal), ''), 5)/"
mut no_channel_preference "s/o1.ach = t.ch/1 = 0/"
mut fallback_not_min "s/PARTITION BY src, fk ORDER BY ach, city/PARTITION BY src, fk ORDER BY ach DESC, city/"
mut eqh_rows_under_crbg "s/SELECT 'EQH', TRIM(wh), ''/SELECT 'CRBG', TRIM(wh), ''/"
mut home_ignores_source "s/o2.src = t.source AND //"
mut resolved_home_from_holder_source "s/r1.src = r.rsource/r1.src = u.source/"
mut held_takes_many "s/(c.n_h = 1 AND w.is_h = 1)/(c.n_h >= 1 AND w.is_h = 1)/"
mut holder_not_an_assignee "s/ AND h.lc = a.lc AND h.k = a.k/ AND h.lc = a.lc/"
mut always_held "s/CASE WHEN c.n_a = 1 THEN 'ASSIGNED' ELSE 'HELD' END/'HELD'/"
mut shared_not_in_key_order "s/LISTAGG(wholesaler, ' \/ ') WITHIN GROUP (ORDER BY n)/LISTAGG(wholesaler, ' \/ ') WITHIN GROUP (ORDER BY wholesaler)/"
mut open_regional_is_wh "s/ELSE 'REGIONAL' END AS lc/ELSE 'WH' END AS lc/"
mut open_wells_fi_not_national "s/IN ('NATIONAL (CHASE)', 'WELLS FI', 'WELLS WH')/IN ('NATIONAL (CHASE)', 'WELLS WH')/"
mut name_not_clean "s/COALESCE(NULLIF(TRIM(clean_name), ''), name)/name/g"
mut open_is_a_holder "s/'OPEN') AS nm/NULL) AS nm/"
mut ifa_is_a_channel "s/AND ch IN ('WH', 'FI')/AND ch IN ('WH', 'FI', 'IFA', 'EDJ')/"
mut layout_channels_ignored "s/WHERE (' ' || UPPER(TRIM(\$layout_channels)) || ' ') LIKE '% ' || lc || ' %'/WHERE 1 = 1/"
mut scenario_ungated "s/ON s.ok = 1/ON 1 = 1/"
mut person_scenario_ungated "s/SELECT MIN(ok) AS ok FROM/SELECT MAX(ok) AS ok FROM/"
mut shared_sources_distinct "s/LISTAGG(psource, ' \\/ ') WITHIN GROUP (ORDER BY n)/LISTAGG(DISTINCT psource, ' \\/ ') WITHIN GROUP (ORDER BY psource)/"
mut stray_scenario_persons "s/= (SELECT sc FROM ssdb_integration.lr_strategy.tmp_l_sc)) p/IS NOT NULL) p/"
mut persons_not_distinct "s/SELECT DISTINCT UPPER(TRIM(holder)) AS k/SELECT UPPER(TRIM(holder)) AS k/"
mut no_zero_dollar_rows "s/WHERE u.has_cell = 0) w/WHERE 1 = 0) w/"
mut no_held_units "s/tmp_l_lc m ON 1 = 1) u/tmp_l_lc m ON 1 = 0) u/"
mut zero_dollar_holder_any_channel "s/CASE WHEN u.lc = 'WH' THEN COALESCE(hd.h_wh, 0) ELSE COALESCE(hd.h_any, 0) END/COALESCE(hd.h_any, 0)/"
mut state_from_cells_only "s/COALESCE(ts.st, c.st) AS st/c.st AS st/"
mut mm_max_not_sum "s/SELECT source, zip_code, lc, SUM(mm_opp) AS mm_opp, MIN(st) AS st/SELECT source, zip_code, lc, MAX(mm_opp) AS mm_opp, MIN(st) AS st/"
mut estimate_of_one_source "s/UPPER(TRIM(est_source)) AS source/'CRBG' AS source/"
mut result_leaks_a_name "s/'LAYOUT_CHANNELS: ' || UPPER(TRIM(\$layout_channels))/'LAYOUT_CHANNELS: ' || (SELECT MIN(original_whslr_nm) FROM l)/"
mut city_zip_unpadded "s/SELECT LPAD(LEFT(TRIM(CAST(zip_code AS VARCHAR)), 5), 5, '0') AS zip_code, NULLIF(TRIM(city), '')/SELECT TRIM(CAST(zip_code AS VARCHAR)) AS zip_code, NULLIF(TRIM(city), '')/"
mut home_rate_of_all_rows "s/100 \* n_oh \/ NULLIF(n_o, 0)/100 * n_oh \/ NULLIF(n, 0)/"
mut scenario_check_blind "s/1 - ok, NULL, NULL, NULL, 1/0, NULL, NULL, NULL, 1/"
mut two_values_check_blind "s/GROUP BY scenario, layout_channel, territory_zip HAVING COUNT(\*) > 1/GROUP BY scenario, layout_channel, territory_zip HAVING COUNT(*) > 99/"
mut no_name_check_blind "s/COUNT(DISTINCT CASE WHEN wholesaler IS NULL THEN k END)/COUNT(DISTINCT CASE WHEN wholesaler IS NULL THEN NULL END)/"
mut city_check_blind "s/CASE WHEN NULLIF(TRIM(\$city_tbl), '') IS NULL THEN 1 ELSE 0 END/0/"
mut export_every_channel "s/^WHERE .*\$/WHERE 1 = 1/" 09_layout_export.sql
mut export_blank_is_nothing "s/UPPER(TRIM(\$layout_channel)) = ''/1 = 0/" 09_layout_export.sql
mut export_scenario_blank_is_nothing "s/UPPER(TRIM(\$scenario)) = ''/1 = 0/" 09_layout_export.sql
mut export_scenario_named_is_nothing "s/ OR scenario = UPPER(TRIM(\$scenario))//" 09_layout_export.sql
mut export_scenario_ignored "s/(UPPER(TRIM(\$scenario)) = '' OR scenario = UPPER(TRIM(\$scenario))) AND //" 09_layout_export.sql
mut export_order_scenario_dropped "s/ORDER BY scenario, layout_channel/ORDER BY layout_channel/" 09_layout_export.sql
mut export_named_is_nothing "s/ OR layout_channel = UPPER(TRIM(\$layout_channel))//" 09_layout_export.sql
mut export_order_zip_before_state "s/territory_state, territory_zip/territory_zip, territory_state/" 09_layout_export.sql
mut export_order_source_before_zip "s/territory_zip, original_source/original_source, territory_zip/" 09_layout_export.sql
mut export_order_state_before_channel "s/layout_channel, territory_state/territory_state, layout_channel/" 09_layout_export.sql
mut sub_chase_is_wells_fi "s/nd = 'NATIONAL (CHASE)'/nd = 'WELLS FI'/"
mut sub_wells_wh_is_wh "s/nd = 'WELLS WH'/nd = 'WH'/"
mut sub_wh_takes_wells_wh "s/CASE WHEN nd = 'WH' THEN/CASE WHEN nd IN ('WH', 'WELLS WH') THEN/"
mut sub_fi_missing "s/nd = 'FI'/nd = 'FIZZQ'/"
mut sub_absent_is_null "s/COALESCE(c.o_nc, 0)/c.o_nc/"
mut subchannels_lists_zeros "s/WHEN u.o_nc <> 0/WHEN u.o_nc IS NOT NULL/"
mut subchannels_wrong_name "s/'WELLS_WH '/'WELLS '/"
mut subchannels_not_trimmed "s/NULLIF(TRIM(CASE WHEN u.o_nc/NULLIF((CASE WHEN u.o_nc/"
mut sum_check_blind "s/> 0.000001) x ON x.scenario = s.scenario/> 1000000000) x ON x.scenario = s.scenario/"
mut sub_summary_zero_rows "s/FROM zu WHERE opp <> 0/FROM zu WHERE opp IS NOT NULL/"
mut sub_summary_max_not_sum "s/sub, NULL, COUNT(\*), SUM(opp)/sub, NULL, COUNT(*), MAX(opp)/"
mut sub_summary_zips_not_counted "s/sub, NULL, COUNT(\*), SUM(opp)/sub, NULL, 1, SUM(opp)/"
# the one-row grain: two holders joined in key order with aligned homes, WH and FI columns on every channel, the primary original, the held ZIPs of both channels
mut grain_row_per_holder "s/^GROUP BY source, zip_code, ch;/GROUP BY source, zip_code, ch, nm;/"
flagged_by 'ROW TWICE AT THE GRAIN[^|]*|[1-9]'
mut holders_alphabetical "s/WITHIN GROUP (ORDER BY ord, nm) AS holder/WITHIN GROUP (ORDER BY nm) AS holder/"
mut holders_unkeyed_first "s/COALESCE(k.n, 2147483647) AS ord/COALESCE(k.n, 0) AS ord/"
mut homes_not_aligned "s/LISTAGG(city_f, /LISTAGG(city, /"
mut homes_zip_not_aligned "s/LISTAGG(zip_f, /LISTAGG(zip, /"
mut holders_joined_by_comma "s/LISTAGG(holder, ' \/ ')/LISTAGG(holder, ', ')/"
mut primary_fi_on_wh_layout "s/WHEN u.lc <> 'WH' AND f.holder IS NOT NULL THEN 1/WHEN f.holder IS NOT NULL THEN 1/"
mut primary_wh_first "s/CASE WHEN u.lc <> 'WH' AND f.holder IS NOT NULL THEN 1 ELSE 0 END AS ufi/0 AS ufi/"
mut primary_fi_only "s/CASE WHEN u.ufi = 1 THEN u.f_nm ELSE u.w_nm END/u.f_nm/"
mut primary_home_wh_only "s/CASE WHEN u.ufi = 1 THEN u.f_city ELSE u.w_city END/u.w_city/"
mut fi_blank_on_wh_layout "s/u.f_nm AS original_fi_whslr/CASE WHEN u.lc = 'WH' THEN NULL ELSE u.f_nm END AS original_fi_whslr/"
mut wh_blank_on_national "s/u.w_nm AS original_wh_whslr/CASE WHEN u.lc = 'NATIONAL' THEN NULL ELSE u.w_nm END AS original_wh_whslr/"
mut wh_set_has_fi_home "s/u.f_st AS original_fi_home_state/u.w_st AS original_fi_home_state/"
mut wh_layout_only_wh_held "s/tmp_l_lc m ON 1 = 1) u/tmp_l_lc m ON (m.lc <> 'WH' OR t.ch = 'WH')) u/"
mut counted_on_eqh_rows "s/CASE WHEN u.source = cs.cs THEN u.mm_opp ELSE 0 END/u.mm_opp/"
mut counted_source_fixed "s/SELECT UPPER(TRIM(\$counted_source)) AS cs/SELECT 'CRBG' AS cs/"
mut counted_not_zero_elsewhere "s/ELSE 0 END AS counted_estimate/ELSE 1 END AS counted_estimate/"
mut counted_is_the_other_source "s/WHEN u.source = cs.cs THEN/WHEN u.source <> cs.cs THEN/"
mut tie_gap_total_all_sources "s/WHERE source = (SELECT cs FROM ssdb_integration.lr_strategy.tmp_l_cs) GROUP BY lc/GROUP BY lc/"
mut tie_check_blind "s/CASE WHEN ABS(got - want) > 0.000001 THEN 1 ELSE 0 END/0/"
mut tie_all_row_missing "s/SELECT scenario, 'ALL', SUM(got), CASE WHEN MIN(want) IS NULL THEN NULL ELSE SUM(want) END FROM ctc/SELECT scenario, 'ALL', 0, CASE WHEN MIN(want) IS NULL THEN NULL ELSE 0 END FROM ctc/"
mut tie_counts_every_source "s/SUM(counted_estimate) AS got/SUM(mm_opp) AS got/"
flagged_by 'SUM(COUNTED_ESTIMATE) NOT THE TD_GAP_CELL TOTAL[^|]*|1|'
mut blank_not_read "s/<> '' THEN MIN(sc) END/<> '' THEN NULL END/"
mut blank_several_takes_one "s/COUNT(DISTINCT sc) = 1 AND MIN(sc) <> ''/COUNT(DISTINCT sc) >= 1/"
mut blank_mismatch_item_plain "s/WHEN want IS NULL THEN 'SET scenario blank and the ' || LOWER(tbl) || ' holds \[' || COALESCE(lst, '') || '\]'/WHEN want IS NULL THEN 'SET scenario blank'/"
mut scenario_column_null "s/SELECT (SELECT sc FROM ssdb_integration.lr_strategy.tmp_l_sc) AS scenario,/SELECT CAST(NULL AS VARCHAR) AS scenario,/"
mut scenario_setting_no_blank_note "s/' (SET scenario blank, read from the gap table)'/''/"
mut export_no_scenario "s/SELECT \* FROM/SELECT * EXCLUDE (scenario) FROM/" 09_layout_export.sql
mut export_scenario_last "s/SELECT \* FROM/SELECT * EXCLUDE (scenario), scenario FROM/" 09_layout_export.sql
# one flat table: the scenario's rows replaced, the others kept, the table made when it is missing or has other columns
mut delete_all_rows "s/^WHERE scenario = (SELECT sc FROM ssdb_integration.lr_strategy.tmp_l_sc) AND/WHERE 1 = 1 AND/"
mut delete_no_rows "s/(SELECT MIN(ok) FROM ssdb_integration.lr_strategy.tmp_l_scen) = 1;/1 = 0;/"
mut delete_ungated "s/ AND (SELECT MIN(ok) FROM ssdb_integration.lr_strategy.tmp_l_scen) = 1;/;/"
mut insert_missing "s/^INSERT INTO IDENTIFIER(\$work_tbl) SELECT \* FROM ssdb_integration.lr_strategy.tmp_l_new;/INSERT INTO IDENTIFIER(\$work_tbl) SELECT * FROM ssdb_integration.lr_strategy.tmp_l_new WHERE 1 = 0;/"
mut table_never_made_again "s/WHEN has_tbl = 1 AND same = 0 AND .* = 1 THEN \$layout_tbl/WHEN 1 = 0 THEN \$layout_tbl/"
mut table_always_made_again "s/WHEN has_tbl = 1 AND same = 0 AND .* = 1 THEN \$layout_tbl/WHEN has_tbl = 1 THEN \$layout_tbl/"
mut drop_ungated "s/ AND (SELECT MIN(ok) FROM ssdb_integration.lr_strategy.tmp_l_scen) = 1 THEN \$layout_tbl ELSE/ THEN \$layout_tbl ELSE/"
mut work_table_always_layout "s/ AND (SELECT MIN(ok) FROM ssdb_integration.lr_strategy.tmp_l_scen) = 0 THEN 'ssdb_integration.lr_strategy.tmp_l_new'/ AND 1 = 0 THEN 'ssdb_integration.lr_strategy.tmp_l_new'/"
mut same_columns_always "s/THEN 1 ELSE 0 END AS same/THEN 1 ELSE 1 END AS same/"
mut same_columns_one_short "s/,BASE_RESOLVED_WHOLESALER' THEN 1/' THEN 1/"
mut has_table_always "s/CASE WHEN COUNT(\*) = 0 THEN 0 ELSE 1 END AS has_tbl/1 AS has_tbl/"
mut made_again_check_ungated "s/CASE WHEN has_tbl = 1 AND same = 0 AND (SELECT MIN(ok) FROM ssdb_integration.lr_strategy.tmp_l_scen) = 1 THEN 1 ELSE 0 END, NULL/CASE WHEN has_tbl = 1 AND same = 0 THEN 1 ELSE 0 END, NULL/"
mut made_again_check_blind "s/CASE WHEN has_tbl = 1 AND same = 0 AND (SELECT MIN(ok) FROM ssdb_integration.lr_strategy.tmp_l_scen) = 1 THEN 1 ELSE 0 END, NULL, NULL, NULL, 0/0, NULL, NULL, NULL, 0/"
mut changed_ignores_status "s/ AND resolved_status IS NOT DISTINCT FROM b.b_status//"
mut changed_ignores_source "s/ AND resolved_source IS NOT DISTINCT FROM b.b_src//"
mut changed_ignores_wholesaler "s/resolved_wholesaler IS NOT DISTINCT FROM b.b_wh AND //"
mut changed_null_unsafe "s/resolved_wholesaler IS NOT DISTINCT FROM b.b_wh/resolved_wholesaler = b.b_wh/"
mut changed_yn_swapped "s/THEN 'N' ELSE 'Y' END/THEN 'Y' ELSE 'N' END/"
mut base_wholesaler_is_own "s/SET base_resolved_wholesaler = b.b_wh,/SET base_resolved_wholesaler = resolved_wholesaler,/"
mut base_is_every_other_scenario "s/WHERE scenario = UPPER(TRIM(\$base_scenario))) b/WHERE scenario <> UPPER(TRIM(\$base_scenario))) b/"
mut base_ignores_channel "s/ AND layout_channel = b.b_lc;/;/"
mut base_ignores_source "s/WHERE original_source = b.b_source AND territory_zip/WHERE territory_zip/"
mut base_not_reset "s/^UPDATE IDENTIFIER(\$work_tbl) SET changed_vs_base = NULL, base_resolved_wholesaler = NULL;//"
mut base_only_this_scenario "s/^WHERE original_source = b.b_source/WHERE scenario = (SELECT sc FROM ssdb_integration.lr_strategy.tmp_l_sc) AND original_source = b.b_source/"
mut base_scenario_not_trimmed "s/WHERE scenario = UPPER(TRIM(\$base_scenario))) b/WHERE scenario = \$base_scenario) b/"
mut changed_summary_dollars_not_counted "s/COUNT(DISTINCT territory_zip) AS n_zips, SUM(counted_estimate) AS opp/COUNT(DISTINCT territory_zip) AS n_zips, SUM(1) AS opp/"
mut changed_summary_no_all "s/UNION ALL SELECT scenario, 'ALL', territory_zip, COALESCE(changed_vs_base, '(BLANK)'), counted_estimate FROM l/UNION ALL SELECT scenario, 'ALL', territory_zip, COALESCE(changed_vs_base, '(BLANK)'), counted_estimate FROM l WHERE 1 = 0/"
mut changed_summary_blank_is_n "s/COALESCE(changed_vs_base, '(BLANK)') AS cv/COALESCE(changed_vs_base, 'N') AS cv/"
mut changed_summary_pct_of_all "s/OVER (PARTITION BY scenario, layout_channel)/OVER (PARTITION BY scenario)/"
mut changed_summary_one_scenario "s/^l AS (SELECT \* FROM IDENTIFIER(\$work_tbl)),/l AS (SELECT * FROM IDENTIFIER(\$work_tbl) WHERE scenario = (SELECT sc FROM ssdb_integration.lr_strategy.tmp_l_sc)),/"
mut gap_total_on_every_scenario "s/CASE WHEN s.scenario = (SELECT scenario FROM cur) THEN COALESCE(cg.want, 0) END AS want/COALESCE(cg.want, 0) AS want/"
mut counted_total_ignores_scenario "s/SELECT scenario, layout_channel, SUM(counted_estimate) AS got FROM l GROUP BY scenario, layout_channel/SELECT (SELECT scenario FROM cur) AS scenario, layout_channel, SUM(counted_estimate) AS got FROM l GROUP BY layout_channel/"
mut counted_source_check_blind "s/WHERE counted_source <> (SELECT cs FROM ssdb_integration.lr_strategy.tmp_l_cs)/WHERE 1 = 0/"
mut grain_check_ignores_scenario "s/SELECT scenario, original_source, territory_zip, layout_channel FROM l\$/SELECT MIN(scenario) AS scenario, original_source, territory_zip, layout_channel FROM l/;s/GROUP BY scenario, original_source, territory_zip, layout_channel HAVING/GROUP BY original_source, territory_zip, layout_channel HAVING/"
echo "09_layout_test: ok"
