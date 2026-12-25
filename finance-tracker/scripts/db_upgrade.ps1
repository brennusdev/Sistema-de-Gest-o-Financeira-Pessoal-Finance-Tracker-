param(
    [string]$DatabaseUrlUnpooled = $env:DATABASE_URL_UNPOOLED,
    [string]$DatabaseUrl = $env:DATABASE_URL
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not $DatabaseUrlUnpooled) {
    if (-not $DatabaseUrl) {
        Write-Host "Informe DATABASE_URL_UNPOOLED (conexao direta do Neon) ou DATABASE_URL." -ForegroundColor Red
        Write-Host "Na Vercel: Storage -> Neon -> copie a 'Direct connection string'." -ForegroundColor Yellow
        exit 1
    }
    $DatabaseUrlUnpooled = $DatabaseUrl
}

if ($DatabaseUrlUnpooled -match "sqlite") {
    Write-Host "A URL informada e SQLite; para PostgreSQL/Neon use a connection string do banco." -ForegroundColor Red
    exit 1
}

$env:FLASK_ENV = "production"
if (-not $env:SECRET_KEY) { $env:SECRET_KEY = "migration-temp-secret" }
$env:DATABASE_URL_UNPOOLED = $DatabaseUrlUnpooled
if ($DatabaseUrl) { $env:DATABASE_URL = $DatabaseUrl } else { $env:DATABASE_URL = $DatabaseUrlUnpooled }

Write-Host "Aplicando migracoes em: $($DatabaseUrlUnpooled -replace '://([^:]+):[^@]+@', '://$1:****@')" -ForegroundColor Cyan
python -m flask --app run.py db upgrade
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m flask --app run.py db current
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Verificando tabelas..." -ForegroundColor Cyan
python -c "import os; from app import create_app, db; from sqlalchemy import inspect; app=create_app(); ctx=app.app_context(); ctx.push(); print(sorted(inspect(db.engine).get_table_names())); ctx.pop()"
