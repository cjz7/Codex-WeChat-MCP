param(
    [switch]$AcceptDataAccess,
    [string]$PythonPath
)
$ErrorActionPreference = 'Stop'
if (-not $AcceptDataAccess) { throw 'Read WorkBuddy deployment guide and explicitly authorize access with -AcceptDataAccess.' }
if (-not $PythonPath) {
    $PythonPath = (python -c 'import sys; print(sys.executable)').Trim()
    if ($LASTEXITCODE -ne 0) { throw 'Python not found.' }
}
& $PythonPath -c 'import sys, struct, venv; sys.exit(0 if (3,11) <= sys.version_info[:2] <= (3,13) and struct.calcsize(chr(80)) == 8 else 1)'
if ($LASTEXITCODE -ne 0) { throw 'Use 64-bit Python 3.11-3.13.' }
$root = $PSScriptRoot
if (-not (Test-Path (Join-Path $root 'pyproject.toml'))) { throw 'Place this script in the extracted project root.' }
$venv = Join-Path $root '.venv'
if (Test-Path $venv) { throw 'Existing .venv detected; use a fresh extracted directory.' }
& $PythonPath -m venv $venv
if ($LASTEXITCODE -ne 0) { throw 'venv creation failed.' }
$vp = Join-Path $venv 'Scripts\python.exe'
& $vp -m pip install "${root}[visual]"
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
& $vp -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed.' }
& $vp -m wechat_mcp --help
if ($LASTEXITCODE -ne 0) { throw 'MCP startup check failed.' }
$json = @{mcpServers=@{wechat=@{command=$vp;args=@('-m','wechat_mcp','--transport','stdio')}}} | ConvertTo-Json -Depth 8
$json
$json | Set-Clipboard
Write-Host 'Configuration copied. Add a local stdio connector in WorkBuddy; restrict tools before use. No Codex configuration was changed.'
