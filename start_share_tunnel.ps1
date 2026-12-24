# Share PigFarm AI with other laptops over the internet via Cloudflare Quick Tunnel
# Prerequisites:
#   1. Backend running on http://127.0.0.1:8000
#   2. Frontend running on http://127.0.0.1:5173 (vite.config.js has host: "0.0.0.0", allowedHosts: true)

$Cloudflared = Join-Path $env:LOCALAPPDATA "Programs\cloudflared\cloudflared.exe"
if (-not (Test-Path $Cloudflared)) {
    Write-Error "cloudflared.exe not found at $Cloudflared"
    exit 1
}

Write-Host "Starting public HTTPS share link for PigFarm AI (http://127.0.0.1:5173)..."
Write-Host "Share the https://*.trycloudflare.com URL printed below with other laptops."
Write-Host "Keep this terminal open while others are using the portal. Press Ctrl+C to stop."
& $Cloudflared tunnel --url http://127.0.0.1:5173 --edge-ip-version 4 --protocol http2 --no-autoupdate
