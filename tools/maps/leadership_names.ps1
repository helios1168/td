# The leadership deck with names (issue #154): the same PDF as docs\figures\2026-12-08_leadership.pdf, every R-key swapped for the wholesaler's name,
# written only to data\safe\deck\leadership_<date>.pdf (gitignored: the names stay on this machine).  It prints the absolute path.
# From the repo root:  .\tools\maps\leadership_names.ps1 [-Run data\safe\maps\<run>] [-Date yyyy-mm-dd] [-RefreshNames]
# Names: fetched once from Snowflake (the dashboard's source, scenario_maps.fetch_names; one browser login) into data\safe\deck\leadership_names.csv, then reused;
# -RefreshNames fetches again.  Run: the newest folder of data\safe\maps (not -allproducts) holding the run's csv files, unless -Run names one.
param([string]$Run, [string]$Date = (Get-Date -Format "yyyy-MM-dd"), [switch]$RefreshNames)
$ErrorActionPreference = "Stop"
$py = ".\.venv\Scripts\python.exe"
$deck = "data\safe\deck"
New-Item -ItemType Directory -Force $deck | Out-Null
$names = "$deck\leadership_names.csv"
$out = "$deck\leadership_$Date.pdf"
if (-not $Run) {
    $found = Get-ChildItem data\safe\maps -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -notlike "*allproducts*" -and (Test-Path "$($_.FullName)\gap_cell.csv") -and (Test-Path "$($_.FullName)\territory_today.csv") } |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $found) { throw "no run folder with gap_cell.csv and territory_today.csv under data\safe\maps: run .\tools\maps\scenario_maps.ps1 -All, or pass -Run <folder>" }
    $Run = $found.FullName
}
if ($RefreshNames -or -not (Test-Path $names)) {
    & $py tools\maps\leadership_pdf.py --fetch-names $names
    if ($LASTEXITCODE -ne 0) { throw "fetching the names failed (exit $LASTEXITCODE)" }
}
& $py tools\maps\leadership_pdf.py --names $names --out $out --date $Date --run $Run
if ($LASTEXITCODE -ne 0) { throw "leadership_pdf.py failed (exit $LASTEXITCODE)" }
Write-Output (Resolve-Path $out).Path
