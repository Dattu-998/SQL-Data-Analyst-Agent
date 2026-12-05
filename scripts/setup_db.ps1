# Creates the shopdb database and its two roles. Run from the project root:
#   .\scripts\setup_db.ps1
# psql will prompt for the postgres superuser password (the one chosen when PostgreSQL was installed).

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$psql = 'C:\Program Files\PostgreSQL\18\bin\psql.exe'

if (-not (Test-Path "$root\.env")) { throw ".env not found in $root" }

$envVars = @{}
Get-Content "$root\.env" | Where-Object { $_ -match '^\s*([A-Z_]+)\s*=\s*(.*)$' } | ForEach-Object {
    $envVars[$Matches[1]] = $Matches[2].Trim()
}

& $psql -h $envVars['PG_HOST'] -p $envVars['PG_PORT'] -U postgres -d postgres `
    -v "owner_pw=$($envVars['SHOP_OWNER_PASSWORD'])" `
    -v "agent_pw=$($envVars['AGENT_RO_PASSWORD'])" `
    -f "$root\db\00_setup.sql"

if ($LASTEXITCODE -ne 0) { throw "psql failed with exit code $LASTEXITCODE" }
Write-Host "Done. Next: .\.venv\Scripts\python scripts\check_env.py"
