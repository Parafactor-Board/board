param([string]$DataDir = "")
# A kozos futtatokornyezet telepitese az adatmappaba: Python 3.12 (ha nincs, felajanlja a telepiteset),
# .venv es a core\requirements.txt csomagjai. Az indito exe futtatja, ha a .venv hianyzik vagy a csomaglista valtozott.
# A szovegek a keret nyelve szerint jonnek (config.json "language", core\lang\<kod>.json; a magyar a forras).
#   powershell -ExecutionPolicy Bypass -File core\setup.ps1                     hordozhato peldany: a keret gyokere
#   ... -DataDir "$env:LOCALAPPDATA\ParaFactor Board"                          telepitett peldany (az indito adja meg)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # Invoke-WebRequest is very slow with the progress bar
$root = if ($DataDir) { $DataDir } else { Split-Path $PSScriptRoot -Parent }
New-Item -ItemType Directory -Force $root | Out-Null
$venv = Join-Path $root ".venv"
$venvPython = Join-Path $venv "Scripts\python.exe"
$requirements = Join-Path $PSScriptRoot "requirements.txt"
$stamp = Join-Path $venv "board-requirements.txt"   # the indito compares it with core\requirements.txt
$pyVersion = "3.12"
$installerVersion = "3.12.10"   # the last 3.12 release with a Windows installer
$script:Catalog = @{}

function Get-BoardLanguage {
    foreach ($cfg in @((Join-Path $root "config.json"), (Join-Path $PSScriptRoot "config.json"))) {
        if (-not (Test-Path $cfg)) { continue }
        $raw = [IO.File]::ReadAllText($cfg, [Text.Encoding]::UTF8)
        if ($raw -match '"language"\s*:\s*"([a-z]{2})"') {
            if (@("hu", "en", "de", "fr", "es", "it", "pl") -contains $Matches[1]) { return $Matches[1] }
        }
    }
    return "hu"
}

function Import-Catalog([string]$code) {
    $script:Catalog = @{}
    if ($code -eq "hu") { return }
    $path = Join-Path $PSScriptRoot "lang\$code.json"
    if (-not (Test-Path $path)) { return }
    $obj = [IO.File]::ReadAllText($path, [Text.Encoding]::UTF8) | ConvertFrom-Json
    foreach ($p in $obj.PSObject.Properties) {
        if ($p.Value) { $script:Catalog[$p.Name] = [string]$p.Value }
    }
}

function T([string]$text) {
    if ($script:Catalog.ContainsKey($text) -and $script:Catalog[$text]) { return $script:Catalog[$text] }
    return $text
}

function F([string]$text, [hashtable]$vars) {
    $s = T $text
    if ($vars) { foreach ($k in @($vars.Keys)) { $s = $s.Replace('{' + $k + '}', [string]$vars[$k]) } }
    return $s
}

Import-Catalog (Get-BoardLanguage)

function Test-Python($exe) {
    $ErrorActionPreference = 'Continue'
    if (-not $exe -or -not (Test-Path $exe) -or $exe -like "*\WindowsApps\*") { return $false }   # Store alias
    $v = & $exe -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
    return ($LASTEXITCODE -eq 0 -and "$v".Trim() -eq $pyVersion)
}

function Find-Python {
    $ErrorActionPreference = 'Continue'
    $candidates = @()
    $py = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($py) {
        $exe = & $py.Source "-$pyVersion" -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0) { $candidates += "$exe".Trim() }
    }
    $candidates += Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
    $candidates += Join-Path $env:ProgramFiles "Python312\python.exe"
    $candidates += @(Get-Command python.exe -All -ErrorAction SilentlyContinue | ForEach-Object { $_.Source })
    foreach ($c in $candidates) { if (Test-Python $c) { return $c } }
    return $null
}

function Install-Python {
    Add-Type -AssemblyName System.Windows.Forms
    $answer = [System.Windows.Forms.MessageBox]::Show(
        (F "Nincs telepítve Python {ver}, enélkül a ParaFactor Board nem indul.`n`nTelepítsem most? Csak erre a felhasználóra kerül fel, rendszergazda jog nem kell." @{ver = $pyVersion}),
        "ParaFactor Board", "YesNo", "Question")
    if ($answer -ne "Yes") {
        throw (F "Python {ver} nélkül nem indul. Kézi telepítés: https://www.python.org/downloads/" @{ver = $pyVersion})
    }

    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
    if ($winget) {
        Write-Host (F "Python {ver} telepítése (winget)..." @{ver = $pyVersion}) -ForegroundColor Cyan
        & $winget.Source install --id Python.Python.3.12 --exact --scope user --silent --accept-package-agreements --accept-source-agreements | Out-Host
        $found = Find-Python
        if ($found) { return $found }
        Write-Host (T "A winget nem járt sikerrel, letöltés a python.org-ról...") -ForegroundColor Yellow
    }

    $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "arm64" } else { "amd64" }
    $url = "https://www.python.org/ftp/python/$installerVersion/python-$installerVersion-$arch.exe"
    $installer = Join-Path $env:TEMP "python-$installerVersion-$arch.exe"
    Write-Host (F "Letöltés: {url}" @{url = $url}) -ForegroundColor Cyan
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest $url -OutFile $installer -UseBasicParsing
    Write-Host (F "Python {ver} telepítése..." @{ver = $installerVersion}) -ForegroundColor Cyan
    $p = Start-Process $installer -Wait -PassThru -ArgumentList @(
        "/quiet", "InstallAllUsers=0", "InstallLauncherAllUsers=0", "Include_launcher=1", "Include_test=0", "PrependPath=0")
    Remove-Item $installer -ErrorAction SilentlyContinue
    if ($p.ExitCode -ne 0) { throw (F "A Python telepítő hibával állt le (kód: {code})" @{code = $p.ExitCode}) }
    $found = Find-Python
    if (-not $found) { throw (F "A Python {ver} telepítés után sem található" @{ver = $pyVersion}) }
    return $found
}

try {
    Write-Host (F "== ParaFactor Board: futtatókörnyezet ({path})" @{path = $root}) -ForegroundColor Cyan
    if (-not (Test-Python $venvPython)) {
        $python = Find-Python
        if (-not $python) { $python = Install-Python }
        Write-Host (F "Közös .venv létrehozása ({python})..." @{python = $python}) -ForegroundColor Cyan
        & $python -m venv --clear $venv
        if ($LASTEXITCODE -ne 0) { throw (T "A .venv nem jött létre") }
    }
    Write-Host (T "Csomagok telepítése...") -ForegroundColor Cyan
    & $venvPython -m pip install --disable-pip-version-check -r $requirements
    if ($LASTEXITCODE -ne 0) { throw (T "A csomagok telepítése nem sikerült (van internetkapcsolat?).") }
    # Python's own HTTPS check knows only the root certificates already on the machine, a fresh Windows downloads
    # them when first needed (CERTIFICATE_VERIFY_FAILED). truststore checks through Windows; this .pth turns it on
    # in every program of the .venv, the plugins included.
    $pth = "import importlib.util as u; u.find_spec('truststore') and __import__('truststore').inject_into_ssl()"
    Set-Content (Join-Path $venv "Lib\site-packages\parafactor_truststore.pth") $pth -Encoding ascii
    Copy-Item $requirements $stamp -Force
    Write-Host (T "Kész.") -ForegroundColor Green
}
catch {
    Write-Host (F "HIBA: {error}" @{error = $_}) -ForegroundColor Red
    Write-Host ((T "Enter: bezárás") + " ") -NoNewline
    [void](Read-Host)
    exit 1
}
