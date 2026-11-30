param([string]$DataDir = "")
# A kozos futtatokornyezet telepitese az adatmappaba: Python 3.12 (ha nincs, felajanlja a telepiteset),
# .venv es a core\requirements.txt csomagjai. Az indito exe futtatja, ha a .venv hianyzik vagy a csomaglista valtozott.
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
        "Nincs telepitve Python $pyVersion, enelkul a ParaFactor Board nem indul.`n`nTelepitsem most? Csak erre a felhasznalora kerul fel, rendszergazda jog nem kell.",
        "ParaFactor Board", "YesNo", "Question")
    if ($answer -ne "Yes") { throw "Python $pyVersion nelkul nem indul. Kezi telepites: https://www.python.org/downloads/" }

    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
    if ($winget) {
        Write-Host "Python $pyVersion telepitese (winget)..." -ForegroundColor Cyan
        & $winget.Source install --id Python.Python.3.12 --exact --scope user --silent --accept-package-agreements --accept-source-agreements | Out-Host
        $found = Find-Python
        if ($found) { return $found }
        Write-Host "A winget nem jart sikerrel, letoltes a python.org-rol..." -ForegroundColor Yellow
    }

    $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "arm64" } else { "amd64" }
    $url = "https://www.python.org/ftp/python/$installerVersion/python-$installerVersion-$arch.exe"
    $installer = Join-Path $env:TEMP "python-$installerVersion-$arch.exe"
    Write-Host "Letoltes: $url" -ForegroundColor Cyan
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest $url -OutFile $installer -UseBasicParsing
    Write-Host "Python $installerVersion telepitese..." -ForegroundColor Cyan
    $p = Start-Process $installer -Wait -PassThru -ArgumentList @(
        "/quiet", "InstallAllUsers=0", "InstallLauncherAllUsers=0", "Include_launcher=1", "Include_test=0", "PrependPath=0")
    Remove-Item $installer -ErrorAction SilentlyContinue
    if ($p.ExitCode -ne 0) { throw "A Python telepito hibaval allt le (kod: $($p.ExitCode))" }
    $found = Find-Python
    if (-not $found) { throw "A Python $pyVersion telepites utan sem talalhato" }
    return $found
}

try {
    Write-Host "== ParaFactor Board: futtatokornyezet ($root)" -ForegroundColor Cyan
    if (-not (Test-Python $venvPython)) {
        $python = Find-Python
        if (-not $python) { $python = Install-Python }
        Write-Host "Kozos .venv letrehozasa ($python)..." -ForegroundColor Cyan
        & $python -m venv --clear $venv
        if ($LASTEXITCODE -ne 0) { throw "A .venv nem jott letre" }
    }
    Write-Host "Csomagok telepitese..." -ForegroundColor Cyan
    & $venvPython -m pip install --disable-pip-version-check -r $requirements
    if ($LASTEXITCODE -ne 0) { throw "A csomagok telepitese nem sikerult (van internetkapcsolat?)" }
    Copy-Item $requirements $stamp -Force
    Write-Host "Kesz." -ForegroundColor Green
}
catch {
    Write-Host "HIBA: $_" -ForegroundColor Red
    Read-Host "Enter a bezarashoz"
    exit 1
}
