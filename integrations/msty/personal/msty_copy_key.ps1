# Opens Msty Go > Settings > Tools and presses Msty Go's own copy button for the Built-in Server key,
# then returns to the app. Prints one line: "copied <first> <last>" (the two ends Msty Go itself shows
# unmasked), no_window or not_found:<step>. It never reads the clipboard or the key: the relay reads the
# clipboard, checks the key against those two ends and puts the owner's clipboard back.
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$A = [System.Windows.Automation.AutomationElement]
$process = Get-Process MstyGo -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $process) { 'no_window'; exit 0 }
$root = $A::FromHandle($process.MainWindowHandle)

function Find-Button($name) {
    # A name with * is a wildcard pattern, matched against every element's name.
    if ($name.Contains('*')) { $condition = [System.Windows.Automation.Condition]::TrueCondition }
    else { $condition = New-Object System.Windows.Automation.PropertyCondition($A::NameProperty, $name) }
    # Chromium builds its accessibility tree after the first query, so retry briefly.
    foreach ($attempt in 1..10) {
        $button = $root.FindAll('Descendants', $condition) |
            Where-Object { $_.Current.ControlType.ProgrammaticName -in 'ControlType.Button', 'ControlType.MenuItem' -and $_.Current.Name -like $name } |
            Select-Object -First 1
        if ($button) { return $button }
        Start-Sleep -Milliseconds 500
    }
}

function Invoke-Element($element) {
    # Menu buttons expose Expand rather than Invoke.
    $pattern = $null
    if ($element.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$pattern)) { $pattern.Invoke(); return $true }
    if ($element.TryGetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern, [ref]$pattern)) { $pattern.Expand(); return $true }
    return $false
}

function Press($name) {
    $button = Find-Button $name
    if (-not $button -or -not (Invoke-Element $button)) { "not_found:$name"; exit 0 }
    Start-Sleep -Milliseconds 800
}

function Back {
    $button = Find-Button 'Back to app'
    if ($button) { $null = Invoke-Element $button }
}

if (-not (Find-Button 'Back to app')) {
    # The account menu may already be open from an earlier attempt.
    $condition = New-Object System.Windows.Automation.PropertyCondition($A::NameProperty, 'Settings')
    $menuOpen = $root.FindAll('Descendants', $condition) | Where-Object { $_.Current.ControlType.ProgrammaticName -eq 'ControlType.MenuItem' }
    # Signed out it is "Msty Account menu"; signed in, Msty Go adds the account ("Account menu for ...").
    if (-not $menuOpen) { Press '*Account menu*' }
    Press 'Settings'
}
Press 'Tools'
Start-Sleep -Seconds 2

# In the Built-in Server section the page reads: "Auth", the masked key (first four, dots, last four),
# then the copy button.
$all = $root.FindAll('Descendants', [System.Windows.Automation.Condition]::TrueCondition)
$auth = -1
for ($i = 0; $i -lt $all.Count; $i++) {
    if ($all[$i].Current.ControlType.ProgrammaticName -eq 'ControlType.Text' -and $all[$i].Current.Name -eq 'Auth') { $auth = $i; break }
}
if ($auth -lt 0 -or $auth + 1 -ge $all.Count) { Back; 'not_found:Auth'; exit 0 }
$ends = @(([string]$all[$auth + 1].Current.Name) -split '[^A-Za-z0-9_-]+' | Where-Object { $_ })
if ($ends.Count -ne 2) { Back; 'not_found:masked key'; exit 0 }
$copy = $null
for ($i = $auth + 2; $i -lt [Math]::Min($all.Count, $auth + 6); $i++) {
    if ($all[$i].Current.ControlType.ProgrammaticName -eq 'ControlType.Button') { $copy = $all[$i]; break }
}
if (-not $copy -or -not (Invoke-Element $copy)) { Back; 'not_found:copy button'; exit 0 }
Start-Sleep -Milliseconds 800
Back
"copied $($ends[0]) $($ends[1])"
