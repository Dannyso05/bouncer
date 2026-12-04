# Run the Firecrawl benchmark on Windows.
#
#   powershell -ExecutionPolicy Bypass -File scripts\run_benchmark.ps1 -Limit 20
#   powershell -ExecutionPolicy Bypass -File scripts\run_benchmark.ps1
#
# Sets up a virtual environment the first time, asks for your Firecrawl API key
# (hidden while you type, never saved), scrapes the sampled URLs and writes the
# results to runs\<timestamp>\ (summary.txt is the part to share).

param(
    [int]$Limit = 0,
    [string]$Urls = "benchmarks\urls\crux-sample.txt"
)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

if (Get-Command py -ErrorAction SilentlyContinue) { $py = "py" }
elseif (Get-Command python -ErrorAction SilentlyContinue) { $py = "python" }
else {
    Write-Host "Python was not found. Install Python 3.10+ from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then run this again."
    exit 1
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Setting up (first run only)..."
    & $py -m venv .venv
}
$venvPy = ".venv\Scripts\python.exe"
& $venvPy -m pip install -q --disable-pip-version-check -e .

if (-not $env:FIRECRAWL_API_KEY) {
    $secure = Read-Host "Paste your Firecrawl API key (fc-...), then press Enter" -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { $env:FIRECRAWL_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}
if (-not $env:FIRECRAWL_API_KEY.StartsWith("fc-")) {
    Write-Host "That doesn't look like a Firecrawl key (it should start with fc-)."
    exit 1
}

$runArgs = @("benchmarks\run_urls.py", $Urls)
if ($Limit -gt 0) { $runArgs += @("--limit", $Limit) }
$env:PYTHONIOENCODING = "utf-8"
& $venvPy @runArgs
Write-Host ""
Write-Host "Done. Share the summary.txt from the newest folder under runs\ (not the raw\ folder)."
