param([int]$Port = 8080, [string]$DataDirectory = '.demo-data')

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$jar = Join-Path $root 'backend/target/adaptive-learning-api-0.1.0-SNAPSHOT.jar'
if (-not (Test-Path -LiteralPath $jar)) {
    Push-Location (Join-Path $root 'backend')
    try {
        mvn -B -DskipTests package
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    } finally { Pop-Location }
}
$data = Join-Path $root $DataDirectory
New-Item -ItemType Directory -Force $data | Out-Null
$dbPath = (Join-Path $data 'adaptivegen').Replace('\', '/')
$env:JDBC_DATABASE_URL = "jdbc:h2:file:$dbPath;MODE=PostgreSQL"
$env:DB_USER = 'sa'
$env:DB_PASSWORD = ''
$env:PORT = $Port
$env:FRONTEND_ORIGIN = 'http://127.0.0.1:5173'
if (-not $env:MODEL_API_URL -or -not $env:MODEL_NAME) {
    throw 'Set MODEL_API_URL and MODEL_NAME to a real provider before starting the demo.'
}
$env:ADMIN_EMAIL = ''
$env:ADMIN_PASSWORD = ''
java -jar $jar --server.address=127.0.0.1
exit $LASTEXITCODE
