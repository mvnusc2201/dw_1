param(
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^RUN[0-9]{2,4}(-[A-Za-z0-9]+)?$')]
    [string]$RunId,
    [switch]$ResetTestData
)

$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')

if (-not $ResetTestData) {
    throw 'Este protocolo borra datos de laboratorio. Utiliza -ResetTestData SOLO en el volumen de prueba.'
}

$folder = Join-Path 'docs/evidencias_eval3' $RunId

if (Test-Path $folder) {
    throw 'El ID ya existe. Usa otro para preservar la evidencia original.'
}

New-Item -ItemType Directory -Path $folder | Out-Null

$metadata = @{
    run_id = $RunId
    started_at = (Get-Date -Format o)
    commit = (git rev-parse HEAD)
    dirty = [bool](git status --porcelain)
    executor = $env:USERNAME
    type = 'API automatizada'
    browser = 'No aplica'
    viewport = 'No aplica'
    docker = (docker --version)
    compose = (docker compose version)
    python = (python --version)
}

$metadata | ConvertTo-Json |
    Set-Content "$folder/contexto.json" -Encoding utf8

if ($metadata.dirty) {
    Write-Warning 'Hay cambios locales. Registrar commit antes de entregar.'
}

docker compose ps -a |
    Out-File "$folder/contenedores.txt" -Encoding utf8

# Restaurar los datos ficticios del laboratorio.
docker compose exec -T inventory python scripts/seed_eval3.py |
    Tee-Object -FilePath "$folder/seed.txt"

if ($LASTEXITCODE -ne 0) {
    throw 'Seed fallido. Conservar carpeta como ejecucion bloqueada.'
}

$pytestArgs = @(
    '-m'
    'pytest'
    'tests/test_eval3_integration.py'
    'tests/test_eval3_extended.py'
    '-v'
    '-s'
    "--junitxml=$folder/pytest.xml"
)

$process = Start-Process `
    -FilePath (Get-Command python).Source `
    -ArgumentList $pytestArgs `
    -NoNewWindow `
    -Wait `
    -PassThru `
    -RedirectStandardOutput "$folder/pytest.txt" `
    -RedirectStandardError "$folder/pytest_stderr.txt"

$result = $process.ExitCode

Get-Content "$folder/pytest.txt"

docker compose logs --no-color --tail=3000 vault_init api_gateway auth_service clients inventory orders payments graphql_gateway |
    Out-File "$folder/logs_REVISAR.txt" -Encoding utf8

"pytest_exit_code=$result`nfinished_at=$(Get-Date -Format o)" |
    Set-Content "$folder/resultado.txt" -Encoding utf8

Write-Host "Ejecucion $RunId`: codigo pytest $result."
Write-Host "Revisar y depurar evidencias antes de subirlas."

exit $result