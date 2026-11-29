# Removes Msty Go's server key from Windows clipboard history after the relay has saved it.
# Deletes only text items that look like that key: no spaces, 16-200 characters, starting with -First and
# ending with -Last (the two ends Msty Go shows unmasked). Prints one line: removed <n>, history_off or failed.
# It never prints the key.
param([Parameter(Mandatory = $true)][string]$First, [Parameter(Mandatory = $true)][string]$Last)
try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $C = [Windows.ApplicationModel.DataTransfer.Clipboard, Windows.ApplicationModel.DataTransfer, ContentType = WindowsRuntime]
    if (-not $C::IsHistoryEnabled()) { 'history_off'; exit 0 }
    $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
    function Wait-Result($operation, [Type]$type) {
        $task = $asTask.MakeGenericMethod($type).Invoke($null, @($operation)); $null = $task.Wait(10000); $task.Result
    }
    $history = Wait-Result ($C::GetHistoryItemsAsync()) ([Windows.ApplicationModel.DataTransfer.ClipboardHistoryItemsResult])
    if ($history.Status -ne 'Success') { 'failed'; exit 0 }
    $removed = 0
    foreach ($item in @($history.Items)) {
        if (-not $item.Content.Contains('Text')) { continue }
        $text = Wait-Result ($item.Content.GetTextAsync()) ([string])
        if ($text -and $text.Length -ge 16 -and $text.Length -le 200 -and $text -notmatch '\s' -and
            $text.StartsWith($First) -and $text.EndsWith($Last)) {
            if ($C::DeleteItemFromHistory($item)) { $removed++ }
        }
    }
    "removed $removed"
} catch { 'failed' }
