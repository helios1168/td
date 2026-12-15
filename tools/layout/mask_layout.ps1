# Masks the owner's expected-territory layout (Excel saved as CSV UTF-8) so a copy can go to the agent.  From the repo root:
#   .\tools\layout\mask_layout.ps1 -File "C:\Users\ntlee\Downloads\<file>.csv"
# Writes data\safe\layout\layout_masked.csv and layout_summary.csv (safe to send) and SCREEN_ONLY_layout_key.csv (names: never send);
# the script prints the full path of each.  Stops with a plain message on a missing column.  See tools\layout\mask_layout.py.
param([Parameter(Mandatory = $true)][string]$File)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$py = Join-Path $repo ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "no $py : create the .venv first (README)" }
if (-not (Test-Path $File)) { throw "no such file: $File" }
& $py (Join-Path $PSScriptRoot "mask_layout.py") (Resolve-Path $File).Path
exit $LASTEXITCODE
