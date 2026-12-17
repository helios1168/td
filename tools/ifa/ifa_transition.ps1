# The IFA transition pack: a cover and reconciliation, a page per Census region and division, and one map page per IFA wholesaler of the new layout (kept, gained and lost ZIPs, the home marker, the Opportunity and Sales Impact table), people in region, division, name order.  From the repo root:
#   .\tools\ifa\ifa_transition.ps1 -File "C:\Users\ntlee\Downloads\<ifa file>.csv"  [-Extract <teammates' extract .xlsx or .csv> | -Numbers <last.csv>] [-OppSource CRBG|EQH] [-FiscalYr 2025] [-ZipOutlines]
# -Extract (owner, 2026-12-16: "instead of using the raw sales_opp table in snowflake we will instead use an extract that my teammates have been using"): the numbers are built from the extract in Python and
# replace -Numbers, no Snowflake.  Opportunity is the sum of positive MM_OPP over the extract's rows by SOURCE, DIST_CH and ZIP, split RIVI/FIXED by PRODUCT_V2 (owner, 2026-12-16: "an opportunity cell in this case
# will just be distribution chanel and zip, we don't need the others for this exercise"); 10's SQL keeps its full-key MAX.  Reduced cells with more than one positive MM_OPP row are an INFO line, never a stop.  The
# extract holds wholesaler names and sales: it stays on this machine.  Run profile_extract.ps1 and compare_extract.ps1 first.  The pack STOPs when a MUST_BE_ZERO check fails.  An .xlsx needs openpyxl (requirements.txt).
# First F5 tools\snowflake\10_ifa_zip_numbers.sql and save the result as data\safe\last.csv (it holds sales: your screen only).  The family is DIST_CH only (IFA = DIST_CH IFA, IFA/IMO = DIST_CH IFA/IMO or IMO,
# sales only: opportunity has no IFA/IMO split, FI/IMO is not in the pack), there is no scope switch, and the file's TIE and OPPORTUNITY ON AN IFA/IMO rows must be 0 or the pack refuses it.  The pack also STOPs when
# its own reconciliation (cover page: every ZIP once, nothing counted twice or dropped) does not tie.  -Numbers defaults to that file in this clone
# (C:\Users\ntlee\td-maps\data\safe\last.csv); with no numbers file the pack still draws the maps and counts ZIPs, "numbers not loaded" in place of dollars.
# Writes data\safe\ifa\<yyyy-mm-dd_hhmm>\ and prints the full path of each file, SCREEN ONLY for those with names or sales: ifa_transition.pdf, ifa_people\<name>.pdf,
# ifa_transition.xlsx, and ifa_summary_masked.csv (totals only, the one file safe to send).  The shapes are scenario_maps.py's cache in data\safe\geo (one Snowflake login the first time).
# -FiscalYr (default 2025; owner, 2026-12-16: "no fiscal year should only be 2025"): the fiscal year kept; FISCAL_YR is normalised to its 4-digit year (FY2025, 2025.0 and FY 2025 all read as 2025).  The footer, Notes and masked summary say `fiscal year 2025`; a non-blank FISCAL_YR with no 4-digit year STOPs.
# Dollars are $MM in accounting format, RIVI is every product but FIXED.  Key metros and interstates (reference\2025\interstates.csv.gz, tracked: git pull) are drawn; -ZipOutlines adds thin white ZIP edges to the maps.
# Then open tools\ifa\copilot_prompts.md for the Copilot prompts.  See tools\ifa\ifa_transition.py.
param([Parameter(Mandatory = $true)][string]$File, [string]$Extract = "", [string]$Numbers = "", [ValidateSet("CRBG", "EQH")][string]$OppSource = "", [string]$FiscalYr = "2025", [switch]$ZipOutlines)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$py = Join-Path $repo ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "no $py : create the .venv first (README)" }
if (-not (Test-Path $File)) { throw "no such file: $File" }
if ($Extract -and -not (Test-Path $Extract)) { throw "no such file: $Extract" }
if (-not $Numbers) { $Numbers = Join-Path $repo "data\safe\last.csv" }
$a = @((Resolve-Path $File).Path, "--numbers", $Numbers)
if ($Extract) { $a += @("--extract", (Resolve-Path $Extract).Path) }
if ($OppSource) { $a += @("--opp-source", $OppSource) }
if ($FiscalYr) { $a += @("--fiscal-yr", $FiscalYr) }
if ($ZipOutlines) { $a += "--zip-outlines" }
& $py (Join-Path $PSScriptRoot "ifa_transition.py") @a
exit $LASTEXITCODE
