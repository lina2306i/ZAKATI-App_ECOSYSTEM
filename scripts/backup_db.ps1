param(
    [string]$BackupDir = "D:\Projects 26-27\Zakati\ZakatiApp\backups",
    [string]$DbUser = "zakati",
    [string]$DbName = "zakati"
)

New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$outFile = Join-Path $BackupDir "zakati_${timestamp}.sql"

docker compose exec -T db pg_dump -U $DbUser $DbName > $outFile
if ($LASTEXITCODE -eq 0) {
    Write-Host "Sauvegarde PostgreSQL créée : $outFile"
} else {
    Write-Error "Échec de la sauvegarde PostgreSQL."
    exit 1
}
