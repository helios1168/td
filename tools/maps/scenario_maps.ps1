# The scenario maps (issue #147): runs 03, 04 and 07 per scenario in one Snowflake login, then draws data\safe\maps\<run>\maps.pdf.
# 09_layout.sql runs for each scenario right after 07 (a failure is a WARNING, the run goes on) and 09_layout_export.sql once at the end: the flat file of every scenario in TD_LAYOUT is
# data\safe\maps\<run>\layout_names.csv (names and home addresses: your screen only), its masked summary layout_summary.csv.  -Scenario X updates X's rows and writes the file with every scenario in the table.
# From the repo root:  .\tools\maps\scenario_maps.ps1 -List   |   -All   |   -Scenario CA1_R105N,CA2_R105N   (add -Divisions for the division pages)
# The draft assignment (issue #152): -Draft results\draft\2026-11-19 [-Scenario ...] draws data\safe\maps\<run>\draft.pdf with names (no 03, 04 or 07).
# The dashboard again, no Snowflake (#153): -DashboardOnly builds dashboard.html of the newest run folder again with this checkout's dashboard (the WH plan view,
# the rule panel); -DashboardOnly -Run data\safe\maps\<run> names the folder.  It reads that folder's CSVs and the names and sales of the dashboard.html there; the old page stays as dashboard_before_rebuild.html.
# The plan dashboard (#153, #154, #155) is written next to dashboard.html, as plan.html (for you) and wifi_scenarios.html (the simple page, to share), by -All and -DashboardOnly (tools\maps\plan_dashboard.ps1 alone does only that); when it cannot be, a WARNING is printed and the run goes on.
# FIXED annuity is left out by default (owner, 2026-11-19: "default is exclude"); -IncludeFixed counts it, and the run folder gets `-allproducts`.
param([switch]$All, [switch]$List, [string[]]$Scenario, [switch]$Divisions, [string]$Draft, [switch]$IncludeFixed, [switch]$DashboardOnly, [string]$Run)
$ErrorActionPreference = "Stop"
$py = ".\.venv\Scripts\python.exe"
function Write-PlanPage($folder) {   # plan.html and wifi_scenarios.html of the newest run folder (or $folder); a failure is a WARNING, never the end of the run
    $b = @("--rebuild"); if ($folder) { $b += $folder }
    try { & $py tools\maps\plan_dashboard.py @b; if ($LASTEXITCODE -ne 0) { throw "plan_dashboard.py exited $LASTEXITCODE" } }
    catch { Write-Warning "plan.html was not written, or not wifi_scenarios.html: $_  (dashboard.html and maps.pdf are fine; .\tools\maps\plan_dashboard.ps1 tries it again)" }
}
if ($DashboardOnly) { $a = @("--rebuild"); if ($Run) { $a += $Run }; & $py tools\maps\dashboard.py @a; $code = $LASTEXITCODE; if ($code -eq 0) { Write-PlanPage $Run }; exit $code }
if ($Draft) { $a = @("--draft", $Draft); if ($Scenario) { $a += $Scenario | ForEach-Object { "--scenario"; $_ } } }
elseif ($List) { $a = @("--list") }
elseif ($All) { $a = @("--all") }
elseif ($Scenario) { $a = $Scenario | ForEach-Object { "--scenario"; $_ } }
else { throw "name -All, -Scenario <name>[,<name>], -List or -Draft <folder>" }
if ($Divisions) { $a += "--divisions" }
if ($IncludeFixed) { $a += "--include-all-products" }
& $py tools\maps\scenario_maps.py @a
$code = $LASTEXITCODE
if ($All -and $code -eq 0) { Write-PlanPage $null }
exit $code
