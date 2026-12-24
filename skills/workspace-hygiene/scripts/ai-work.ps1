# ai-work.ps1 - start a visible, autonomous worker for one project in its own window.
# It opens the Chrome profile that holds that project's accounts and starts Claude Code (with
# Claude in Chrome, permission mode auto), OpenCode with the free DeepSeek V4.1 Flash, Codex
# (sandboxed workspace-write, no prompts) or the Antigravity CLI (Gemini on the user's Google AI Pro
# plan, accept-edits mode) in the project folder, on the right Claude account.
# It never touches running sessions.
#
#   ai-work.ps1 <project> "<task>" [-Worker opencode|claude|codex|agy] [-Model <provider/model>] [-NoChrome] [-DryRun]
#   opencode (default): code work, free. claude: anything needing the browser or a Claude account.
#   agy: long documents, research write-ups and second opinions on Gemini (weekly Google quota).
#   -Mcp a,b: load these servers from the on-demand MCP library for this worker only (claude workers).
#   Other workers call a server per task with mcp-on-demand.py.
#
# Projects and their folder, Claude account and Chrome profile come from projects.json in
# $env:AI_BROWSER_HOME (default D:\job\ai-browser; local, no secrets). See projects.example.json.

param(
    [Parameter(Position = 0, Mandatory = $true)] [string]$Project,
    [Parameter(Position = 1)] [string]$Task = '',
    [ValidateSet('', 'opencode', 'claude', 'codex', 'agy')] [string]$Worker = '',
    [string]$Model = 'opencode/deepseek-v4.1-flash-free',
    [string[]]$Mcp = @(),
    [switch]$NoChrome,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$home_ = if ($env:AI_BROWSER_HOME) { $env:AI_BROWSER_HOME } else { 'D:\job\ai-browser' }
$mapFile = if ($env:AI_WORK_PROJECTS) { $env:AI_WORK_PROJECTS } else { Join-Path $home_ 'projects.json' }
if (-not (Test-Path $mapFile)) { throw "no project map at $mapFile (copy projects.example.json)" }
$map = Get-Content $mapFile -Raw | ConvertFrom-Json
$p = $map.$Project
if (-not $p) { throw "unknown project '$Project'; known: $(($map.PSObject.Properties.Name) -join ', ')" }
if (-not (Test-Path -LiteralPath $p.dir)) { throw "project folder missing: $($p.dir)" }
if (-not $Worker) { $Worker = if ($p.defaultWorker) { $p.defaultWorker } else { 'opencode' } }

$chrome = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe' -ErrorAction SilentlyContinue).'(default)'
$useChrome = ($Worker -eq 'claude') -and -not $NoChrome -and $p.chromeProfile -and $chrome

# The run files live in TEMP (small text only), one folder per launch.
$runDir = Join-Path $env:TEMP ("ai-work\{0}-{1}" -f $Project, (Get-Date -Format 'yyyyMMdd-HHmmss'))
$hint = @"
You are working on the $Project project in $($p.dir).
Work autonomously: do not stop to ask questions you can answer from the code, the notes or the
accounts map ($($p.accountsMap)). Ask only before something irreversible or outward-facing:
production deploys or writes, deleting data, sending messages, payments, sharing or publishing.
"@
if ($useChrome) {
    $hint += "`nFor browser work use Claude in Chrome in the Chrome profile '$($p.chromeProfile)' ($($p.chromeLabel)). Sign-in pages: stop and tell the user. Close the tabs you opened when done."
}
if ($p.docker) { $hint += "`nThis project runs in Docker (the engine is running). Build, run and test it with docker compose in the project folder." }
if ($p.rules) { $hint += "`nProject rules: $($p.rules)" }

$runner = @()
if ($p.claudeConfigDir) { $runner += "`$env:CLAUDE_CONFIG_DIR = '$($p.claudeConfigDir)'" }
$runner += "Set-Location -LiteralPath '$($p.dir)'"
$runner += "`$task = Get-Content -Raw -LiteralPath '$runDir\task.txt'"
if ($Worker -eq 'claude') {
    $flags = "--permission-mode auto --append-system-prompt-file '$runDir\hint.txt'"
    if ($useChrome) { $flags += ' --chrome' }
    if ($Mcp) { $flags += " --mcp-config '$runDir\mcp.json'" }
    $runner += "if (`$task.Trim()) { claude $flags `$task } else { claude $flags }"
} else {
    $runner += "`$full = `$task + [Environment]::NewLine + [Environment]::NewLine + (Get-Content -Raw -LiteralPath '$runDir\hint.txt')"
    if ($Worker -eq 'opencode') {
        # Own data folder: an expired key in the user's OpenCode settings blocks the free models.
        $runner += "`$env:XDG_DATA_HOME = '$env:LOCALAPPDATA\ai-work\opencode-data'"
        # The TUI's --prompt only pre-fills the box, so run the task first (it streams in this
        # window), then reopen the same session in the TUI for follow-ups.
        $runner += "if (`$task.Trim()) { opencode run --dir '$($p.dir)' -m '$Model' `$full; opencode '$($p.dir)' -m '$Model' --continue } else { opencode '$($p.dir)' -m '$Model' }"
    } elseif ($Worker -eq 'agy') {
        # Antigravity CLI: -Model is an agy model id (agy models); default Gemini Helium High.
        $agyModel = if ($PSBoundParameters.ContainsKey('Model')) { $Model } else { 'gemini-helium-high' }
        $agy = if ($env:AGY_EXE) { $env:AGY_EXE } else { 'D:\job\ai-tools\agy\bin\agy.exe' }
        $runner += "if (`$task.Trim()) { & '$agy' --mode accept-edits --model '$agyModel' -i `$full } else { & '$agy' --mode accept-edits --model '$agyModel' }"
    } else {
        $runner += "if (`$task.Trim()) { codex -C '$($p.dir)' -s workspace-write -a never `$full } else { codex -C '$($p.dir)' -s workspace-write -a never }"
    }
}

if ($DryRun) {
    "project : $Project -> $($p.dir)"
    "worker  : $Worker$(if ($p.claudeConfigDir) { " (config $($p.claudeConfigDir))" })"
    "mcp     : $(if ($Mcp) { ($Mcp -join ',') + $(if ($Worker -ne 'claude') { ' (claude workers only; use mcp-on-demand.py)' }) } else { 'global only' })"
    "chrome  : $(if ($useChrome) { "$($p.chromeProfile) ($($p.chromeLabel))" } else { 'none' })"
    "docker  : $(if ($p.docker) { 'needed; started if not running' } else { 'no' })"
    "runner  :"; $runner | ForEach-Object { "  $_" }
    return
}

New-Item -ItemType Directory -Force -Path $runDir | Out-Null
Set-Content -LiteralPath "$runDir\task.txt" -Value $Task -Encoding UTF8
Set-Content -LiteralPath "$runDir\hint.txt" -Value $hint -Encoding UTF8
Set-Content -LiteralPath "$runDir\run.ps1" -Value ($runner -join "`r`n") -Encoding UTF8
if ($Mcp -and $Worker -eq 'claude') {
    $libFile = if ($env:MCP_LIBRARY) { $env:MCP_LIBRARY } else { Join-Path $home_ 'mcp-library.json' }
    $lib = (Get-Content $libFile -Raw | ConvertFrom-Json).mcpServers
    $pick = [ordered]@{}
    foreach ($n in ($Mcp -split ',' | Where-Object { $_ })) {
        if (-not $lib.$n) { throw "unknown MCP server '$n'; known: $(($lib.PSObject.Properties.Name) -join ', ')" }
        $pick[$n] = $lib.$n
    }
    # UTF-8 without BOM: Claude Code reads this file as JSON
    [IO.File]::WriteAllText("$runDir\mcp.json", (@{ mcpServers = $pick } | ConvertTo-Json -Depth 6))
}

if ($p.docker) {
    # The project runs in Docker: make sure the engine is up before the worker starts.
    $ErrorActionPreference = 'Continue'   # PowerShell 5.1 turns docker's stderr into errors under Stop
    & docker info --format '{{.ServerVersion}}' 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) {
        $dd = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
        if (-not (Test-Path $dd)) { throw 'this project needs Docker, and Docker Desktop is not installed' }
        Start-Process -FilePath $dd
        $until = (Get-Date).AddMinutes(3)
        do { Start-Sleep -Seconds 5; & docker info --format '{{.ServerVersion}}' 2>$null | Out-Null } while ($LASTEXITCODE -ne 0 -and (Get-Date) -lt $until)
        if ($LASTEXITCODE -ne 0) { throw 'Docker did not start within 3 minutes' }
        'started Docker Desktop'
    }
    $ErrorActionPreference = 'Stop'
}
if ($useChrome) {
    Start-Process -FilePath $chrome -ArgumentList "--profile-directory=`"$($p.chromeProfile)`""
    Start-Sleep -Seconds 3   # let the profile's extension load before the session connects
}
$title = "ai-$Project-$Worker"
$wt = Get-Command wt.exe -ErrorAction SilentlyContinue
if ($wt) {
    Start-Process -FilePath $wt.Source -ArgumentList @('-w', 'new', '--title', $title, 'powershell', '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', "`"$runDir\run.ps1`"")
} else {
    Start-Process powershell -ArgumentList @('-NoExit', '-ExecutionPolicy', 'Bypass', '-File', "`"$runDir\run.ps1`"")
}
"started $Worker for $Project in a new window '$title'$(if ($useChrome) { "; Chrome profile $($p.chromeProfile)" })"
