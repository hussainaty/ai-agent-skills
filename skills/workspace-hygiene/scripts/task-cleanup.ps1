# task-cleanup.ps1 - run when an agent finishes a task: give back RAM and disk it used.
#
#   -Browsers a,b   close these ai-browser profiles (default: close those idle 10+ minutes)
#   -AllBrowsers    close every ai-browser profile the agents opened
#   -Pids 123,456   stop processes this task started (dev servers, watchers). Agent sessions,
#                   editors and system processes are refused.
#   -Scratch <dir>  delete this task's scratch folder; it must be inside $env:AI_SCRATCH
#                   (default D:\job\ai-scratch), never the root itself
#   -DryRun         report what would happen
#
# Then it reports free RAM and C:, and runs ai-cleanup.ps1 when C: is below -LowSpaceGB.

param(
    [string[]]$Browsers = @(),
    [switch]$AllBrowsers,
    [int[]]$Pids = @(),
    [string]$Scratch,
    [int]$LowSpaceGB = 20,
    [switch]$DryRun
)

$ErrorActionPreference = 'Continue'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$browserTool = Join-Path $here 'ai-browser.ps1'
$scratchRoot = if ($env:AI_SCRATCH) { $env:AI_SCRATCH } else { 'D:\job\ai-scratch' }
$cleanupScript = if ($env:AI_CLEANUP_SCRIPT) { $env:AI_CLEANUP_SCRIPT } else { Join-Path $env:USERPROFILE 'bin\ai-cleanup.ps1' }
# Never stopped by this script, whatever PID is passed: agent sessions and the desktop.
$protected = 'claude', 'codex', 'explorer', 'code', 'cursor', 't3', 'powershell', 'pwsh', 'bash',
             'cmd', 'conhost', 'windowsterminal', 'wininit', 'winlogon', 'csrss', 'lsass', 'services', 'svchost'
# A node process may be a dev server (stoppable) or an agent tool (never stopped).
$agentNode = 'claude', 'codex', 't3', 'agent-browser', 'mcp', 'remote-control', 'anthropic', 'openai'

function Say($m) { Write-Output ($(if ($DryRun) { "[dry-run] $m" } else { $m })) }

# 1. Browsers the agents opened
if ($AllBrowsers) { if ($DryRun) { Say 'close all ai-browser profiles' } else { & $browserTool close-all } }
elseif ($Browsers.Count) { foreach ($b in $Browsers) { if ($DryRun) { Say "close browser $b" } else { & $browserTool close $b } } }
else { if ($DryRun) { Say 'close ai-browser profiles idle 10+ minutes' } else { & $browserTool sweep -IdleMinutes 10 } }

# 2. Processes this task started
foreach ($id in $Pids) {
    $p = Get-Process -Id $id -ErrorAction SilentlyContinue
    if (-not $p) { Say "pid $id already gone"; continue }
    if ($protected -contains $p.ProcessName.ToLower()) { Say "refused to stop $($p.ProcessName) ($id): protected"; continue }
    if ($p.ProcessName -ieq 'node') {
        $cl = (Get-CimInstance Win32_Process -Filter "ProcessId=$id").CommandLine
        if (-not $cl -or ($agentNode | Where-Object { $cl -match [regex]::Escape($_) })) {
            Say "refused to stop node ($id): it looks like an agent tool or its command line is unreadable"; continue }
    }
    if ($DryRun) { Say "stop $($p.ProcessName) ($id) and its children" }
    else { & taskkill.exe /PID $id /T /F | Out-Null; Say "stopped $($p.ProcessName) ($id) and its children" }
}

# 3. Scratch folder
if ($Scratch) {
    $root = [IO.Path]::GetFullPath($scratchRoot).TrimEnd('\') + '\'
    $full = [IO.Path]::GetFullPath($Scratch).TrimEnd('\')
    if (-not $full.StartsWith($root, [StringComparison]::OrdinalIgnoreCase) -or $full.Length -le $root.Length) {
        Say "refused scratch '$Scratch': not inside $root"
    } elseif (-not (Test-Path -LiteralPath $full)) { Say "scratch $full already gone" }
    elseif ((Get-Item -LiteralPath $full).Attributes -band [IO.FileAttributes]::ReparsePoint) { Say "refused scratch '$full': it is a link" }
    elseif ($DryRun) { Say "delete $full" }
    else { Remove-Item -LiteralPath $full -Recurse -Force; Say "deleted $full" }
}

# 4. Report, and clear C: caches when space is low
$os = Get-CimInstance Win32_OperatingSystem
$cFree = (Get-PSDrive C).Free / 1GB
Say ("RAM free {0:N1} of {1:N1} GB; C: free {2:N1} GB" -f ($os.FreePhysicalMemory / 1MB), ($os.TotalVisibleMemorySize / 1MB), $cFree)
if ($cFree -lt $LowSpaceGB -and (Test-Path $cleanupScript)) {
    if ($DryRun) { Say "C: below $LowSpaceGB GB: would run $cleanupScript" }
    else {
        & powershell -NoProfile -ExecutionPolicy Bypass -File $cleanupScript -Force
        Say ("ran ai-cleanup; C: free now {0:N1} GB" -f ((Get-PSDrive C).Free / 1GB))
    }
}
