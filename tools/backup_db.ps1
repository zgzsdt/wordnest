# WordNest online DB backup (SQLite VACUUM INTO)
# Usage: pwsh -File tools\backup_db.ps1        (default keeps 7 copies)
#        powershell -File tools\backup_db.ps1 -Keep 3
# No downtime, no write lock; the copy is a consistent full database.
param(
    [int]$Keep = 7,
    [string]$Root = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = 'Stop'

$db  = Join-Path $Root 'words.db'
$dir = Join-Path $Root 'backups'
$py  = Join-Path $Root '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $db)) { throw "database not found: $db" }
if (-not (Test-Path -LiteralPath $py)) { throw "python not found: $py" }
if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$out   = Join-Path $dir ("words-{0}.db" -f $stamp)

$env:WN_SRC = $db
$env:WN_DST = $out
$env:PYTHONIOENCODING = 'utf-8'

& $py -c "import os,sqlite3;c=sqlite3.connect(os.environ['WN_SRC']);c.execute('VACUUM INTO ?',(os.environ['WN_DST'],));c.close()"

if (-not (Test-Path -LiteralPath $out)) { throw "backup failed: $out not created" }
$mb = (Get-Item -LiteralPath $out).Length / 1MB
Write-Output ("backup ok: {0}  ({1:N1} MB)" -f $out, $mb)

# Verify the copy instead of trusting the file size: integrity + row count
$env:WN_DST = $out
$verify = & $py -c "import os,sqlite3;c=sqlite3.connect(os.environ['WN_DST']);print(c.execute('PRAGMA integrity_check').fetchone()[0]);print(c.execute('SELECT COUNT(*) FROM words').fetchone()[0]);c.close()"
$verify = @($verify)
if ($verify.Count -lt 2) { throw "verify failed: no output" }
if ($verify[0].Trim() -ne 'ok') { throw ("integrity_check failed: " + $verify[0]) }
Write-Output ("verify  : integrity_check={0}, words={1}" -f $verify[0].Trim(), $verify[1].Trim())

# Keep only the newest $Keep files
$old = Get-ChildItem -LiteralPath $dir -Filter 'words-*.db' |
       Sort-Object LastWriteTime -Descending |
       Select-Object -Skip $Keep
foreach ($f in $old) {
    Remove-Item -LiteralPath $f.FullName -Force
    Write-Output ("pruned: " + $f.Name)
}
