$ErrorActionPreference = "Stop"

$domain = $env:DUCKDNS_DOMAIN
$token = $env:DUCKDNS_TOKEN

if ([string]::IsNullOrWhiteSpace($domain)) {
    throw "DUCKDNS_DOMAIN is missing from the current Windows user environment."
}
if ([string]::IsNullOrWhiteSpace($token)) {
    throw "DUCKDNS_TOKEN is missing from the current Windows user environment."
}

$escapedDomain = [Uri]::EscapeDataString($domain)
$escapedToken = [Uri]::EscapeDataString($token)
$uri = "https://www.duckdns.org/update?domains=$escapedDomain&token=$escapedToken&ip="
$result = Invoke-RestMethod -Method Get -Uri $uri -TimeoutSec 20

if ($result -ne "OK") {
    throw "DuckDNS did not confirm the update."
}

Write-Output "DuckDNS hostname updated successfully."
