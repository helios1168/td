# The scenario maps (issue #147): runs 03, 04 and 07 per scenario in one Snowflake login, then draws data\safe\maps\<run>\maps.pdf.
# From the repo root:  .\tools\maps\scenario_maps.ps1 -List   |   -All   |   -Scenario CA1_R105N,CA2_R105N   (add -Divisions for the division pages)
# The draft assignment (issue #152): -Draft results\draft\2026-11-19 [-Scenario ...] draws data\safe\maps\<run>\draft.pdf with names (no 03, 04 or 07).
# The dashboard again, no Snowflake (#153): -DashboardOnly builds dashboard.html of the newest run folder again with this checkout's dashboard (the WH plan view,
# the rule panel); -DashboardOnly -Run data\safe\maps\<run> names the folder.  It reads that folder's CSVs and the names and sales of the dashboard.html there; the old page stays as dashboard_before_rebuild.html.
# FIXED annuity is left out by default (owner, 2026-11-19: "default is exclude"); -IncludeFixed counts it, and the run folder gets `-allproducts`.
param([switch]$All, [switch]$List, [string[]]$Scenario, [switch]$Divisions, [string]$Draft, [switch]$IncludeFixed, [switch]$DashboardOnly, [string]$Run)
$ErrorActionPreference = "Stop"
$py = ".\.venv\Scripts\python.exe"
if ($DashboardOnly) { $a = @("--rebuild"); if ($Run) { $a += $Run }; & $py tools\maps\dashboard.py @a; exit $LASTEXITCODE }
if ($Draft) { $a = @("--draft", $Draft); if ($Scenario) { $a += $Scenario | ForEach-Object { "--scenario"; $_ } } }
elseif ($List) { $a = @("--list") }
elseif ($All) { $a = @("--all") }
elseif ($Scenario) { $a = $Scenario | ForEach-Object { "--scenario"; $_ } }
else { throw "name -All, -Scenario <name>[,<name>], -List or -Draft <folder>" }
if ($Divisions) { $a += "--divisions" }
if ($IncludeFixed) { $a += "--include-all-products" }
& $py tools\maps\scenario_maps.py @a
exit $LASTEXITCODE
