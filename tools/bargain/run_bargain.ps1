# The bargaining of issue #149 on your machine: fetches the 2025 sales from Snowflake into memory (tools\bargain\bargain_sales.sql, read-only; one browser login),
# bargains the contested and not-yet-split ZIPs, and writes only under data\safe\bargain\<date>\ (gitignored):
#   bargain_ledger.csv, bargain_summary.csv   masked (keys R<n>, no sales, no names): safe to send back
#   SCREEN_ONLY_bargain_names.csv             names and numbers made from sales: your screen only
# From the repo root, after git pull:  .\tools\bargain\run_bargain.ps1     (in Helix: :sh .\tools\bargain\run_bargain.ps1)
# Needs the newest run of .\tools\maps\scenario_maps.ps1 -All in data\safe\maps (its gap_cell.csv, gap_person.csv, territory_today.csv) and the plan's ledgers in results\.
# Optional: -Run data\safe\maps\<run>, -Choices wh=c12w,ca=Bprime (group=option; PowerShell reads the unquoted comma list as an array and the script joins it, so quoted "wh=c12w,ca=Bprime" works too;
# the run prints the choices it used), -IncludeFixed, -Only NATIONAL:CA (a trial).
param([string]$Run, [string[]]$Choices, [switch]$IncludeFixed, [string[]]$Only)
$ErrorActionPreference = "Stop"
$py = ".\.venv\Scripts\python.exe"
$a = @()
if ($Run) { $a += @("--run", $Run) }
if ($Choices) { $a += @("--choices", ($Choices -join ",")) }
if ($IncludeFixed) { $a += "--include-fixed" }
foreach ($o in $Only) { $a += @("--only", $o) }
& $py tools\bargain\run_bargain.py @a
exit $LASTEXITCODE
