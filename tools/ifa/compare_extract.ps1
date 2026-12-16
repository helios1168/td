# Step 2 of the IFA pack's extract: compare the teammates' extract with Snowflake's sales_opp (tools\ifa\compare_extract.py).  From the repo root:
#   1. open tools\snowflake\explore\extract_compare.sql in Helix and press F5; save the result as data\safe\last.csv (it holds sales: your screen only)
#   2. .\tools\ifa\compare_extract.ps1 -File "C:\Users\ntlee\Downloads\<extract>.xlsx"  [-Snowflake C:\Users\ntlee\td-maps\data\safe\last.csv] [-FiscalYr 2025]
# The extract holds wholesaler names and sales and stays on this machine; its name columns are never read.
# Writes data\safe\ifa\extract_compare_<yyyy-mm-dd_hhmm>\ (C:\Users\ntlee\td-maps\data\safe\ifa\...) and prints the full path of each file:
#   compare_summary_masked.csv       SAFE to send: counts per class and relabel, opportunity dollars, sales only as counts of keys; says the differences are fiscal year 2025 only (-FiscalYr, default 2025)
#   SCREEN_ONLY_compare_detail.csv   SCREEN ONLY: every key that differs, both sides' amounts, firm and parent (sales): never send it
param([Parameter(Mandatory = $true)][string]$File, [string]$Snowflake = "", [string]$FiscalYr = "2025")
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$py = Join-Path $repo ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "no $py : create the .venv first (README)" }
if (-not (Test-Path $File)) { throw "no such file: $File" }
if (-not $Snowflake) { $Snowflake = Join-Path $repo "data\safe\last.csv" }
$a = @((Resolve-Path $File).Path, "--snowflake", $Snowflake)
if ($FiscalYr) { $a += @("--fiscal-yr", $FiscalYr) }
& $py (Join-Path $PSScriptRoot "compare_extract.py") @a
exit $LASTEXITCODE
