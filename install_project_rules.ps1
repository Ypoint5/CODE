$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$sourceRoot = Join-Path $scriptDir "PROJECT_FILES"
$targetRoot = $scriptDir

if (-not (Test-Path $sourceRoot)) {
    Write-Host "Missing PROJECT_FILES folder."
    exit 1
}

function Copy-FileSafely {
    param(
        [string]$Source,
        [string]$Target
    )

    $targetDir = Split-Path -Parent $Target
    if (-not (Test-Path $targetDir)) {
        New-Item -ItemType Directory -Force -Path $targetDir | Out-Null
    }

    if (Test-Path $Target) {
        Write-Host "Skip existing file: $Target"
    } else {
        Copy-Item $Source $Target
        Write-Host "Created: $Target"
    }
}

Get-ChildItem -Path $sourceRoot -Recurse -File | ForEach-Object {
    $relative = $_.FullName.Substring($sourceRoot.Length).TrimStart('\','/')
    $target = Join-Path $targetRoot $relative
    Copy-FileSafely -Source $_.FullName -Target $target
}

Write-Host ""
Write-Host "Project Codex rules installed successfully."
Write-Host "Project root:"
Write-Host $targetRoot
Write-Host ""
Write-Host "Important next steps:"
Write-Host "1. Review AGENTS.md"
Write-Host "2. Review docs/CODEX_STATE.md"
Write-Host "3. Review docs/MODULE_PATTERNS.md"
Write-Host "4. If this project uses Git, run:"
Write-Host "   git status"
Write-Host "   git add ."
Write-Host "   git commit -m `"install codex project rules`""
Write-Host ""
Write-Host "Suggested Codex prompt:"
Write-Host "Read AGENTS.md and docs/CODEX_STATE.md first. Follow project rules. Plan first, reuse existing patterns, edit only planned files, update CODEX_STATE at the end."


