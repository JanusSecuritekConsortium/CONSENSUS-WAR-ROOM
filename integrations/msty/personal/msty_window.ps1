# Finds Msty Go's own window for UI Automation. Dot-sourced by msty_wake.ps1 and msty_copy_key.ps1 (10.20.5).
# Not Get-Process's MainWindowHandle first: Windows can report a hidden, empty helper window of Msty Go instead
# ("ai.msty.go.desktop-siw"), as it did after Msty Go was started minimized. Every button search then found
# nothing, the key could not be fetched, and the owner had to copy it by hand.
function Get-MstyWindow {
    $A = [System.Windows.Automation.AutomationElement]
    $processes = @(Get-Process MstyGo -ErrorAction SilentlyContinue)
    foreach ($process in $processes) {
        $mine = New-Object System.Windows.Automation.PropertyCondition($A::ProcessIdProperty, $process.Id)
        $window = $A::RootElement.FindAll('Children', $mine) |
            Where-Object { $_.Current.Name -eq 'Msty Go' -or $_.Current.ClassName -eq 'Tauri Window' } |
            Select-Object -First 1
        if ($window) { return $window }
    }
    # A later Msty Go may rename its window: then the window Windows calls the main one, as before.
    $process = $processes | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
    if ($process) { return $A::FromHandle($process.MainWindowHandle) }
}
