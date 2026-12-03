# Funk UI installer for Windows.  Started by funk-ui-install.bat, which downloads the skin and hands over here.
# Finds the game folder (or lets you select it), puts the skin in <game>\ui\custom, and places the windows.
# A custom folder that is not Funk UI is renamed, never deleted.  Run it again to update.
param(
    [string]$Source = '',      # an unpacked copy of the skin (default: the folder this script is in)
    [string]$From = '',        # where the installer was started from: looked at first for the game folder
    [string]$Game = '',        # the game folder, to name it yourself
    [int]$Bars = 0,            # 1-3, handed to the layout tool (default: it asks)
    [switch]$NoLayout          # install or update only; leave the windows where they are
)
$ErrorActionPreference = 'Stop'
if ($Source -eq '') { $Source = Split-Path -Parent $MyInvocation.MyCommand.Path }
# the .bat leaves its own folder in FUNK_FROM rather than on the command line, where a closing \ would eat the quote
if ($From -eq '' -and $env:FUNK_FROM) { $From = $env:FUNK_FROM }

function Test-Game($p) {
    # the game folder is the one that has ui\atlantis in it
    if ($null -eq $p -or "$p".Trim() -eq '') { return $false }
    try { return (Test-Path -LiteralPath (Join-Path "$p" 'ui\atlantis') -PathType Container) } catch { return $false }
}

function Get-Above($p) {
    # the folder and the two above it, so that picking ui or ui\custom works as well
    $out = @()
    $q = "$p".Trim().Trim('"')
    if ($q.Length -gt 3) { $q = $q.TrimEnd('\') }
    for ($i = 0; $i -lt 3; $i++) {
        if ($null -eq $q -or $q -eq '') { break }
        $out += $q
        try { $q = Split-Path -Parent $q } catch { break }
    }
    return $out
}

function Find-Game {
    $tries = @()
    if ($From -ne '') { $tries += @(Get-Above $From) }
    if ($env:APPDATA) {
        # the Blackthorn launcher remembers the game folder
        foreach ($name in @('bt-launcher', 'Blackthorn Launcher', 'com.blackthorn', 'Blackthorn')) {
            $cfg = Join-Path $env:APPDATA (Join-Path $name 'config.json')
            try {
                if (Test-Path -LiteralPath $cfg -PathType Leaf) {
                    $saved = (Get-Content -LiteralPath $cfg -Raw | ConvertFrom-Json).gamePath
                    if ($saved) { $tries += "$saved" }
                }
            }
            catch { }
        }
    }
    foreach ($t in $tries) { if (Test-Game $t) { return "$t" } }
    return ''
}

function Select-Game {
    # a folder window; if that cannot be shown, a typed path
    $picked = ''
    try {
        Add-Type -AssemblyName System.Windows.Forms
        $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
        $dialog.Description = 'Select your Blackthorn game folder (the one that contains the "ui" folder)'
        $dialog.ShowNewFolderButton = $false
        $owner = New-Object System.Windows.Forms.Form
        $owner.TopMost = $true
        if ($dialog.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { $picked = $dialog.SelectedPath }
        $owner.Dispose()
    }
    catch {
        $picked = Read-Host 'Type or paste the path of your game folder (Enter to cancel)'
    }
    return "$picked"
}

Write-Host 'Funk UI installer'
Write-Host ''
if (Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like 'game1127*' }) {
    Write-Host 'The game is running. Close it, then run this again. Nothing was changed.'
    exit 1
}

$gameDir = ''
if ($Game -ne '') {
    foreach ($t in @(Get-Above $Game)) { if ($gameDir -eq '' -and (Test-Game $t)) { $gameDir = "$t" } }
    if ($gameDir -eq '') {
        Write-Host "That is not the game folder (there is no ui\atlantis in it): $Game"
        Write-Host 'Nothing was changed.'
        exit 1
    }
}
if ($gameDir -eq '') { $gameDir = Find-Game }
$asked = 0
while ($gameDir -eq '') {
    if ($asked -eq 0) { Write-Host 'A window opens: select your game folder (the one that contains the "ui" folder).' }
    $picked = Select-Game
    if ("$picked".Trim() -eq '') {
        Write-Host 'Cancelled. Nothing was changed.'
        exit 1
    }
    foreach ($t in @(Get-Above $picked)) { if ($gameDir -eq '' -and (Test-Game $t)) { $gameDir = "$t" } }
    $asked = $asked + 1
    if ($gameDir -eq '') {
        Write-Host "That folder has no ui\atlantis in it: $picked"
        if ($asked -ge 3) {
            Write-Host 'Nothing was changed.'
            exit 1
        }
        Write-Host 'Try again: it is the folder the game is installed in.'
    }
}
Write-Host "Game folder: $gameDir"

$ui = Join-Path $gameDir 'ui'
$target = Join-Path $ui 'custom'
try {
    if (Test-Path -LiteralPath $target -PathType Container) {
        $isFunk = Test-Path -LiteralPath (Join-Path $target 'funk') -PathType Container
        $inside = @(Get-ChildItem -LiteralPath $target -Force)
        if (-not $isFunk -and $inside.Count -gt 0) {
            # somebody else's interface: keep it under another name
            $keep = 'custom-old'
            $k = 1
            while (Test-Path -LiteralPath (Join-Path $ui $keep)) {
                $k = $k + 1
                $keep = "custom-old-$k"
            }
            Rename-Item -LiteralPath $target -NewName $keep
            Write-Host "Your current interface folder was kept as ui\$keep."
        }
    }
    if (-not (Test-Path -LiteralPath $target -PathType Container)) { New-Item -ItemType Directory -Path $target | Out-Null }
}
catch {
    Write-Host "Could not prepare ui\custom: $($_.Exception.Message)"
    Write-Host 'If the game folder is under Program Files, right-click funk-ui-install.bat and choose "Run as administrator".'
    exit 1
}

# each tool runs as its own PowerShell, exactly as its .bat starts it
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Source 'update.ps1') -Target $target -Source $Source
if ($LASTEXITCODE -ne 0) {
    Write-Host ''
    Write-Host 'The skin was not installed completely (see above).'
    Write-Host 'If the game folder is under Program Files, right-click funk-ui-install.bat and choose "Run as administrator".'
    exit 1
}

if (-not $NoLayout) {
    Write-Host ''
    $layout = Join-Path $target 'layout.ps1'
    if ($Bars -ge 1 -and $Bars -le 3) {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $layout -Bars $Bars
    }
    else {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $layout
    }
    if ($LASTEXITCODE -ne 0) {
        Write-Host ''
        Write-Host 'The skin is installed, but the windows were not placed (see above).'
        Write-Host 'When you are ready, close the game and double-click layout.bat in ui\custom.'
    }
}
exit 0
