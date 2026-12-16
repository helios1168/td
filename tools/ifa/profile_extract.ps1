# Step 1 of the IFA pack's extract: profile the teammates' sales_opp extract (tools\ifa\profile_extract.py).  From the repo root:
#   .\tools\ifa\profile_extract.ps1 -File "C:\Users\ntlee\Downloads\<extract>.xlsx" [-FiscalYr 2025]
# The extract holds wholesaler names and sales and stays on this machine; its name columns are never read.  An .xlsx needs openpyxl (git pull, then
# .\.venv\Scripts\python.exe -m pip install openpyxl), or Save As CSV UTF-8 in Excel and use that file.  Prints progress every 50,000 rows.
# Writes data\safe\ifa\extract_profile_<yyyy-mm-dd_hhmm>.csv (C:\Users\ntlee\td-maps\data\safe\ifa\...): SAFE, no names, sales only as counts, and prints its full path.
# Says whether the pack will refuse the extract (an IFA-family cell whose positive MM_OPP values are not all equal); reports every FISCAL_YR with counts and opportunity $, and kept: 2025, excluded: ... (-FiscalYr, default 2025).
param([Parameter(Mandatory = $true)][string]$File, [string]$FiscalYr = "2025")
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$py = Join-Path $repo ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "no $py : create the .venv first (README)" }
if (-not (Test-Path $File)) { throw "no such file: $File" }
$a = @((Resolve-Path $File).Path)
if ($FiscalYr) { $a += @("--fiscal-yr", $FiscalYr) }
& $py (Join-Path $PSScriptRoot "profile_extract.py") @a
exit $LASTEXITCODE
