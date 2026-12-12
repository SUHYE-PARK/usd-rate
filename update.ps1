# USD/KRW rates noticed by Hana Bank, as provided by Daum Finance -> data.js
# One value per business day (the day's last notice). Monthly and yearly
# averages are the average of those daily values, which matches Hana Bank's
# own "final notice" averages.

$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = Join-Path $dir 'data.js'
$headers = @{ 'User-Agent' = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'; 'Referer' = 'https://finance.daum.net/exchanges/FRX.KRWUSD' }

$today = Get-Date
$Y = $today.Year
$start = "{0}-01-01" -f ($Y - 2)

# daily rows, newest first, until we pass Jan 1 two years ago
$rows = @()
$page = 1
do {
  $url = "https://finance.daum.net/api/exchanges/FRX.KRWUSD/days?symbolCode=FRX.KRWUSD&terms=days&page=$page&perPage=500"
  $r = Invoke-RestMethod $url -Headers $headers -TimeoutSec 60
  $rows += $r.data
  $page++
} while ($r.data.Count -gt 0 -and $r.data[-1].date.Substring(0, 10) -ge $start -and $page -le $r.totalPages)

$rows = @($rows | Where-Object { $_.date.Substring(0, 10) -ge $start -and $_.ttSellingPrice })
if ($rows.Count -lt 100) { throw "Too few rows from Daum ($($rows.Count)); keeping the old data.js" }
Write-Host "daily rows: $($rows.Count) ($($rows[-1].date.Substring(0,10)) .. $($rows[0].date.Substring(0,10)))"

function Get-Avg($list) {
  [ordered]@{
    send = [Math]::Round(($list | Measure-Object ttSellingPrice -Average).Average, 2)
    base = [Math]::Round(($list | Measure-Object basePrice -Average).Average, 2)
    days = @($list).Count
    from = ($list | ForEach-Object { $_.date.Substring(0, 10) } | Sort-Object | Select-Object -First 1)
    to   = ($list | ForEach-Object { $_.date.Substring(0, 10) } | Sort-Object | Select-Object -Last 1)
  }
}

$rates = [ordered]@{}
foreach ($g in ($rows | Group-Object { $_.date.Substring(0, 7) } | Sort-Object Name)) {
  $rates[$g.Name] = Get-Avg $g.Group
}
foreach ($g in ($rows | Group-Object { $_.date.Substring(0, 4) } | Sort-Object Name)) {
  $rates[$g.Name] = Get-Avg $g.Group
  Write-Host "  $($g.Name) year send $($rates[$g.Name].send)"
}

$t = $rows[0]
$now = [ordered]@{
  send = $t.ttSellingPrice; receive = $t.ttBuyingPrice; base = $t.basePrice
  cashBuy = $t.cashBuyingPrice; cashSell = $t.cashSellingPrice
  noticed = $t.date.Substring(0, 10); round = "$($t.recurrenceCount)"
}
Write-Host "  latest $($now.noticed) send $($now.send)"

$payload = [ordered]@{
  currency = 'USD'
  source = 'Hana Bank notice rates via Daum Finance'
  fetched = $today.ToString('yyyy-MM-dd HH:mm')
  today = $now
  rates = $rates
}
('window.HANA = ' + ($payload | ConvertTo-Json -Depth 5 -Compress) + ';') | Out-File $out -Encoding utf8
Write-Host 'saved data.js'
