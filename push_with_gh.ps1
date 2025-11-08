# Helper PowerShell script to create a GitHub repo with the gh CLI and push current folder
# Usage: run from the project root in PowerShell

param(
    [string]$repoName = $(Split-Path -Leaf (Get-Location)),
    [switch]$public
)

if(-(Get-Command gh -ErrorAction SilentlyContinue)){
    $scope = $public ? '--public' : '--private'
    gh repo create $repoName $scope --source=. --remote=origin --push
} else {
    Write-Host "GitHub CLI (gh) not found. Install it or create the repo on github.com and then run the git commands manually." -ForegroundColor Yellow
}
