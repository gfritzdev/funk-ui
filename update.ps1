# Funk UI updater.  Started by update.bat from the skin's own folder (<game>\ui\custom).
# A git clone is updated with "git pull"; anything else by downloading the newest copy of the skin and
# replacing only the files the skin itself ships.  Any other file of yours in the folder stays.
# The installer (install.ps1) uses it too: it names the folder to fill and the copy it already downloaded.
param(
    [string]$Target = '',      # the folder to update (default: the folder this script is in)
    [string]$Source = ''       # an unpacked copy of the skin to take the files from (default: downloaded)
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$repo = 'gfritzdev/funk-ui'
$listName = 'funk-files.txt'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if ($Target -ne '') { $here = $Target }

function Read-List($path) {
    # the skin's file list: one path per line with forward slashes; lines starting with # are notes
    $out = @()
    foreach ($line in (Get-Content -LiteralPath $path)) {
        $t = $line.Trim()
        if ($t -eq '' -or $t.StartsWith('#')) { continue }
        if ($t.Contains('..') -or $t.Contains(':') -or $t.StartsWith('/') -or $t.StartsWith('\')) { continue }
        $out += $t
    }
    return $out
}

function Read-Version($path) {
    if (-not (Test-Path -LiteralPath $path)) { return '' }
    $first = Get-Content -LiteralPath $path -TotalCount 1
    if ($null -eq $first) { return '' }
    return "$first".Trim()
}

if ($Source -eq '') { Write-Host 'Funk UI updater' }
Write-Host "Folder: $here"
Write-Host ''

if ($Source -eq '' -and -not (Test-Path -LiteralPath (Join-Path $here 'funk'))) {
    Write-Host 'This is not a Funk UI folder (no "funk" folder next to this script). Nothing was changed.'
    exit 1
}

if (Test-Path -LiteralPath (Join-Path $here '.git')) {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Host 'This folder was installed with git, but git was not found. Install git, or run "git pull" here yourself.'
        exit 1
    }
    Write-Host 'Installed with git: running "git pull".'
    & git -C $here pull --ff-only
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'git pull did not finish (see the message above). Nothing else was changed.'
        exit 1
    }
    Write-Host 'Done. The new look shows the next time you start the game.'
    exit 0
}

$work = Join-Path ([IO.Path]::GetTempPath()) ('funk-ui-' + [Guid]::NewGuid().ToString('N'))
$code = 0
try {
    if ($Source -ne '') {
        $new = $Source
    }
    else {
        New-Item -ItemType Directory -Path $work | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $zip = Join-Path $work 'release.zip'
        Write-Host 'Downloading the newest version...'
        Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/$repo/archive/refs/heads/release.zip" -OutFile $zip
        $unpacked = Join-Path $work 'unpacked'
        Expand-Archive -LiteralPath $zip -DestinationPath $unpacked
        $new = (Get-ChildItem -LiteralPath $unpacked -Directory | Select-Object -First 1).FullName
    }
    $newList = Join-Path $new $listName
    if (-not (Test-Path -LiteralPath $newList -PathType Leaf)) { throw 'The download is not a copy of Funk UI.' }

    $oldList = Join-Path $here $listName
    $newVersion = Read-Version $newList
    if ($newVersion -ne '' -and $newVersion -eq (Read-Version $oldList)) {
        Write-Host 'You already have the newest version. Nothing was changed.'
    }
    else {
        $files = @(Read-List $newList)
        if ($files.Count -lt 10) { throw 'The file list in the download is too short to be right.' }
        foreach ($f in $files) {
            $src = Join-Path $new ($f -replace '/', '\')
            if (-not (Test-Path -LiteralPath $src -PathType Leaf)) { throw "The download is incomplete: $f is missing." }
        }

        # files an older version shipped and this one no longer does
        $removed = 0
        if (Test-Path -LiteralPath $oldList) {
            $keep = @{}
            foreach ($f in $files) { $keep[$f.ToLower()] = $true }
            foreach ($f in @(Read-List $oldList)) {
                if (-not $keep.ContainsKey($f.ToLower())) {
                    $p = Join-Path $here ($f -replace '/', '\')
                    if (Test-Path -LiteralPath $p -PathType Leaf) {
                        Remove-Item -LiteralPath $p -Force
                        $removed = $removed + 1
                    }
                }
            }
        }

        # the list itself goes last: an update that was cut short runs again from the start
        $ordered = @($files | Where-Object { $_ -ne $listName }) + @($listName)
        foreach ($f in $ordered) {
            $rel = $f -replace '/', '\'
            $dst = Join-Path $here $rel
            $dir = Split-Path -Parent $dst
            if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
            Copy-Item -LiteralPath (Join-Path $new $rel) -Destination $dst -Force
        }
        Write-Host "Copied $($files.Count) files; removed $removed that the skin no longer uses."
        Write-Host 'Done. The new look shows the next time you start the game.'
    }
}
catch {
    Write-Host ''
    Write-Host "It did not finish: $($_.Exception.Message)"
    Write-Host 'If files were already being copied, run it again to complete it.'
    $code = 1
}
finally {
    Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
}
exit $code
