# The IFA transition pack: one map page per IFA wholesaler of the new layout (kept, gained and lost ZIPs, the home marker) and per-person numbers.  From the repo root:
#   .\tools\ifa\ifa_transition.ps1 -File "C:\Users\ntlee\Downloads\<ifa file>.csv"  [-Numbers <last.csv>] [-OppSource CRBG|EQH] [-ZipOutlines]
# First F5 tools\snowflake\10_ifa_zip_numbers.sql and save the result as data\safe\last.csv (it holds sales: your screen only).  The family is DIST_CH only (IFA = DIST_CH IFA, IFA/IMO = DIST_CH IFA/IMO or IMO,
# sales only: opportunity has no IFA/IMO split, FI/IMO is not in the pack), there is no scope switch, and the file's TIE and OPPORTUNITY ON AN IFA/IMO rows must be 0 or the pack refuses it.  The pack also STOPs when
# its own reconciliation (cover page: every ZIP once, nothing counted twice or dropped) does not tie.  -Numbers defaults to that file in this clone
# (C:\Users\ntlee\td-maps\data\safe\last.csv); with no numbers file the pack still draws the maps and counts ZIPs, "numbers not loaded" in place of dollars.
# Writes data\safe\ifa\<yyyy-mm-dd_hhmm>\ and prints the full path of each file, SCREEN ONLY for those with names or sales: ifa_transition.pdf, ifa_people\<name>.pdf,
# ifa_transition.xlsx, and ifa_summary_masked.csv (totals only, the one file safe to send).  The shapes are scenario_maps.py's cache in data\safe\geo (one Snowflake login the first time).
# Then open tools\ifa\copilot_prompts.md for the Copilot prompts.  See tools\ifa\ifa_transition.py.
param([Parameter(Mandatory = $true)][string]$File, [string]$Numbers = "", [ValidateSet("CRBG", "EQH")][string]$OppSource = "", [switch]$ZipOutlines)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$py = Join-Path $repo ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "no $py : create the .venv first (README)" }
if (-not (Test-Path $File)) { throw "no such file: $File" }
if (-not $Numbers) { $Numbers = Join-Path $repo "data\safe\last.csv" }
$a = @((Resolve-Path $File).Path, "--numbers", $Numbers)
if ($OppSource) { $a += @("--opp-source", $OppSource) }
if ($ZipOutlines) { $a += "--zip-outlines" }
& $py (Join-Path $PSScriptRoot "ifa_transition.py") @a
exit $LASTEXITCODE
