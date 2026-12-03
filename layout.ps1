# Funk UI layout.  Started by "Funk UI Layout.bat" from the skin's folder (<game>\ui\custom), with the game closed.
# Stands the windows of the centre cluster in their places for 1, 2 or 3 action bars: chat on the left, the
# column (pet, target, vitals, realm bar, action bars) in the middle, combat log over the stats on the right,
# the group beside it.  It changes window positions in your character files and nothing else; every file it
# touches is copied first.  It is the same arithmetic as the Mac installer (install.py: cluster, place_all).
param(
    [string]$SettingsDir = '',     # the folder with your character .ini files (default: found under %APPDATA%)
    [int]$Bars = 0,                # 1-3 (default: asked)
    [int]$Width = 0,               # screen size (default: read from user.dat in that folder)
    [int]$Height = 0,
    [switch]$Yes                   # do not ask before writing
)
$ErrorActionPreference = 'Stop'

# sizes of the skin's windows, in pixels
$COLUMN = 375; $PANE = 520; $GAP = 2
$BAR_W = $COLUMN - 8
$VITALS_H = 82
$PING_W = 52
$TARGET_H = 46
$FLOAT_H = 24
$COMPASS_W = 560
$PET_H = 80
$GROUP_W = 3 + 2 * 217; $GROUP_H = 3 + 4 * 46
$STATS_H = 100
$QUICK_PITCH = 42
$FOOT = 8
$FONT_DEFAULT = '13'; $FONT_CLUSTER = '15'
$NEED_W = 2 * $PANE + 2 * $GAP + $COLUMN

function Get-Spots([int]$sw, [int]$sh, [int]$bars) {
    $cx = [int][math]::Floor(($sw - $COLUMN) / 2)
    $left = $cx - $GAP - $PANE
    $right = $cx + $COLUMN + $GAP + (($sw - $COLUMN) % 2)
    $q1 = $sh - $FOOT - $QUICK_PITCH * $bars
    $fy = $q1 - $FLOAT_H
    $top = $fy - 70 - $TARGET_H
    $s = @{}
    $names = @('Quickbar', 'Quickbar2', 'Quickbar3')
    for ($k = 0; $k -lt 3; $k++) {
        if ($k -lt $bars) { $y = $q1 + $QUICK_PITCH * $k } else { $y = $top - $QUICK_PITCH * ($k - $bars + 1) }
        $s[$names[$k]] = @($cx, $y)
    }
    $s['NewSummary'] = @(($cx - 8), ($fy - $VITALS_H))
    $s['FloatTarget'] = @($cx, $top)
    $s['FloatRealmXP'] = @($cx, $fy)
    $s['LagMeter'] = @(($cx + $COLUMN - $PING_W), $fy)
    $s['Custom3'] = @($right, ($sh - $STATS_H))
    $s['Custom4'] = @($cx, ($sh - $FOOT))
    $s['MiniPet'] = @($cx, ($top - $PET_H))
    $gx = $right + $PANE + $GAP - 3
    $gy = [math]::Min($top - 3, $sh - $GROUP_H)
    if ($gx + $GROUP_W -gt $sw) {
        # no room beside the cluster: the group stands on the combat pane, flush with its right edge
        $gx = $right + $PANE - $GROUP_W
        $gy = [math]::Max(0, $top - $GAP - $GROUP_H)
    }
    $s['MiniGroup'] = @($gx, $gy)
    $s['chat'] = @($left, $top, $PANE, ($sh - $top))
    $s['combat'] = @($right, $top, $PANE, ($sh - $top - $STATS_H - $GAP))
    return $s
}

# ---- a character file is a list of lines; windows live in its [Panels] section as  Name=x,y,...
function Find-Panel($lines, [string]$key) {
    $in = $false
    $want = $key.ToLower() + '='
    for ($i = 0; $i -lt $lines.Count; $i++) {
        $t = $lines[$i].Trim()
        if ($t.StartsWith('[')) { $in = ($t.ToLower() -eq '[panels]') }
        elseif ($in -and $t.ToLower().StartsWith($want)) { return $i }
    }
    return -1
}

function Get-Fields($lines, [int]$i) {
    $t = $lines[$i].Trim()
    return ,@($t.Substring($t.IndexOf('=') + 1).Split(','))
}

function Set-Fields($lines, [int]$i, [string]$key, $fields) {
    $new = $key + '=' + ($fields -join ',')
    if ($lines[$i].Trim() -cne $new) { $lines[$i] = $new; return $true }
    return $false
}

function Move-Panel($lines, [string]$key, $spot) {
    $i = Find-Panel $lines $key
    if ($i -lt 0) { return $false }
    $f = Get-Fields $lines $i
    if ($f.Count -lt 2) { return $false }
    $f[0] = "$($spot[0])"; $f[1] = "$($spot[1])"
    return (Set-Fields $lines $i $key $f)
}

function Set-Field($lines, [string]$key, [int]$index, [string]$value) {
    $i = Find-Panel $lines $key
    if ($i -lt 0) { return $false }
    $f = Get-Fields $lines $i
    if ($f.Count -le $index) { return $false }
    $f[$index] = $value
    return (Set-Fields $lines $i $key $f)
}

function Set-Solid($lines, [string]$key) {
    # the art carries its own transparency: a window of five fields (x,y,open,alpha,scale) is drawn at full strength
    $i = Find-Panel $lines $key
    if ($i -lt 0) { return $false }
    $f = Get-Fields $lines $i
    if ($f.Count -ne 5 -or $f[3] -notmatch '^\d+$' -or [int]$f[3] -ge 100) { return $false }
    $f[3] = '100'
    return (Set-Fields $lines $i $key $f)
}

function Test-Open($lines, [string]$key) {
    $i = Find-Panel $lines $key
    if ($i -lt 0) { return $false }
    $f = Get-Fields $lines $i
    return ($f.Count -ge 3 -and $f[2] -eq '1')
}

function Add-Custom($lines, [string]$key, $spot) {
    # CustomN=x,y,alpha,scale,open: the stats block (Custom3) and the column's foot (Custom4).  Added when the
    # client has never written the line.  Returns the list (a new one if a line was inserted).
    $i = Find-Panel $lines $key
    if ($i -ge 0) {
        $f = Get-Fields $lines $i
        if ($f.Count -eq 5) {
            $f[0] = "$($spot[0])"; $f[1] = "$($spot[1])"; $f[2] = '100'; $f[4] = '1'
            [void](Set-Fields $lines $i $key $f)
        }
        return ,$lines
    }
    $at = -1; $in = $false
    for ($j = 0; $j -lt $lines.Count; $j++) {
        $t = $lines[$j].Trim()
        if ($t.StartsWith('[')) { $in = ($t.ToLower() -eq '[panels]') }
        elseif ($in -and $t -ne '') { $at = $j }
    }
    if ($at -lt 0) { return ,$lines }
    $out = New-Object System.Collections.Generic.List[string]
    for ($j = 0; $j -lt $lines.Count; $j++) {
        $out.Add($lines[$j])
        if ($j -eq $at) { $out.Add("$key=$($spot[0]),$($spot[1]),100,100,1") }
    }
    return ,$out
}

function Set-Chat($lines, $spots) {
    # Main and its tabs take the chat pane; Combat and whatever is tabbed in with it the pane over the stats.
    # ChatWindowN=name,x,y,w,h,alpha,alpha,font size,...   Returns $true when a window named Combat was found.
    $rows = @()
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match '^\s*ChatWindow(\d+)=(.*)$') {
            $n = [int]$Matches[1]                              # kept now: the next -match replaces $Matches
            $f = @($Matches[2].Split(','))
            $whole = $true
            for ($k = 1; $k -le 4; $k++) { if ($f.Count -lt 5 -or $f[$k] -notmatch '^-?\d+$') { $whole = $false } }
            if ($whole) { $rows += ,@($i, $n, $f) }
        }
    }
    $main = $null; $combat = $null
    foreach ($r in $rows) { if ($r[1] -eq 0) { $main = "$($r[2][1]),$($r[2][2])" } }
    if ($null -eq $main) { return $false }
    $lowest = -1                                           # the Combat window with the lowest number counts
    foreach ($r in $rows) {
        $at = "$($r[2][1]),$($r[2][2])"
        if ($r[2][0].Trim().ToLower() -eq 'combat' -and $at -ne $main -and ($lowest -lt 0 -or $r[1] -lt $lowest)) { $lowest = $r[1]; $combat = $at }
    }
    foreach ($r in $rows) {
        $f = $r[2]
        $at = "$($f[1]),$($f[2])"
        if ($at -eq $main) { $rect = $spots['chat'] }
        elseif ($null -ne $combat -and $at -eq $combat) { $rect = $spots['combat'] }
        else { continue }
        for ($k = 0; $k -lt 4; $k++) { $f[$k + 1] = "$($rect[$k])" }
        if ($f.Count -ge 8 -and $f[7] -eq $FONT_DEFAULT) { $f[7] = $FONT_CLUSTER }
        $lines[$r[0]] = "ChatWindow$($r[1])=" + ($f -join ',')
    }
    return ($null -ne $combat)
}

function Set-Layout($lines, [int]$sw, [int]$sh, [int]$bars) {
    # returns @(lines, combat window found)
    $s = Get-Spots $sw $sh $bars
    $names = @('Quickbar', 'Quickbar2', 'Quickbar3')
    for ($k = 0; $k -lt 3; $k++) {
        [void](Move-Panel $lines $names[$k] $s[$names[$k]])
        if ($k -lt $bars) { $open = '1' } else { $open = '0' }
        [void](Set-Field $lines $names[$k] 2 $open)
    }
    foreach ($key in @('NewSummary', 'FloatTarget', 'FloatRealmXP', 'LagMeter', 'MiniGroup', 'MiniPet')) { [void](Move-Panel $lines $key $s[$key]) }
    # the level bar stands exactly where the realm bar does; this server has no champion levels
    [void](Move-Panel $lines 'FloatLevelXP' $s['FloatRealmXP'])
    [void](Move-Panel $lines 'FloatChampXP' $s['FloatRealmXP'])
    [void](Set-Field $lines 'FloatChampXP' 2 '0')
    # the pieces the block is made of are shown: vitals, target, connection lights, and one of the two progress bars
    foreach ($key in @('NewSummary', 'FloatTarget', 'LagMeter')) { [void](Set-Field $lines $key 2 '1') }
    if (-not (Test-Open $lines 'FloatLevelXP') -and -not (Test-Open $lines 'FloatRealmXP')) { [void](Set-Field $lines 'FloatRealmXP' 2 '1') }
    foreach ($key in @('NewSummary', 'FloatTarget', 'MiniGroup', 'MiniPet', 'FloatRealmXP', 'FloatLevelXP')) { [void](Set-Solid $lines $key) }
    [void](Move-Panel $lines 'Compass' @([int][math]::Floor(($sw - $COMPASS_W) / 2), 0))
    [void](Set-Field $lines 'TimeDisplay' 2 '0')            # the time is on the compass
    $lines = Add-Custom $lines 'Custom3' $s['Custom3']
    $lines = Add-Custom $lines 'Custom4' $s['Custom4']
    $combat = Set-Chat $lines $s
    return @($lines, $combat)
}

# ------------------------------------------------------------------------------------------------------------
Write-Host 'Funk UI layout'
Write-Host ''

if (Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like 'game1127*' }) {
    Write-Host 'The game is running. Close it first: it saves its own window positions when you log out,'
    Write-Host 'which would undo this. Nothing was changed.'
    exit 1
}

if ($SettingsDir -eq '') {
    $root = Join-Path $env:APPDATA 'Electronic Arts\Dark Age of Camelot'
    $SettingsDir = Join-Path $root 'Blackthorn'
    if (-not (Test-Path -LiteralPath $SettingsDir)) {
        Write-Host "No Blackthorn settings folder at $SettingsDir"
        $found = @()
        if (Test-Path -LiteralPath $root) { $found = @(Get-ChildItem -LiteralPath $root -Directory | Where-Object { @(Get-ChildItem -LiteralPath $_.FullName -Filter '*.ini').Count -gt 0 }) }
        if ($found.Count -eq 0) {
            Write-Host 'No character files were found. Log in with a character once, log out, and run this again.'
            exit 1
        }
        Write-Host 'Folders with character files:'
        for ($i = 0; $i -lt $found.Count; $i++) { Write-Host "  $($i + 1). $($found[$i].Name)" }
        $pick = Read-Host 'Number of the folder to use (Enter to cancel)'
        if ($pick -notmatch '^\d+$' -or [int]$pick -lt 1 -or [int]$pick -gt $found.Count) { Write-Host 'Cancelled. Nothing was changed.'; exit 1 }
        $SettingsDir = $found[[int]$pick - 1].FullName
    }
}
if (-not (Test-Path -LiteralPath $SettingsDir)) { Write-Host "Folder not found: $SettingsDir"; exit 1 }
Write-Host "Character files: $SettingsDir"

if ($Width -le 0 -or $Height -le 0) {
    $dat = Join-Path $SettingsDir 'user.dat'
    if (Test-Path -LiteralPath $dat) {
        foreach ($line in (Get-Content -LiteralPath $dat)) {
            if ($line -match '^\s*screen_width\s*=\s*(\d+)\s*$') { $Width = [int]$Matches[1] }
            elseif ($line -match '^\s*screen_height\s*=\s*(\d+)\s*$') { $Height = [int]$Matches[1] }
        }
    }
}
if ($Width -le 0 -or $Height -le 0) {
    $typed = Read-Host 'Game resolution, for example 2560x1440'
    if ($typed -match '^\s*(\d+)\s*[xX]\s*(\d+)\s*$') { $Width = [int]$Matches[1]; $Height = [int]$Matches[2] }
    else { Write-Host 'That is not a resolution. Nothing was changed.'; exit 1 }
}
Write-Host "Game resolution: $Width x $Height"
if ($Width -lt $NEED_W -or $Height -lt 600) {
    Write-Host "The block is $NEED_W pixels wide and does not fit this resolution. Nothing was changed;"
    Write-Host 'place the windows by hand.'
    exit 1
}

if ($Bars -lt 1 -or $Bars -gt 3) {
    $typed = Read-Host 'How many action bars do you use (1, 2 or 3)?'
    if ($typed -notmatch '^[123]$') { Write-Host 'Cancelled. Nothing was changed.'; exit 1 }
    $Bars = [int]$typed
}

$latin = [Text.Encoding]::GetEncoding(28591)
$files = @()
foreach ($f in @(Get-ChildItem -LiteralPath $SettingsDir -Filter '*.ini' | Sort-Object Name)) {
    if ($f.Extension -ne '.ini') { continue }             # the filter also matches names that only start with .ini
    $raw = [IO.File]::ReadAllText($f.FullName, $latin)
    if ($raw.Contains("`r`n")) { $nl = "`r`n" } else { $nl = "`n" }
    $lines = New-Object System.Collections.Generic.List[string]
    foreach ($l in ($raw -split $nl)) { $lines.Add($l) }
    if ((Find-Panel $lines 'Quickbar') -lt 0) { continue }
    $files += ,@($f, $lines, $nl, $raw)
}
if ($files.Count -eq 0) {
    Write-Host 'No character files with saved windows were found. Log in with a character once, log out, and run this again.'
    exit 1
}
Write-Host ''
Write-Host "Characters: $((($files | ForEach-Object { $_[0].BaseName }) -join ', '))"
Write-Host "The cluster will be placed for $Bars action bar(s). A copy of each file is kept next to it."
if (-not $Yes) {
    $ok = Read-Host 'Go ahead? (Y/N)'
    if ($ok -notmatch '^[yY]') { Write-Host 'Cancelled. Nothing was changed.'; exit 1 }
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$noCombat = @()
foreach ($entry in $files) {
    $file = $entry[0]
    $result = Set-Layout $entry[1] $Width $Height $Bars
    $text = ($result[0] -join $entry[2])
    if (-not $result[1]) { $noCombat += $file.BaseName }
    if ($text -ceq $entry[3]) { Write-Host "  $($file.Name): already in place"; continue }
    Copy-Item -LiteralPath $file.FullName -Destination ($file.FullName + ".before-funk-layout-$stamp")
    [IO.File]::WriteAllText($file.FullName, $text, $latin)
    Write-Host "  $($file.Name): placed"
}
Write-Host ''
Write-Host 'Done. Start the game.'
if ($noCombat.Count -gt 0) {
    Write-Host ''
    Write-Host "No chat window named Combat for: $($noCombat -join ', ')."
    Write-Host 'The space above the stats is meant for it: make a chat window called Combat in game, log out,'
    Write-Host 'and run this again.'
}
Write-Host "To undo: copy a .before-funk-layout-$stamp file back over the .ini it was made from."
