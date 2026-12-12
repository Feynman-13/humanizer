<#
.SYNOPSIS
    Initialise the local repository and publish it to GitHub in one step.

.DESCRIPTION
    Creates a commit, creates the remote repository through the GitHub REST
    API, and pushes. The token can be passed explicitly or supplied through
    the GITHUB_TOKEN / GH_TOKEN environment variable. It needs the `repo`
    scope for a private repository or `public_repo` for a public one.

.EXAMPLE
    $env:GITHUB_TOKEN = "ghp_..."
    .\scripts\publish.ps1 -Owner your-name -Repo humanizer

.EXAMPLE
    .\scripts\publish.ps1 -Token ghp_... -Owner your-name -Private
#>
param(
    [string] $Token = $env:GITHUB_TOKEN,
    [string] $Owner = "",
    [string] $Repo = "humanizer",
    [string] $Description = "Detection-aware AI text humanizer with a zero-dependency local engine",
    [string] $Branch = "main",
    [switch] $Private,
    [string] $GitUser = "humanizer-builder",
    [string] $GitEmail = "builder@users.noreply.github.com"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "git is not on PATH."
}
if ([string]::IsNullOrWhiteSpace($Token)) {
    throw "Set GITHUB_TOKEN or pass -Token (needs repo / public_repo scope)."
}
if ([string]::IsNullOrWhiteSpace($Owner)) {
    throw "Pass -Owner (your GitHub username or organisation)."
}

Set-Location $root

# Local identity only: no global git configuration is touched.
git config user.name  $GitUser
git config user.email $GitEmail

if (-not (Test-Path (Join-Path $root ".git"))) {
    git init -b $Branch
}
git checkout -B $Branch 2>$null | Out-Null
git add -A
$staged = git diff --cached --name-only
if ([string]::IsNullOrWhiteSpace($staged)) {
    Write-Host "Nothing new to commit; publishing the current HEAD."
} else {
    git commit -m "humanizer: detection-aware rewriting engine (v0.2.0)"
}

$headers = @{
    Authorization = "Bearer $Token"
    Accept        = "application/vnd.github+json"
    "X-GitHub-Api-Version" = "2022-11-28"
    "User-Agent"  = "humanizer-publish"
}
$body = @{
    name          = $Repo
    description   = $Description
    private       = [bool] $Private
    has_issues    = $true
    has_wiki      = $false
    auto_init     = $false
} | ConvertTo-Json

$api = "https://api.github.com/user/repos"
$created = $false
try {
    $null = Invoke-RestMethod -Uri $api -Method Post -Headers $headers -Body $body -ContentType "application/json" -ErrorAction Stop
    $created = $true
} catch {
    # 422 usually means the repository already exists under this account.
    if ($_.Exception.Response.StatusCode.value__ -ne 422) {
        throw $_
    }
    Write-Host "Repository already exists; reusing it."
}

$remote = "https://$Owner`:$Token@github.com/$Owner/$Repo.git"
if (git remote get-url origin 2>$null) {
    git remote set-url origin $remote
} else {
    git remote add origin $remote
}
git push -u origin $Branch

# Keep the token out of the committed config.
git remote set-url origin "https://github.com/$Owner/$Repo.git"

Write-Host ""
Write-Host "Published: https://github.com/$Owner/$Repo"
if ($created) { Write-Host "Repository created." }
