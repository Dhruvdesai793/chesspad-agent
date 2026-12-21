$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    foreach ($step in @('doctor','test','compare')) {
        python -m workshop $step
        if ($LASTEXITCODE -ne 0) { throw "Failed $step" }
    }
} finally { Pop-Location }
