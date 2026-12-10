# Funk UI layout.  Started by layout.bat from the skin's folder (<game>\ui\custom), with the game closed.
# Stands the windows of the bottom block in their places for 1, 2 or 3 action bars: chat and the map on the left,
# the column (pet, target, vitals, stats, realm bar, action bars) in the middle, the character window, then combat
# over the RvR deaths feed with the group on top of it, on the right.  It changes window positions in your character files and nothing else; every file it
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
$COLUMN = 375; $PANE = 600; $GAP = 2; $MIN_PANE = 312
$BAR_W = $COLUMN - 8
$VITALS_H = 82
$PING_W = 52
$TARGET_H = 46
$FLOAT_H = 24
$COMPASS_W = 560
$PET_H = 80
$GROUP_W = 3 + 2 * 302; $GROUP_H = 3 + 4 * 44
$STATS_H = 80
$MAP_W = 270; $MAP_H = 270
$INV_W = 192; $INV_H = 448           # the client's own character window (paperdoll and bag, saved as Stats)
$QUICK_PITCH = 42
$FOOT = 8
$FONT_CLUSTER = 15
$DEATHS = @('dbs', 'deaths', 'rvr')  # a chat window of one of these names is the RvR deaths feed
$DEATHS_TENTHS = 4                   # of the right-hand pane, the deaths feed's part
$CHAT_KEYS = @('ChatColors', 'SystemMessages', 'ChatChannels', 'IgnoreChatScrolling')
$NEED_W = 2 * ($MIN_PANE + 2 * $GAP + $MAP_W) + $COLUMN

function Get-Spots([int]$sw, [int]$sh, [int]$bars) {
    $cx = [int][math]::Floor(($sw - $COLUMN) / 2)
    $inv = $cx + $COLUMN + $GAP + (($sw - $COLUMN) % 2)
    $pane = [math]::Max($MIN_PANE, [math]::Min($PANE, [math]::Min($cx - 2 * $GAP - $MAP_W, $sw - $inv - $INV_W - $GAP)))
    $left = $cx - $GAP - $MAP_W - $GAP - $pane
    $right = $inv + $INV_W + $GAP
    $q1 = $sh - $FOOT - $QUICK_PITCH * $bars
    $fy = $q1 - $FLOAT_H
    $sy = $fy - $STATS_H
    $top = $sy - 70 - $TARGET_H
    $s = @{}
    $names = @('Quickbar', 'Quickbar2', 'Quickbar3')
    for ($k = 0; $k -lt 3; $k++) {
        if ($k -lt $bars) { $y = $q1 + $QUICK_PITCH * $k } else { $y = $top - $QUICK_PITCH * ($k - $bars + 1) }
        $s[$names[$k]] = @($cx, $y)
    }
    $ch = [int][math]::Floor(($sh - $top - $GAP) * (10 - $DEATHS_TENTHS) / 10)
    $s['NewSummary'] = @(($cx - 8), ($sy - $VITALS_H))
    $s['FloatTarget'] = @($cx, $top)
    $s['FloatRealmXP'] = @($cx, $fy)
    $s['LagMeter'] = @(($cx + $COLUMN - $PING_W), $fy)
    $s['Custom3'] = @($cx, $sy)
    $s['Custom4'] = @($cx, ($sh - $FOOT))
    $s['MiniPet'] = @($cx, ($top - $PET_H))
    $s['Stats'] = @($inv, ($sh - $INV_H))
    $s['MapWindow'] = @(($cx - $GAP - $MAP_W), ($sh - $MAP_H))
    # on the combat pane, its top level with the character window's
    $s['MiniGroup'] = @([math]::Min($right - 3, $sw - $GROUP_W), ([math]::Min($sh - $INV_H, $top - $GAP - ($GROUP_H - 3)) - 3))
    $s['chat'] = @($left, $top, $pane, ($sh - $top))
    $s['combat'] = @($right, $top, $pane, $ch)
    $s['deaths'] = @($right, ($top + $ch + $GAP), $pane, ($sh - $top - $ch - $GAP))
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
    # Main and its tabs take the chat pane; Combat and its tabs the top of the right-hand pane; the RvR deaths feed
    # (a window called DBs, Deaths or RvR, tabbed anywhere) its own window under them.  The client hangs every tab
    # on the nearest window listed before it, so the windows are put in that order: Main and its tabs, anything
    # else, Combat and its tabs, the deaths feed.  A window's settings in [Chat] are numbered with it and move along.
    # ChatWindowN=name,x,y,w,h,alpha,alpha,font size,active,?,head   Returns $true when a Combat window was found.
    $rows = @{}
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match '^\s*ChatWindow(\d+)=(.*)$') {
            $n = [int]$Matches[1]                              # kept now: the next -match replaces $Matches
            $f = @($Matches[2].Split(','))
            $whole = $true
            for ($k = 1; $k -le 4; $k++) { if ($f.Count -lt 5 -or $f[$k] -notmatch '^-?\d+$') { $whole = $false } }
            if ($whole) { $rows[$n] = @($i, $f) }
        }
    }
    if (-not $rows.ContainsKey(0)) { return $false }
    $numbers = @($rows.Keys | Sort-Object)
    # a window is a head (its 11th field is 1) followed by its tabs; tabs keep stale corners once a window is
    # dragged in game, so the grouping goes by order, never by position
    $groups = New-Object System.Collections.Generic.List[object]
    foreach ($n in $numbers) {
        $f = $rows[$n][1]
        if ($groups.Count -eq 0 -or ($f.Count -ge 11 -and $f[10] -eq '1')) { $groups.Add((New-Object System.Collections.Generic.List[object])) }
        $groups[$groups.Count - 1].Add(@($n, $f))
    }
    $first = New-Object System.Collections.Generic.List[object]; $rest = New-Object System.Collections.Generic.List[object]
    $right = New-Object System.Collections.Generic.List[object]; $feed = New-Object System.Collections.Generic.List[object]
    $combat = $false
    for ($k = 0; $k -lt $groups.Count; $k++) {
        $members = $groups[$k]
        $head = $members[0][1][0].Trim().ToLower()
        if ($k -eq 0) { $target = $first; $rect = $spots['chat'] }
        elseif ($head -eq 'combat') { $target = $right; $rect = $spots['combat']; $combat = $true }
        elseif ($DEATHS -contains $head -and $feed.Count -eq 0) { $target = $feed; $rect = $spots['deaths'] }
        else { $target = $rest; $rect = $null }
        for ($j = 0; $j -lt $members.Count; $j++) {
            $n = $members[$j][0]; $f = $members[$j][1]
            if (($DEATHS -contains $f[0].Trim().ToLower()) -and -not [object]::ReferenceEquals($target, $feed) -and $feed.Count -eq 0) {
                $feed.Add(@($n, $f, $spots['deaths'], $true))      # a deaths tab leaves its window for its own
            } else {
                $target.Add(@($n, $f, $rect, ([object]::ReferenceEquals($target, $feed) -and $j -eq 0)))
            }
        }
    }
    $order = New-Object System.Collections.Generic.List[object]
    foreach ($part in @($first, $rest, $right, $feed)) { foreach ($item in $part) { $order.Add($item) } }
    $renumber = @{}
    for ($new = 0; $new -lt $order.Count; $new++) {
        $n = $order[$new][0]; $g = @($order[$new][1]); $rect = $order[$new][2]
        if ($null -ne $rect) {
            for ($k = 0; $k -lt 4; $k++) { $g[$k + 1] = "$($rect[$k])" }
            if ($g.Count -ge 8 -and $g[7] -match '^\d+$' -and [int]$g[7] -lt $FONT_CLUSTER) { $g[7] = "$FONT_CLUSTER" }
            if ($order[$new][3] -and $g.Count -ge 11) { $g[8] = '1'; $g[9] = '0'; $g[10] = '1' }
        }
        $renumber[$n] = $new
        $lines[$rows[$numbers[$new]][0]] = "ChatWindow$new=" + ($g -join ',')   # the lines keep their places, in the new order
    }
    $moved = $false
    foreach ($n in $renumber.Keys) { if ($renumber[$n] -ne $n) { $moved = $true } }
    if ($moved) {
        $slots = New-Object System.Collections.Generic.List[int]
        $values = @{}
        $pattern = '^\s*(' + ($CHAT_KEYS -join '|') + ')(\d+)=(.*)$'
        for ($i = 0; $i -lt $lines.Count; $i++) {
            if ($lines[$i] -match $pattern) {
                $key = $Matches[1]; $n = [int]$Matches[2]; $v = $Matches[3]
                if ($renumber.ContainsKey($n)) { $slots.Add($i); $values["$key|$($renumber[$n])"] = $v }
            }
        }
        $keys = @($values.Keys | Sort-Object { [int]($_.Split('|')[1]) }, { [array]::IndexOf($CHAT_KEYS, $_.Split('|')[0]) })
        for ($k = 0; $k -lt $slots.Count; $k++) {
            $parts = $keys[$k].Split('|')
            $lines[$slots[$k]] = "$($parts[0])$($parts[1])=$($values[$keys[$k]])"
        }
    }
    return $combat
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
    foreach ($key in @('NewSummary', 'FloatTarget', 'FloatRealmXP', 'LagMeter', 'MiniGroup', 'MiniPet', 'MapWindow')) { [void](Move-Panel $lines $key $s[$key]) }
    [void](Move-Panel $lines 'Stats' $s['Stats'])           # the character window, kept open: poisons are put on by hand
    [void](Set-Field $lines 'Stats' 2 '1')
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
    Write-Host 'The top of the right-hand pane is meant for it: make a chat window called Combat in game, log out,'
    Write-Host 'and run this again.'
}
Write-Host "To undo: copy a .before-funk-layout-$stamp file back over the .ini it was made from."
