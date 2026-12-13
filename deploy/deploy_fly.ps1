# خادم بدون GitHub — Fly.io
# شغّل هذا الملف من PowerShell، وسجّل الدخول/الاشتراك في Fly.io عندما يطلب المتصفح
$ErrorActionPreference = "Stop"
Set-Location "D:\school-grades-bot"

if (-not (Get-Command fly -ErrorAction SilentlyContinue)) {
    Write-Host "تثبيت Fly CLI..."
    iwr https://fly.io/install.ps1 -useb | iex
    $env:PATH += ";$env:USERPROFILE\.fly\bin"
}

fly auth whoami 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "سجّل الدخول في المتصفح الذي سيفتح..."
    fly auth login
}

$name = "school-grades-" + (Get-Random -Minimum 10000 -Maximum 99999)
(Get-Content fly.toml) -replace '^app = ".*"', ('app = "' + $name + '"') | Set-Content fly.toml

fly apps create $name
fly secrets set BOT_TOKEN="9175278680:AAHT5naLLgM2GX-HDZyrHRNelK_F796dheM" BOT_USERNAME="alrifaiiqbot" MANAGER_USERNAME="nothing4141"
fly deploy

Write-Host "تم النشر. اسم التطبيق: $name"
fly logs
