param([Parameter(Mandatory)][string]$Evidence, [switch]$VerifiedLegacyTeaching)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$env:MODEL_API_URL = 'http://127.0.0.1:18746/v1/chat/completions'
$env:MODEL_NAME = 'Qwen/Qwen3-1.7B'
$env:MODEL_API_KEY = ''
$env:MODEL_ASSESSMENT_STYLE = 'original'
$env:CATALOG_VERSION = 'expanded-v1'
$env:ASSESSMENT_POLICY = 'hybrid'
$env:TEACHING_POLICY = if ($VerifiedLegacyTeaching) { 'hint' } else { 'process' }
$env:MASTERY_UPDATE_POLICY = 'mean'
$env:ADAPTIVEGEN_DEV_BACKEND = 'http://127.0.0.1:18085'
$env:ADAPTIVEGEN_DEMO_URL = 'http://127.0.0.1:15173'
$env:FRONTEND_ORIGIN = $env:ADAPTIVEGEN_DEMO_URL
$env:ADAPTIVEGEN_EXPECT_TYPED = '0'
$data = (New-Item -ItemType Directory -Force (Join-Path $repo '.demo-data/unified')).FullName
$env:ADAPTIVEGEN_RESTART_PRIVATE = Join-Path $data 'unified-synthetic-restart.json'
$env:JDBC_DATABASE_URL = 'jdbc:h2:file:' + $data.Replace('\','/') + '/adaptivegen;MODE=PostgreSQL'
$env:DB_USER='sa'; $env:DB_PASSWORD=''; $env:PORT='18085'; $env:ADMIN_EMAIL=''; $env:ADMIN_PASSWORD=''
$runtime='C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1201-1055-0_26.1201.1055.0_x64__3k8sg7r9htsxt/dependencies'
$node=Join-Path $runtime 'node/bin/node.exe'
$env:PLAYWRIGHT_MODULE=Join-Path $runtime 'node/node_modules/playwright'
$env:CHROMIUM_EXECUTABLE='C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
function Wait-Local($Url) {
    foreach ($i in 1..30) {
        try { return Invoke-RestMethod $Url -TimeoutSec 2 } catch { Start-Sleep -Seconds 1 }
    }
    throw "Local target did not respond at $Url"
}
function Start-Api($name) {
    $params=@{FilePath='java'; ArgumentList=@('-jar','backend/target/adaptive-learning-api-0.1.0-SNAPSHOT.jar','--server.address=127.0.0.1'); WorkingDirectory=$repo; WindowStyle='Hidden'; PassThru=$true; RedirectStandardOutput=(Join-Path $Evidence "$name.log"); RedirectStandardError=(Join-Path $Evidence "$name-error.log")}
    Start-Process @params
}
$api=$null; $vite=$null
try {
    Push-Location (Join-Path $repo 'frontend')
    try {
        if (-not (Test-Path 'node_modules/vite/bin/vite.js')) {npm ci --offline --no-audit --no-fund; if ($LASTEXITCODE) {exit $LASTEXITCODE}}
        $params=@{FilePath=$node; ArgumentList=@('node_modules/vite/bin/vite.js','--host','127.0.0.1','--port','15173','--strictPort'); WorkingDirectory=$PWD.Path; WindowStyle='Hidden'; PassThru=$true; RedirectStandardOutput=(Join-Path $Evidence 'unified-vite.log'); RedirectStandardError=(Join-Path $Evidence 'unified-vite-error.log')}
        $vite=Start-Process @params
    } finally {Pop-Location}
    $api=Start-Api 'unified-api'
    Wait-Local 'http://127.0.0.1:18085/api/health' | Out-Null
    Wait-Local "$env:ADAPTIVEGEN_DEMO_URL/api/health" | Out-Null
    & $node (Join-Path $repo 'scripts/classroom-rehearsal.mjs') (Join-Path $Evidence 'unified-browser')
    if ($LASTEXITCODE) {exit $LASTEXITCODE}
    Stop-Process -Id $api.Id
    $api.WaitForExit()
    $api=Start-Api 'unified-api-restart'
    Wait-Local 'http://127.0.0.1:18085/api/health' | Out-Null
    python (Join-Path $repo 'scripts/rehearse_demo.py') (Join-Path $Evidence 'unified-restart.json') --port 18085 --verify-restart $env:ADAPTIVEGEN_RESTART_PRIVATE
    exit $LASTEXITCODE
} finally {
    foreach ($process in @($api,$vite)) {
        if ($process -and -not $process.HasExited) {Stop-Process -Id $process.Id}
    }
}
