# Copies the game to the Raspberry Pi and installs it as an auto-start service.
# Usage (PowerShell, from this folder):   .\deploy_to_pi.ps1  [-PiHost 192.168.0.146] [-User omri] [-Port 8765]
# The Pi asks for its password twice (copy, then install) - type it in this terminal and press Enter.
param(
  [string]$PiHost = "192.168.0.146",
  [string]$User = "omri",
  [int]$Port = 8765
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$target = "$User@$PiHost"
$list = @("index.html", "parent.html", "gamedata.js", "server.py", "install_pi.sh")
$list += Get-ChildItem assets -File | Where-Object { $_.Extension -in ".png", ".json" } | ForEach-Object { "assets/" + $_.Name }
$list += Get-ChildItem assets\anim -File | ForEach-Object { "assets/anim/" + $_.Name }
$listFile = Join-Path $env:TEMP "yahli_files.txt"
$tarFile = Join-Path $env:TEMP "yahli-cup.tar"
$list | Set-Content -Encoding ascii $listFile
tar -cf $tarFile -T $listFile
if ($LASTEXITCODE -ne 0) { throw "Packing failed" }
Write-Host ("Packed {0:N1} MB" -f ((Get-Item $tarFile).Length / 1MB))

Write-Host "1/2  Copying to $target  -> type the Pi password and press Enter" -ForegroundColor Cyan
scp -o ConnectTimeout=10 $tarFile "${target}:/tmp/yahli-cup.tar"
if ($LASTEXITCODE -ne 0) { throw "Copy failed (wrong password or user?)" }

Write-Host "2/2  Installing  -> type the Pi password again and press Enter" -ForegroundColor Cyan
ssh -t $target "mkdir -p ~/yahli-cup && tar -xf /tmp/yahli-cup.tar -C ~/yahli-cup && rm /tmp/yahli-cup.tar && sed -i 's/\r$//' ~/yahli-cup/install_pi.sh && PORT=$Port bash ~/yahli-cup/install_pi.sh"
if ($LASTEXITCODE -ne 0) { throw "Install failed" }
Write-Host "Done! Open the address shown above on the child's tablet/computer." -ForegroundColor Green
