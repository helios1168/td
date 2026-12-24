# The plan dashboard (#153, #154, #155), no Snowflake: plan.html (for you, the detailed page) and wifi_scenarios.html (to share, the simple page) in the newest run folder of data\safe\maps that has a dashboard.html (the names come from there),
# or in the folder you name.  From the repo root:  .\tools\maps\plan_dashboard.ps1   |   .\tools\maps\plan_dashboard.ps1 -Run data\safe\maps\<run>
# It prints the absolute path of both and whose each is; open them in Chrome.  The pages need the run folder's gap_cell.csv, gap_person.csv and territory_today.csv, the shapes
# cached in data\safe\geo\ by an earlier scenario_maps.ps1 run, and results\ca, results\ny and results\wh of this checkout (git pull).  dashboard.html stays as it is.
param([string]$Run)
$ErrorActionPreference = "Stop"
$py = ".\.venv\Scripts\python.exe"
$a = @("--rebuild"); if ($Run) { $a += $Run }
& $py tools\maps\plan_dashboard.py @a
exit $LASTEXITCODE
