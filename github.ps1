param(
    [Parameter(Position = 0)][string]$Target = "all",
    [Parameter(Position = 1)][string]$Message = "",
    [string]$Org = ""
)
# GitHub-frissites: a keret (board) es minden plugin (plugins\<id>) kulon taroloban van.
#   .\github.ps1 board "Uj gomb"      csak az alapprogram
#   .\github.ps1 jime "Javitas"       csak a JiME plugin
#   .\github.ps1                      mindegyik, aminek van valtozasa
#   .\github.ps1 jime -Org ParaFactor elso alkalommal: letrehozza a ParaFactor/jime nyilvanos tarolot (GitHub CLI)
# Tarolonevek: a keret "board", egy plugin a mappaja neve.

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$env:Path += ";C:\Program Files\GitHub CLI"

$repos = [ordered]@{ "board" = $root }
Get-ChildItem (Join-Path $root "plugins") -Directory -ErrorAction SilentlyContinue |
    Where-Object { Test-Path (Join-Path $_.FullName ".git") } |
    ForEach-Object { $repos[$_.Name] = $_.FullName }

if ($Target -ne "all" -and -not $repos.Contains($Target)) {
    throw "Ismeretlen cel: $Target. Lehet: all, $($repos.Keys -join ', ')"
}
if (-not $Message) { $Message = "Frissites " + (Get-Date -Format "yyyy-MM-dd HH:mm") }

foreach ($name in @($repos.Keys)) {
    if ($Target -ne "all" -and $name -ne $Target) { continue }
    $dir = $repos[$name]
    Write-Host "== $name ($dir)" -ForegroundColor Cyan

    git -C $dir add -A
    git -C $dir diff --cached --quiet
    if ($LASTEXITCODE -ne 0) {
        git -C $dir commit -q -m $Message
        if ($LASTEXITCODE -ne 0) { throw "$name`: a commit nem sikerult" }
        Write-Host "  commit: $Message"
    } else {
        Write-Host "  nincs uj valtozas"
    }

    if (@(git -C $dir remote) -notcontains "origin") {
        if (-not $Org) {
            Write-Host "  nincs GitHub-tarolo; elso alkalommal: .\github.ps1 $name -Org <szervezet>" -ForegroundColor Yellow
            continue
        }
        gh repo create "$Org/$name" --public --source $dir --remote origin
        if ($LASTEXITCODE -ne 0) { throw "$name`: a tarolo letrehozasa nem sikerult" }
    }

    $branch = git -C $dir branch --show-current
    $upstream = git -C $dir for-each-ref --format="%(upstream:short)" "refs/heads/$branch"
    if (-not $upstream) {
        git -C $dir push -q -u origin HEAD
    } elseif ([int](git -C $dir rev-list --count "$upstream..HEAD") -gt 0) {
        git -C $dir push -q
    } else {
        Write-Host "  a GitHubon mar a legujabb van"
        continue
    }
    if ($LASTEXITCODE -ne 0) { throw "$name`: a feltoltes nem sikerult" }
    Write-Host "  feltoltve: $(git -C $dir remote get-url origin)" -ForegroundColor Green
}
