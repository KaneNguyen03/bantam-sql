param([string]$Slot, [int]$Number = 0, [int]$WaitMinutes = 15)
$ErrorActionPreference = 'Stop'
Add-Type -Namespace Run -Name Power -MemberDefinition @'
[StructLayout(LayoutKind.Sequential)]
public struct Throttling { public uint Version; public uint ControlMask; public uint StateMask; }
[DllImport("kernel32.dll", SetLastError = true)]
public static extern bool SetProcessInformation(IntPtr process, int kind, ref Throttling state, uint size);
'@
$until = (Get-Date).AddMinutes($WaitMinutes)
while ($Number -eq 0) {
    if ((Get-Date) -gt $until) { "NOT DONE: no slot file came in $WaitMinutes minutes"; exit 1 }
    $line = $null
    if (Test-Path -LiteralPath $Slot) { $line = Get-Content -LiteralPath $Slot -TotalCount 1 }
    if ($line -match '^job=bantam-generate .*pid=(\d+)$') { $Number = [int]$Matches[1] }
    elseif ($line) { "NOT DONE: the slot is another job's: $line"; exit 1 }
    else { Start-Sleep -Milliseconds 500 }
}
$run = Get-Process -Id $Number
if ($run.ProcessName -ne 'python') { "NOT DONE: process $Number is $($run.ProcessName), not python"; exit 1 }
$state = New-Object Run.Power+Throttling
$state.Version = 1
$state.ControlMask = 1
$state.StateMask = 0
$done = [Run.Power]::SetProcessInformation($run.Handle, 4, [ref]$state, 12)
"$Number $($run.ProcessName) $done"
if (-not $done) { "NOT DONE: Windows said no"; exit 1 }
