param(
    [string]$CacheDir = "data\cache",
    [int]$TtlHours = 168,
    [int]$MaxSizeMb = 1024,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $CacheDir)) {
    Write-Host "Cache directory does not exist: $CacheDir"
    exit 0
}

$now = Get-Date
$cutoff = $now.AddHours(-1 * $TtlHours)

Write-Host "Cache cleanup"
Write-Host "CacheDir: $CacheDir"
Write-Host "TtlHours: $TtlHours"
Write-Host "MaxSizeMb: $MaxSizeMb"
Write-Host "DryRun: $DryRun"
Write-Host ""

$expired = Get-ChildItem -Path $CacheDir -Recurse -File | Where-Object {
    $_.LastWriteTime -lt $cutoff
}

Write-Host "Expired files:"
foreach ($file in $expired) {
    Write-Host $file.FullName
    if (-not $DryRun) {
        Remove-Item $file.FullName -Force
    }
}

$remaining = Get-ChildItem -Path $CacheDir -Recurse -File
$totalBytes = ($remaining | Measure-Object -Property Length -Sum).Sum
if ($null -eq $totalBytes) {
    $totalBytes = 0
}

$totalMb = [math]::Round($totalBytes / 1MB, 2)
Write-Host ""
Write-Host "Cache size after TTL cleanup: $totalMb MB"

if ($totalMb -gt $MaxSizeMb) {
    Write-Host "Cache exceeds max size. Removing oldest files until under limit."

    $filesByAge = $remaining | Sort-Object LastWriteTime
    foreach ($file in $filesByAge) {
        if ($totalMb -le $MaxSizeMb) {
            break
        }

        Write-Host "Removing old cache file: $($file.FullName)"
        if (-not $DryRun) {
            $length = $file.Length
            Remove-Item $file.FullName -Force
            $totalBytes -= $length
            $totalMb = [math]::Round($totalBytes / 1MB, 2)
        }
    }
}

Write-Host ""
Write-Host "Cache cleanup completed."
