param(
    [Parameter(Position = 0)][string]$Target = "board",
    [Parameter(Position = 1)][string]$Notes = "",
    [string]$Topic = "parafactor-plugin",
    [switch]$Local
)
# GitHub Release keszitese: verzio (EE.HH.NNBBB, pl. 26.11.30001 = 2026.11.30., 1. build), commit, cimke,
# zip (git archive a cimkerol) es Release a feltoltott zippel. Ebbol frissit a keret (core\updater.py).
#   .\release.ps1 board "Uj frissito"   a keret: a verzio a VERSION fajlba kerul; a cimke feltoltese utan a GitHub
#                                       Actions (.github\workflows\release.yml) kesziti a zipet, a telepitot
#                                       (SignPath-szal alairva, ha be van allitva) es a Release-t
#   .\release.ps1 board "..." -Local    ugyanez helyben, alairas nelkul (Inno Setup 6: winget install JRSoftware.InnoSetup)
#   .\release.ps1 jime "Javitasok"      egy plugin: a verzio a plugin.json "version" mezojebe kerul,
#                                       a tarolo megkapja a "parafactor-plugin" temat (igy latszik a telepitoben)
# A build szam a mai napon mar letezo cimkek utan kovetkezo; a commit minden valtozast tartalmaz (git add -A).
# A cimke uzenete a Release leirasa.

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$env:Path += ";C:\Program Files\GitHub CLI"
$utf8 = New-Object System.Text.UTF8Encoding($false)

if ($Target -eq "board") { $dir = $root } else { $dir = Join-Path $root "plugins\$Target" }
if (-not (Test-Path (Join-Path $dir ".git"))) { throw "Nem git tarolo: $dir (cel: board vagy egy plugins\<id> mappa neve)" }
if (@(git -C $dir remote) -notcontains "origin") { throw "$Target`: nincs origin; elobb: .\github.ps1 $Target -Org <szervezet>" }
$url = git -C $dir remote get-url origin
if ($url -notmatch 'github\.com[:/](.+?)(\.git)?$') { throw "$Target`: nem GitHub remote: $url" }
$repo = $Matches[1]
Write-Host "== $Target ($repo)" -ForegroundColor Cyan

$iscc = $null
if ($Target -eq "board" -and $Local) {
    $iscc = @((Get-Command ISCC.exe -ErrorAction SilentlyContinue | ForEach-Object { $_.Source }),
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
    if (-not $iscc) { throw "Nincs Inno Setup 6 (a telepito exe-hez kell): winget install JRSoftware.InnoSetup" }
}

git -C $dir fetch -q --tags origin
if ($LASTEXITCODE -ne 0) { throw "$Target`: a fetch nem sikerult" }
$day = Get-Date -Format "yy.MM.dd"
$build = 0
foreach ($tag in @(git -C $dir tag -l "$day*")) {
    if ($tag -match '^\d{2}\.\d{2}\.\d{2}(\d{3})$') { $build = [Math]::Max($build, [int]$Matches[1]) }
}
if ($build -ge 999) { throw "$Target`: mara elfogyott a build szam" }
$version = "{0}{1:D3}" -f $day, ($build + 1)
Write-Host "  verzio: $version"

if ($Target -eq "board") {
    [IO.File]::WriteAllText((Join-Path $dir "VERSION"), "$version`n", $utf8)
} else {
    $manifest = Join-Path $dir "plugin.json"
    $json = [IO.File]::ReadAllText($manifest, $utf8)
    $versionRe = [regex]'"version"\s*:\s*"[^"]*"'
    $idRe = [regex]'("id"\s*:\s*"[^"]*",)'   # the first "id" is the plugin's; the actions have one too
    if ($versionRe.IsMatch($json)) {
        $json = $versionRe.Replace($json, "`"version`": `"$version`"", 1)
    } elseif ($idRe.IsMatch($json)) {
        $json = $idRe.Replace($json, "`$1`n  `"version`": `"$version`",", 1)
    } else {
        throw "$Target`: a plugin.json-ban nincs 'id', ami utan a verzio kerulhetne"
    }
    [IO.File]::WriteAllText($manifest, $json, $utf8)
}

if (-not $Notes) { $Notes = "Release $version" }
git -C $dir add -A
git -C $dir status --short
git -C $dir commit -q -m "Release $version"
if ($LASTEXITCODE -ne 0) { throw "$Target`: a commit nem sikerult" }
git -C $dir tag -a $version -m $Notes
if ($LASTEXITCODE -ne 0) { throw "$Target`: a cimke nem sikerult" }
git -C $dir push -q origin HEAD
if ($LASTEXITCODE -ne 0) { throw "$Target`: a feltoltes nem sikerult" }
git -C $dir push -q origin $version
if ($LASTEXITCODE -ne 0) { throw "$Target`: a cimke feltoltese nem sikerult" }

if ($Target -eq "board" -and -not $Local) {
    Write-Host "  a Release-t a GitHub Actions kesziti (par perc): https://github.com/$repo/actions" -ForegroundColor Green
    Write-Host "  utana: https://github.com/$repo/releases/tag/$version"
    exit 0
}

$name = $repo.Split("/")[-1]
$zip = Join-Path $env:TEMP "$name-$version.zip"
git -C $dir archive --format=zip -o $zip $version
if ($LASTEXITCODE -ne 0) { throw "$Target`: a zip nem keszult el" }
$assets = @($zip)

if ($iscc) {
    $staging = Join-Path $env:TEMP "$name-$version"
    Remove-Item $staging -Recurse -Force -ErrorAction SilentlyContinue
    Expand-Archive $zip $staging
    & $iscc /Q "/DAppVersion=$version" "/DSourceDir=$staging" "/DOutputDir=$env:TEMP" (Join-Path $root "core\installer\board.iss")
    if ($LASTEXITCODE -ne 0) { throw "$Target`: a telepito exe nem keszult el" }
    Remove-Item $staging -Recurse -Force
    $assets += Join-Path $env:TEMP "ParaFactor-Board-Setup-$version.exe"
}

gh release create $version @assets --repo $repo --title $version --notes $Notes
if ($LASTEXITCODE -ne 0) { throw "$Target`: a GitHub Release nem keszult el (a cimke mar fent van: gh release create $version $($assets -join ' ') --repo $repo)" }
Remove-Item $assets

if ($Target -ne "board") {
    gh repo edit $repo --add-topic $Topic
    if ($LASTEXITCODE -ne 0) { Write-Host "  a '$Topic' tema nem allithato be" -ForegroundColor Yellow }
}
Write-Host "  kesz: https://github.com/$repo/releases/tag/$version" -ForegroundColor Green
