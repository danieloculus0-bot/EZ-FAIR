$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Root = Join-Path $env:LOCALAPPDATA 'EZ-FAIR'
if (-not [Environment]::Is64BitOperatingSystem) { throw 'This bootstrap requires 64-bit Windows.' }
if (Test-Path (Join-Path $Root 'state.json')) { throw 'EZ-FAIR is already installed. Use its Update EZ-FAIR shortcut.' }
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Python = $null
$Candidates = @((Join-Path $env:LOCALAPPDATA 'Programs\Python\Python314\python.exe'), (Join-Path $Root 'runtime\python.exe'))
$PyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
if ($PyLauncher) {
    $Found = & $PyLauncher.Source -3.14 -c 'import sys; print(sys.executable)' 2>$null
    if ($LASTEXITCODE -eq 0 -and $Found) { $Candidates += [string]($Found | Select-Object -Last 1) }
}
foreach ($Candidate in $Candidates) {
    if (Test-Path -LiteralPath $Candidate -PathType Leaf) {
        $Version = & $Candidate -c 'import sys,struct; print(".".join(map(str,sys.version_info[:3]))+":"+str(struct.calcsize("P")*8))'
        if ($LASTEXITCODE -eq 0 -and $Version -eq '3.14.3:64') { $Python = $Candidate; break }
    }
}
New-Item -ItemType Directory -Path $Root -Force | Out-Null
if (-not $Python) {
    Write-Host 'Installing pinned Python 3.14.3 (one time)...'
    $Temp = Join-Path ([IO.Path]::GetTempPath()) ('ezfair-python-' + [Guid]::NewGuid().ToString('N') + '.exe')
    try {
        Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.14.3/python-3.14.3-amd64.exe' -OutFile $Temp
        $Expected = 'b68ad91421afbbd1a628105199c8c5f6179b21ba799067a8d8c0bbac3b7defb0'
        if ((Get-FileHash -LiteralPath $Temp -Algorithm SHA256).Hash -ine $Expected) { throw 'Python installer checksum mismatch.' }
        $Target = Join-Path $Root 'runtime'
        $Arguments = '/quiet InstallAllUsers=0 Include_launcher=0 Include_test=0 Include_pip=1 Include_tcltk=1 PrependPath=0 Shortcuts=0 AssociateFiles=0 TargetDir="' + $Target + '"'
        $Process = Start-Process -FilePath $Temp -ArgumentList $Arguments -Wait -PassThru
        if ($Process.ExitCode -ne 0) { throw "Python installation failed: $($Process.ExitCode). Existing Python installations are not removed." }
        $Python = Join-Path $Target 'python.exe'
    } finally { Remove-Item -LiteralPath $Temp -Force -ErrorAction SilentlyContinue }
}
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Python executable not found.' }
$Version = & $Python -c 'import sys,struct; print(".".join(map(str,sys.version_info[:3]))+":"+str(struct.calcsize("P")*8))'
if ($LASTEXITCODE -ne 0 -or $Version -ne '3.14.3:64') { throw 'Exact Python 3.14.3 x64 is required.' }
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'ezfair_update.py') -Destination (Join-Path $Root 'ezfair_update.py') -Force
& $Python -E -s (Join-Path $Root 'ezfair_update.py') install
if ($LASTEXITCODE -ne 0) { throw 'Bootstrap failed. No release was activated unless its checks passed.' }
$Shell = New-Object -ComObject WScript.Shell
$Programs = Join-Path ([Environment]::GetFolderPath('Programs')) 'EZ-FAIR'
New-Item -ItemType Directory -Path $Programs -Force | Out-Null
foreach ($Action in @('launch','update','rollback')) {
    $Name = switch ($Action) { 'launch' {'EZ-FAIR'} 'update' {'Update EZ-FAIR'} 'rollback' {'Rollback EZ-FAIR'} }
    $Cmd = Join-Path $Root ($Action + '.cmd')
    $Body = ('@echo off' + [Environment]::NewLine + '"' + $Python + '" -E -s "' + (Join-Path $Root 'ezfair_update.py') + '" ' + $Action + [Environment]::NewLine + 'if errorlevel 1 pause')
    Set-Content -LiteralPath $Cmd -Value $Body -Encoding ASCII
    $Link = $Shell.CreateShortcut((Join-Path $Programs ($Name + '.lnk')))
    $Link.TargetPath = $Cmd; $Link.WorkingDirectory = $Root; $Link.Save()
    if ($Action -eq 'launch') {
        $Desktop = Join-Path ([Environment]::GetFolderPath('Desktop')) 'EZ-FAIR.lnk'
        if (-not (Test-Path -LiteralPath $Desktop)) {
            $Link = $Shell.CreateShortcut($Desktop); $Link.TargetPath = $Cmd; $Link.WorkingDirectory = $Root; $Link.Save()
        }
    }
}
Write-Host 'EZ-FAIR installed. Use the EZ-FAIR Start Menu shortcut.' -ForegroundColor Green
Write-Host 'OCR uses the locally installed Tesseract engine if available; it is not silently installed or upgraded.'
