<#
Build the site, commit, and push it to GitHub Pages.

Usage:
  .\deploy.ps1                       # build + commit + push
  .\deploy.ps1 -Message "Add PaperBrawl" -SkipBuild
  .\deploy.ps1 -Force                # force-push (only when the remote was rewritten)
#>
[CmdletBinding()]
param(
    [string]$Message = "Update legal pages",
    [string]$Repo = "papernook-games/papernook-games.github.io",
    [string]$Branch = "main",
    [string]$User = "papernook-games",
    [switch]$SkipBuild,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (-not $SkipBuild) {
        python .\build.py
        if ($LASTEXITCODE -ne 0) { throw "build.py failed" }
    }

    git add -A
    $pending = git status --porcelain
    if ($pending) {
        git commit -m $Message | Out-Null
        Write-Host "committed: $Message"
    } else {
        Write-Host "nothing to commit"
    }

    $sec = Read-Host "GitHub token (repo scope, classic PAT)" -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
    try { $tok = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }

    $url = "https://${User}:${tok}@github.com/${Repo}.git"
    # -c credential.helper= : never hand the URL to Git Credential Manager
    if ($Force) {
        git -c credential.helper= push --force $url "${Branch}:${Branch}"
    } else {
        git -c credential.helper= push $url "${Branch}:${Branch}"
    }
    if ($LASTEXITCODE -ne 0) { throw "push failed" }

    Write-Host ""
    Write-Host "pushed. GitHub Pages usually rebuilds within 1-2 minutes."
    Write-Host "check: https://papernook-games.github.io/privacy/"
} finally {
    $url = $null; $tok = $null
    Pop-Location
}