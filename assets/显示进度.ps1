param(
    [Parameter(Mandatory = $true)][string]$Python,
    [Parameter(Mandatory = $true)][string]$PythonScript,
    [Parameter(Mandatory = $true)][string]$WorkingDirectory,
    [int]$Jobs = 6,
    [double]$Scale = 1,
    [Parameter(Mandatory = $true)][string]$Out,
    [Parameter(Mandatory = $true)][string]$Log,
    [Parameter(Mandatory = $true)][string]$ErrLog,
    [Parameter(Mandatory = $true)][string]$PartsDir,
    [string]$Title = "和声分析视频"
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)

foreach ($p in @($Out, $Log, $ErrLog)) {
    $dir = Split-Path -Parent $p
    if ($dir -and -not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}
if (Test-Path -LiteralPath $Log) { Remove-Item -LiteralPath $Log -Force -ErrorAction SilentlyContinue }
if (Test-Path -LiteralPath $ErrLog) { Remove-Item -LiteralPath $ErrLog -Force -ErrorAction SilentlyContinue }

$argList = @(
    "`"$PythonScript`"",
    "--jobs", "$Jobs",
    "--scale", "$Scale",
    "--out", "`"$Out`""
)

Write-Host "[$Title] 启动渲染：$Jobs 进程，Scale=$Scale"
Write-Host "  输出：$Out"
Write-Host "  日志：$Log"
Write-Host ""

$sw = [System.Diagnostics.Stopwatch]::StartNew()
$proc = Start-Process -FilePath $Python `
    -ArgumentList $argList `
    -WorkingDirectory $WorkingDirectory `
    -RedirectStandardOutput $Log `
    -RedirectStandardError $ErrLog `
    -NoNewWindow `
    -PassThru

$totalParts = [Math]::Max(1, $Jobs * 3)
$doneParts = 0
$seenLines = 0
$lastStatus = ""

function Show-NewLogLines {
    param([ref]$Seen, [ref]$Total, [ref]$Done)
    if (-not (Test-Path -LiteralPath $Log)) { return }
    try {
        $lines = Get-Content -LiteralPath $Log -Encoding UTF8 -ErrorAction SilentlyContinue
        if ($null -eq $lines) { return }
        if ($lines -is [string]) { $lines = @($lines) }
        for ($i = $Seen.Value; $i -lt $lines.Count; $i++) {
            $ln = $lines[$i]
            if ($ln -match '(\d+)\s*段') {
                $Total.Value = [int]$Matches[1]
            }
            if ($ln -match '(\d+)\s*/\s*(\d+)\s*段完成') {
                $Done.Value = [int]$Matches[1]
                $Total.Value = [int]$Matches[2]
            }
            if ($ln.Trim().Length -gt 0) {
                Write-Host ("  " + $ln)
            }
        }
        $Seen.Value = $lines.Count
    } catch {}
}

while (-not $proc.HasExited) {
    Start-Sleep -Seconds 1
    Show-NewLogLines -Seen ([ref]$seenLines) -Total ([ref]$totalParts) -Done ([ref]$doneParts)

    $partFiles = @()
    $bytes = 0L
    if (Test-Path -LiteralPath $PartsDir) {
        $partFiles = @(Get-ChildItem -LiteralPath $PartsDir -Filter "part*.mp4" -File -ErrorAction SilentlyContinue)
        foreach ($f in $partFiles) { $bytes += $f.Length }
    }
    $mb = [Math]::Round($bytes / 1MB, 1)
    $elapsed = $sw.Elapsed.ToString("hh\:mm\:ss")
    $pct = if ($totalParts -gt 0) { [Math]::Min(99, [int]([Math]::Round(100.0 * $doneParts / $totalParts))) } else { 0 }
    $eta = ""
    if ($doneParts -gt 0 -and $doneParts -lt $totalParts) {
        $remSec = ($sw.Elapsed.TotalSeconds / $doneParts) * ($totalParts - $doneParts)
        $eta = " | 预计剩余 " + ([TimeSpan]::FromSeconds([Math]::Max(0, $remSec)).ToString("hh\:mm\:ss"))
    }
    $status = "[$Title] 已完成 $doneParts/$totalParts 段 ($pct%) | 分段文件 $($partFiles.Count) 个 ($mb MB) | 已用 $elapsed$eta"
    if ($status -ne $lastStatus) {
        try {
            Write-Progress -Activity "$Title 本地渲染 ($Jobs 进程)" -Status $status -PercentComplete $pct
        } catch {}
        $lastStatus = $status
    }
}

$proc.WaitForExit()
Show-NewLogLines -Seen ([ref]$seenLines) -Total ([ref]$totalParts) -Done ([ref]$doneParts)
try { Write-Progress -Activity "$Title 本地渲染 ($Jobs 进程)" -Completed } catch {}

$sw.Stop()
$elapsedFinal = $sw.Elapsed.ToString("hh\:mm\:ss")

if ($proc.ExitCode -ne 0) {
    Write-Host ""
    Write-Host "[$Title] 渲染失败（退出码 $($proc.ExitCode)，已用 $elapsedFinal）。错误日志：" -ForegroundColor Red
    if (Test-Path -LiteralPath $ErrLog) {
        Get-Content -LiteralPath $ErrLog -Encoding UTF8 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host $_ -ForegroundColor Red }
    }
    exit $proc.ExitCode
}

Write-Host ""
Write-Host "[$Title] 全部完成！总用时 $elapsedFinal" -ForegroundColor Green
exit 0
