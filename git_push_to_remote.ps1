param(
    [string]$RepoUrl = 'https://github.com/TheContabilistPython/rafael_tcc.git',
    [string]$CommitMessage = 'Initial import: dashboard de empréstimos'
)

Write-Host "Using remote: $RepoUrl"

# ensure git is available
if (-not (Get-Command git -ErrorAction SilentlyContinue)){
    Write-Error "git is not available in PATH. Install Git for Windows and try again."
    exit 1
}

# initialize repo if needed
if (-not (Test-Path .git)){
    Write-Host "Initializing new git repository..."
    git init
}

# stage all
Write-Host "Staging files..."
git add .

# commit (allow empty commit if nothing changed)
try{
    git commit -m "$CommitMessage"
}catch{
    Write-Host "No changes to commit or commit failed; continuing..."
}

# configure origin remote
try{
    $existing = git remote get-url origin 2>$null
    if ($existing){
        Write-Host "Remote 'origin' exists ($existing). Updating to $RepoUrl"
        git remote remove origin
    }
}catch{
    # no existing remote
}

Write-Host "Adding remote origin: $RepoUrl"
git remote add origin $RepoUrl

# ensure main branch
Write-Host "Setting branch to 'main'"
git branch -M main

# push
Write-Host "Pushing to origin/main (you may be prompted for credentials)..."
try{
    git push -u origin main
    Write-Host "Push completed."
}catch{
    Write-Error "Push failed. Check credentials and remote URL. You can push manually with: git push -u origin main"
    exit 1
}
