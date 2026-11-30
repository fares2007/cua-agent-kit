#Requires -Version 5.1
<#
.SYNOPSIS
Install cua-driver and configure supported coding-agent MCP clients on Windows.

.PARAMETER Agents
Comma-separated agent names: antigravity, claude, codex, cursor, gemini, devin.
When omitted, installed agents are detected from their config directories/CLIs.

.PARAMETER HybridSkills
Optional comma-separated hybrid skill names under skills/hybrid/ (or "all") to install alongside core skills.

.PARAMETER SkipPathUpdate
When falling back to GitHub Releases to install cua-driver, do not add its bin directory to the User PATH.

.PARAMETER DryRun
Print every planned change without writing files or running the driver installer.
#>
[CmdletBinding()]
param(
    [string[]]$Agents = @(),
    [string[]]$HybridSkills = @(),
    [switch]$DryRun,
    [string]$DriverPath = "",
    [switch]$SkipDriverInstall,
    [switch]$SkipPathUpdate,
    [switch]$NoSkills
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$KitRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Supported = @("antigravity", "claude", "codex", "cursor", "gemini", "devin")
$Changes = New-Object System.Collections.Generic.List[string]
$Manual = New-Object System.Collections.Generic.List[string]

function Write-Plan([string]$Message) {
    if ($DryRun) { Write-Host "[dry-run] $Message" } else { Write-Host $Message }
}

function Backup-File([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    $stamp = Get-Date -Format "yyyyMMddHHmmss"
    $backup = "$Path.bak-$stamp"
    if ($DryRun) {
        Write-Plan "would back up $Path to $backup"
        return $backup
    }
    Copy-Item -LiteralPath $Path -Destination $backup -Force
    $script:Changes.Add("backup: $backup")
    return $backup
}

function Resolve-Driver {
    if ($DriverPath) {
        if (Test-Path -LiteralPath $DriverPath) { return (Resolve-Path -LiteralPath $DriverPath).Path }
        throw "DriverPath does not exist: $DriverPath"
    }
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\Cua\cua-driver\bin\cua-driver.exe",
        "$env:LOCALAPPDATA\Programs\trycua\cua-driver-rs\bin\cua-driver.exe"
    )
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate) { return (Resolve-Path -LiteralPath $candidate).Path }
    }
    $command = Get-Command cua-driver.exe -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    return $null
}

function Select-GitHubDriverAsset([object[]]$Releases, [string]$Arch) {
    $pattern = "cua-driver-rs-.*-windows-$Arch-binary\.zip$"
    foreach ($release in $Releases) {
        $tagProp = $release.PSObject.Properties["tag_name"]
        if ($null -eq $tagProp -or [string]::IsNullOrWhiteSpace([string]$tagProp.Value)) { continue }
        $tag = [string]$tagProp.Value
        if ($tag -notmatch '^cua-driver-rs-v' -or $tag -match '^nightly-') { continue }
        $assetsProp = $release.PSObject.Properties["assets"]
        if ($null -eq $assetsProp -or $null -eq $assetsProp.Value) { continue }
        foreach ($asset in @($assetsProp.Value)) {
            $nameProp = $asset.PSObject.Properties["name"]
            $urlProp = $asset.PSObject.Properties["browser_download_url"]
            if ($null -eq $nameProp -or $null -eq $urlProp) { continue }
            $assetName = [string]$nameProp.Value
            if ($assetName -match $pattern) {
                return [pscustomobject]@{
                    Tag = $tag
                    AssetName = $assetName
                    DownloadUrl = [string]$urlProp.Value
                }
            }
        }
    }
    return $null
}

function Install-DriverFromGitHubRelease {
    $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "arm64" } else { "x86_64" }
    $releases = @(Invoke-RestMethod -Headers @{ "User-Agent" = "cua-agent-kit-installer" } -Uri "https://api.github.com/repos/trycua/cua/releases?per_page=30")
    $asset = Select-GitHubDriverAsset -Releases $releases -Arch $arch
    if ($null -eq $asset) {
        throw "could not find a Windows ($arch) cua-driver release asset on trycua/cua GitHub releases"
    }
    $bin = Join-Path $env:LOCALAPPDATA "Programs\Cua\cua-driver\bin"
    $zip = Join-Path $env:TEMP "cua-driver-$($asset.Tag)-$PID.zip"
    New-Item -ItemType Directory -Force -Path $bin | Out-Null
    try {
        Invoke-WebRequest -UseBasicParsing -Headers @{ "User-Agent" = "cua-agent-kit-installer" } -Uri $asset.DownloadUrl -OutFile $zip
        Expand-Archive -LiteralPath $zip -DestinationPath $bin -Force
    } finally {
        Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
    }
    $exe = Join-Path $bin "cua-driver.exe"
    if (-not (Test-Path -LiteralPath $exe)) {
        throw "GitHub release extraction completed but cua-driver.exe was not found in $bin"
    }
    if (-not $SkipPathUpdate) {
        $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
        $entries = @()
        if (-not [string]::IsNullOrWhiteSpace($userPath)) {
            $entries = @($userPath -split ';' | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
        }
        $alreadyOnPath = @($entries | Where-Object { $_.TrimEnd('\').Equals($bin.TrimEnd('\'), [System.StringComparison]::OrdinalIgnoreCase) }).Count -gt 0
        if (-not $alreadyOnPath) {
            $newUserPath = if ($entries.Count -gt 0) { ($entries -join ';') + ";" + $bin } else { $bin }
            [Environment]::SetEnvironmentVariable("Path", $newUserPath, "User")
            $script:Changes.Add("user PATH: $bin")
        }
        $env:Path = "$bin;$env:Path"
    }
    $script:Changes.Add("driver: $exe (from GitHub release $($asset.Tag))")
    return $exe
}

function Install-DriverIfNeeded {
    $existing = Resolve-Driver
    if ($existing) { return $existing }
    if ($SkipDriverInstall) { throw "cua-driver was not found and -SkipDriverInstall was set" }
    if ($DryRun) {
        Write-Plan "would install cua-driver with: irm https://cua.ai/driver/install.ps1 | iex (fallback: trycua/cua GitHub releases)"
        return "C:\\Path\\To\\cua-driver.exe"
    }
    $installer = Join-Path $env:TEMP "cua-driver-install-$PID.ps1"
    try {
        Invoke-WebRequest -UseBasicParsing -Uri "https://cua.ai/driver/install.ps1" -OutFile $installer
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $installer
    } catch {
        Write-Warning "official cua.ai installer failed ($($_.Exception.Message)); falling back to trycua/cua GitHub releases"
        Install-DriverFromGitHubRelease | Out-Null
    } finally {
        Remove-Item -LiteralPath $installer -Force -ErrorAction SilentlyContinue
    }
    $installed = Resolve-Driver
    if (-not $installed) { throw "cua-driver installer completed but the executable was not found" }
    return $installed
}

function Get-PropertyValue($Object, [string]$Name) {
    $property = $Object.PSObject.Properties[$Name]
    if ($null -eq $property) { return $null }
    return $property.Value
}

function Merge-McpJson([string]$Path, [string]$Driver, [bool]$IncludeType) {
    $object = [pscustomobject]@{}
    if (Test-Path -LiteralPath $Path) {
        $raw = Get-Content -LiteralPath $Path -Raw
        if (-not [string]::IsNullOrWhiteSpace($raw)) {
            $parsed = $raw | ConvertFrom-Json
            if ($parsed -isnot [System.Management.Automation.PSCustomObject]) {
                throw "refusing to merge non-object JSON: $Path"
            }
            $object = $parsed
        }
    }
    $servers = Get-PropertyValue $object "mcpServers"
    if ($null -eq $servers) {
        $servers = [pscustomobject]@{}
        $object | Add-Member -NotePropertyName "mcpServers" -NotePropertyValue $servers -Force
    } elseif ($servers -isnot [System.Management.Automation.PSCustomObject]) {
        throw "refusing to merge non-object mcpServers in $Path"
    }
    $entry = [pscustomobject]@{
        command = ($Driver -replace '\\', '/')
        args = @("mcp")
    }
    if ($IncludeType) { $entry | Add-Member -NotePropertyName "type" -NotePropertyValue "stdio" -Force }
    $existing = Get-PropertyValue $servers "cua-driver"
    $same = $false
    if ($null -ne $existing -and $existing -is [System.Management.Automation.PSCustomObject]) {
        $rawArgs = Get-PropertyValue $existing "args"
        $existingArgs = if ($null -eq $rawArgs) { @() } else { @($rawArgs) }
        $same = ((Get-PropertyValue $existing "command") -eq $entry.command) -and
            (($existingArgs -join "|") -eq "mcp") -and
            ((-not $IncludeType) -or ((Get-PropertyValue $existing "type") -eq "stdio"))
    }
    if ($same) {
        Write-Host "unchanged: $Path"
        return
    }
    Backup-File $Path | Out-Null
    $servers | Add-Member -NotePropertyName "cua-driver" -NotePropertyValue $entry -Force
    $json = $object | ConvertTo-Json -Depth 40
    if ($DryRun) {
        Write-Plan "would write cua-driver MCP entry to $Path"
        return
    }
    $parent = Split-Path -Parent $Path
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    [System.IO.File]::WriteAllText($Path, $json + [Environment]::NewLine, [System.Text.UTF8Encoding]::new($false))
    $script:Changes.Add("mcp config: $Path")
}

function Merge-CodexToml([string]$Path, [string]$Driver) {
    $forwardDriver = ($Driver -replace '\\', '/')
    $section = "[mcp_servers.cua-driver]`ncommand = `"$forwardDriver`"`nargs = [`"mcp`"]"
    $text = ""
    if (Test-Path -LiteralPath $Path) { $text = [System.IO.File]::ReadAllText($Path) }
    $pattern = '(?ms)^\[mcp_servers\.cua-driver\]\s*.*?(?=^\[|\z)'
    $newText = $text
    if ($text -match '(?m)^\[mcp_servers\.cua-driver\]') {
        $newText = [regex]::Replace($text, $pattern, ($section + "`n"), 1)
    } else {
        if ($newText.Length -gt 0 -and -not $newText.EndsWith("`n")) { $newText += "`n" }
        if ($newText.Length -gt 0) { $newText += "`n" }
        $newText += $section + "`n"
    }
    if ($newText -eq $text) {
        Write-Host "unchanged: $Path"
        return
    }
    Backup-File $Path | Out-Null
    if ($DryRun) {
        Write-Plan "would write cua-driver MCP section to $Path"
        return
    }
    $parent = Split-Path -Parent $Path
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    [System.IO.File]::WriteAllText($Path, $newText, [System.Text.UTF8Encoding]::new($false))
    $script:Changes.Add("mcp config: $Path")
}

function Test-DirectoryContentSame([string]$Source, [string]$Destination) {
    if (-not (Test-Path -LiteralPath $Destination)) { return $false }
    $sourceFiles = @(Get-ChildItem -LiteralPath $Source -Recurse -File | Sort-Object FullName)
    $destFiles = @(Get-ChildItem -LiteralPath $Destination -Recurse -File | Sort-Object FullName)
    if ($sourceFiles.Count -ne $destFiles.Count) { return $false }
    $sourceRel = @($sourceFiles | ForEach-Object { $_.FullName.Substring($Source.Length).TrimStart('\\') })
    $destRel = @($destFiles | ForEach-Object { $_.FullName.Substring($Destination.Length).TrimStart('\\') })
    if (($sourceRel -join "|") -ne ($destRel -join "|")) { return $false }
    for ($i = 0; $i -lt $sourceFiles.Count; $i++) {
        $sourceHash = (Get-FileHash -LiteralPath $sourceFiles[$i].FullName -Algorithm SHA256).Hash
        $destHash = (Get-FileHash -LiteralPath $destFiles[$i].FullName -Algorithm SHA256).Hash
        if ($sourceHash -ne $destHash) { return $false }
    }
    return $true
}

function Copy-DirectoryContent([string]$Source, [string]$Destination) {
    if (Test-DirectoryContentSame $Source $Destination) {
        Write-Host "unchanged: $Destination"
        return
    }
    if ($DryRun) {
        Write-Plan "would copy $Source to $Destination"
        return
    }
    if (Test-Path -LiteralPath $Destination) { Remove-Item -LiteralPath $Destination -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
    Copy-Item -Path (Join-Path $Source "*") -Destination $Destination -Recurse -Force
    $script:Changes.Add("skill: $Destination")
}

function Resolve-HybridSkills {
    $hybridRoot = Join-Path $KitRoot "skills\hybrid"
    $available = @()
    if (Test-Path -LiteralPath $hybridRoot) {
        $available = @(Get-ChildItem -LiteralPath $hybridRoot -Directory | Sort-Object Name | ForEach-Object { $_.Name.ToLowerInvariant() })
    }
    $requested = @($HybridSkills | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim().ToLowerInvariant() } | Where-Object { $_ })
    if ($requested.Count -eq 0) { return @() }
    if ($requested -contains "all") { return $available }
    $invalid = @($requested | Where-Object { $available -notcontains $_ })
    if ($invalid.Count -gt 0) {
        throw "unsupported hybrid skill(s): $($invalid -join ', '). Valid: $($available -join ', '), all"
    }
    return @($requested | Select-Object -Unique)
}

function Install-SkillBundle([string]$SkillsRoot, [string[]]$SelectedHybrid) {
    $skillSource = Join-Path $KitRoot "skills\cua-computer-use"
    $browserSkillSource = Join-Path $KitRoot "skills\hybrid\chromium-browser"
    $cascadeSkillSource = Join-Path $KitRoot "skills\small-model-cascade"
    Copy-DirectoryContent $skillSource (Join-Path $SkillsRoot "cua-computer-use")
    Copy-DirectoryContent $browserSkillSource (Join-Path $SkillsRoot "hybrid-chromium-browser")
    Copy-DirectoryContent $cascadeSkillSource (Join-Path $SkillsRoot "small-model-cascade")
    foreach ($app in $SelectedHybrid) {
        if ($app -eq "chromium-browser") { continue }
        $appSource = Join-Path $KitRoot "skills\hybrid\$app"
        Copy-DirectoryContent $appSource (Join-Path $SkillsRoot "hybrid-$app")
    }
}

function Install-Skills([string[]]$Selected, [string[]]$SelectedHybrid) {
    if ($NoSkills) { return }
    if ($Selected -contains "claude") {
        Install-SkillBundle (Join-Path $HOME ".claude\skills") $SelectedHybrid
    }
    if ($Selected -contains "antigravity") {
        Install-SkillBundle (Join-Path $HOME ".gemini\config\skills") $SelectedHybrid
    }
    if (@($Selected | Where-Object { $_ -in @("antigravity", "codex", "gemini", "devin") }).Count -gt 0) {
        Install-SkillBundle (Join-Path $HOME ".agents\skills") $SelectedHybrid
    }
    if ($Selected -contains "cursor") {
        $ruleDest = Join-Path $HOME ".cursor\rules\cua-computer-use.mdc"
        $body = [System.IO.File]::ReadAllText((Join-Path $KitRoot "rules\AGENTS.md"))
        $text = "---`ndescription: Use cua-driver for exact-window GUI automation`nalwaysApply: false`n---`n`n" + $body
        $existingRule = if (Test-Path -LiteralPath $ruleDest) { [System.IO.File]::ReadAllText($ruleDest) } else { "" }
        if ($existingRule -eq $text) {
            Write-Host "unchanged: $ruleDest"
        } elseif ($DryRun) {
            Write-Plan "would write Cursor rule $ruleDest"
        } else {
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $ruleDest) | Out-Null
            Backup-File $ruleDest | Out-Null
            [System.IO.File]::WriteAllText($ruleDest, $text, [System.Text.UTF8Encoding]::new($false))
            $script:Changes.Add("cursor rule: $ruleDest")
        }
    }
}

function Detect-Agents {
    $found = @()
    if ((Test-Path (Join-Path $HOME ".gemini")) -or (Get-Command antigravity -ErrorAction SilentlyContinue)) { $found += "antigravity" }
    if ((Test-Path (Join-Path $HOME ".claude")) -or (Get-Command claude -ErrorAction SilentlyContinue)) { $found += "claude" }
    if ((Test-Path (Join-Path $HOME ".codex")) -or (Get-Command codex -ErrorAction SilentlyContinue)) { $found += "codex" }
    if ((Test-Path (Join-Path $HOME ".cursor")) -or (Get-Command cursor -ErrorAction SilentlyContinue)) { $found += "cursor" }
    if (Get-Command gemini -ErrorAction SilentlyContinue) { $found += "gemini" }
    if (Test-Path (Join-Path $HOME ".config\devin")) { $found += "devin" }
    if ($found.Count -eq 0) { $found = @("antigravity", "claude", "codex", "cursor", "gemini") }
    return $found | Select-Object -Unique
}

$selected = @($Agents | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim().ToLowerInvariant() } | Where-Object { $_ })
if ($selected.Count -eq 0) { $selected = Detect-Agents }
$invalid = $selected | Where-Object { $Supported -notcontains $_ }
if ($invalid) { throw "unsupported agent(s): $($invalid -join ', '). Supported: $($Supported -join ', ')" }
$selected = $selected | Select-Object -Unique
$selectedHybrid = Resolve-HybridSkills

$driver = Install-DriverIfNeeded
if (-not $DryRun) {
    $version = (& $driver --version 2>&1 | Select-Object -First 1)
    Write-Host "cua-driver: $driver ($version)"
} else {
    Write-Host "cua-driver: $driver"
}

foreach ($agent in $selected) {
    switch ($agent) {
        "antigravity" { Merge-McpJson (Join-Path $HOME ".gemini\config\mcp_config.json") $driver $false }
        "claude" { Merge-McpJson (Join-Path $HOME ".claude.json") $driver $true }
        "cursor" { Merge-McpJson (Join-Path $HOME ".cursor\mcp.json") $driver $true }
        "gemini" { Merge-McpJson (Join-Path $HOME ".gemini\settings.json") $driver $false }
        "codex" { Merge-CodexToml (Join-Path $HOME ".codex\config.toml") $driver }
        "devin" {
            $path = Join-Path $HOME ".config\devin\config.json"
            $Manual.Add("Devin: this installer does not write $path because the schema could not be verified without running devin CLI. Add an MCP server named cua-driver with command '$driver' and args ['mcp'], or confirm your Devin version's documented schema first.")
        }
    }
}
Install-Skills $selected $selectedHybrid

$agentBrowser = Get-Command agent-browser -ErrorAction SilentlyContinue
$agentBrowserPath = if ($agentBrowser) {
    $agentBrowser.Source
} else {
    $standaloneAgentBrowser = Join-Path $env:LOCALAPPDATA "Programs\agent-browser\agent-browser.exe"
    if (Test-Path -LiteralPath $standaloneAgentBrowser) { $standaloneAgentBrowser } else { $null }
}
if ($agentBrowserPath) {
    Write-Host "browser lane: agent-browser detected at $agentBrowserPath (winner for DOM/page work; use cua-driver for exact-window/browser chrome)"
} else {
    $Manual.Add("Optional browser lane: install agent-browser 0.43.0 or newer for DOM/page work — either 'npm install -g agent-browser@0.43.0 && agent-browser install', or download agent-browser-win32-x64.exe from https://github.com/vercel-labs/agent-browser/releases/latest and run 'agent-browser.exe install' (no Node.js required). cua-driver remains installed for exact-window browser control.")
}

$cascadeTool = Join-Path $KitRoot "tools\cascade_form.py"
if (Test-Path -LiteralPath $cascadeTool) {
    Write-Host "cascade tool: tools/cascade_form.py present (two-phase form filling; needs torch + cua-s1-forms checkpoint + agent-browser; see skills/small-model-cascade)"
}

Write-Host ""
Write-Host "Selected agents: $($selected -join ', ')"
if ($Changes.Count) { Write-Host "Changes:"; $Changes | ForEach-Object { Write-Host "  $_" } } else { Write-Host "No files changed." }
if ($Manual.Count) { Write-Host "Manual step:"; $Manual | ForEach-Object { Write-Host "  $_" } }
Write-Host "Verify with: cua-driver doctor"
