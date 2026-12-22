[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet('build', 'test', 'perf', 'release', 'status')]
    [string]$Task = 'release',

    [string]$Variant = 'Unified',
    [string]$BfPackage = ''
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Push-Location $Root

function Get-ModVersion {
    $line = Select-String -Path (Join-Path $Root 'work\v2\build.py') -Pattern "^VERSION\s*=\s*'([^']+)'" | Select-Object -First 1
    if (-not $line) { throw 'Cannot parse VERSION from work/v2/build.py' }
    return $line.Matches[0].Groups[1].Value
}

function Resolve-BfPackage {
    if ($BfPackage -and (Test-Path $BfPackage)) { return (Resolve-Path $BfPackage).Path }
    $candidates = @(
        (Join-Path $Root 'outputs\Marathon-Kill-Feedback-Mod-v0.6.1.zip'),
        (Join-Path $Root 'outputs\Marathon-Kill-Feedback-Mod-v0.8.0.zip')
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { return (Resolve-Path $c).Path }
    }
    $anyZip = Get-ChildItem (Join-Path $Root 'outputs') -Filter 'Marathon-Kill-Feedback-Mod-v*.zip' -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($anyZip) { return $anyZip.FullName }
    throw 'BF counter reference ZIP not found. Pass -BfPackage <path-to-zip>.'
}

function Invoke-Build {
    $ver = Get-ModVersion
    $ref = Resolve-BfPackage
    Write-Host "[BUILD] Marathon Kill Feedback Mod v$ver ($Variant)" -ForegroundColor Cyan
    python (Join-Path $Root 'work\v2\build.py') (Join-Path $Root 'work\mdl') --variants $Variant --bf-package $ref
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $zipPath = Join-Path $Root "outputs\Marathon-Kill-Feedback-Mod-v$ver.zip"
    if (Test-Path $zipPath) {
        $hash = (Get-FileHash -Path $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
        $sizeMB = [Math]::Round((Get-Item $zipPath).Length / 1MB, 2)
        Write-Host "[BUILD] Artifact: $zipPath ($sizeMB MB)" -ForegroundColor Green
        Write-Host "[BUILD] SHA256:   $hash" -ForegroundColor DarkGray
    }
}

function Invoke-Tests {
    Write-Host '[TEST] Running Lua 5.1 simulator (work/sim02.py)...' -ForegroundColor Cyan
    $env:MKF_VARIANT = $Variant
    python (Join-Path $Root 'work\sim02.py')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host '[TEST] Running unit test suite (work/test_feedback.py)...' -ForegroundColor Cyan
    python -m unittest discover -s (Join-Path $Root 'work') -p 'test_feedback.py'
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

function Invoke-Perf {
    Write-Host '[PERF] Running benchmark & parity suite (work/perf_feedback.py)...' -ForegroundColor Cyan
    $env:MKF_VARIANT = $Variant
    python (Join-Path $Root 'work\perf_feedback.py')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

function Show-Status {
    $ver = Get-ModVersion
    Write-Host "Project : Marathon Kill Feedback Mod"
    Write-Host "Version : v$ver"
    Write-Host "Variant : $Variant"
    Write-Host "Source  : work/v2/null_trace.lua"
    $zipPath = Join-Path $Root "outputs\Marathon-Kill-Feedback-Mod-v$ver.zip"
    Write-Host "Release : $(if (Test-Path $zipPath) { $zipPath } else { '(not built yet)' })"
    if (Test-Path (Join-Path $Root '.git')) {
        git status -sb
    }
}

try {
    switch ($Task) {
        'build'   { Invoke-Build }
        'test'    { Invoke-Tests }
        'perf'    { Invoke-Perf }
        'status'  { Show-Status }
        'release' {
            Invoke-Build
            Invoke-Tests
            Invoke-Perf
            $ver = Get-ModVersion
            $zipPath = Join-Path $Root "outputs\Marathon-Kill-Feedback-Mod-v$ver.zip"
            if (Test-Path $zipPath) {
                $hash = (Get-FileHash -Path $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
                $sumFile = Join-Path $Root "outputs\Marathon-Kill-Feedback-Mod-v$ver.sha256"
                "$hash  $(Split-Path -Leaf $zipPath)" | Set-Content -Path $sumFile -Encoding ASCII
                Write-Host "[RELEASE] Checksum written: $sumFile" -ForegroundColor Green
            }
            Write-Host "[RELEASE] v$ver verified and ready." -ForegroundColor Green
        }
    }
}
finally {
    Pop-Location
}
