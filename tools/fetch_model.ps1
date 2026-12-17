# Download an Ollama model from the official registry with one resumable connection (curl),
# then register it with Ollama by writing its manifest. Usage: fetch_model.ps1 qwen3.5 4b
param([string]$Name, [string]$Tag)
$ErrorActionPreference = 'Stop'
$models = "$env:USERPROFILE\.ollama\models"
$blobs = "$models\blobs"
$reg = "https://registry.ollama.ai/v2/library/$Name"
$accept = 'application/vnd.docker.distribution.manifest.v2+json'

$manifestText = curl.exe -s -4 -L -H "Accept: $accept" "$reg/manifests/$Tag"
$manifest = $manifestText | ConvertFrom-Json
$items = @($manifest.config) + @($manifest.layers)
$total = ($items | Measure-Object size -Sum).Sum
"model $Name`:$Tag  {0} files, {1:N2} GB" -f $items.Count, ($total / 1GB)

foreach ($it in $items) {
    $hex = $it.digest.Substring(7)
    $final = "$blobs\sha256-$hex"
    if ((Test-Path $final) -and (Get-Item $final).Length -eq $it.size) { "  have  $($hex.Substring(0,12))  {0:N0} MB" -f ($it.size / 1MB); continue }
    $tmp = "$blobs\curl-$hex"
    "  get   $($hex.Substring(0,12))  {0:N0} MB" -f ($it.size / 1MB)
    for ($try = 1; $try -le 30; $try++) {
        curl.exe -s -4 -L -C - --retry 5 --retry-all-errors --speed-limit 50000 --speed-time 30 -o $tmp "$reg/blobs/$($it.digest)"
        if ((Test-Path $tmp) -and (Get-Item $tmp).Length -ge $it.size) { break }
        "    resume attempt $try ({0:N0} MB so far)" -f ((Get-Item $tmp -ErrorAction SilentlyContinue).Length / 1MB)
    }
    $got = (Get-FileHash $tmp -Algorithm SHA256).Hash.ToLower()
    if ($got -ne $hex) { throw "checksum mismatch for $hex" }
    Get-ChildItem $blobs -Filter "sha256-$hex-partial*" | Remove-Item -Force
    Move-Item $tmp $final -Force
    "    ok (checksum verified)"
}

$mdir = "$models\manifests\registry.ollama.ai\library\$Name"
New-Item -ItemType Directory -Force $mdir | Out-Null
[IO.File]::WriteAllText("$mdir\$Tag", $manifestText)
"DONE: registered $Name`:$Tag with Ollama"
