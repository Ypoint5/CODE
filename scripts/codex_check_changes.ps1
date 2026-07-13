$ErrorActionPreference = "Continue"

Write-Host "=== Current directory ==="
Get-Location

Write-Host ""
Write-Host "=== Git status ==="
git status

Write-Host ""
Write-Host "=== Git diff --stat ==="
git diff --stat

Write-Host ""
Write-Host "=== Changed files summary ==="
git diff --name-only

Write-Host ""
Write-Host "If you see files outside the planned change list, ask Codex to explain or revert them."
