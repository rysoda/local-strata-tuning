# Local default selection only: serving and dashboard remain native `strata launch`.
# Dot-source from a PowerShell profile. Explicit commands/presets are passed through.
function global:strata {
    $native = Join-Path $env:LOCALAPPDATA 'Strata\terminal\current\bin\strata.cmd'
    $forward = @($args)
    $defaultLaunch = $forward.Count -ge 1 -and $forward[0] -eq 'launch'
    foreach ($arg in $forward | Select-Object -Skip 1) {
        if ($arg -notin @('--plan', '--no-tui', '--yes')) { $defaultLaunch = $false }
    }
    $previous = $env:STRATA_NO_PRESET
    try {
        if ($defaultLaunch) {
            $forward = @('launch', '--preset', 'Dual P100 Tuned 256K') + @($forward | Select-Object -Skip 1)
            # Avoid applying an unrelated historical auto-tuning overlay.
            $env:STRATA_NO_PRESET = '1'
        }
        & $native @forward
    } finally {
        $env:STRATA_NO_PRESET = $previous
    }
}
