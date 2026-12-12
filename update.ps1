# Hana Bank USD/KRW rates -> data.js
# Gets monthly and yearly averages for this year and the two before,
# plus today's rate, from the public rate pages of www.kebhana.com.
# Months that are already finished are kept in rates-cache.json and not asked again.

$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$dir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$cache = Join-Path $dir 'rates-cache.json'
$out   = Join-Path $dir 'data.js'
$cur   = 'USD'
$base  = 'https://www.kebhana.com/cms/rate/'

function Send-Hana($page, $body, $referer) {
  $r = Invoke-WebRequest ($base + $page) -Method Post -Body $body -UseBasicParsing `
       -ContentType 'application/x-www-form-urlencoded; charset=UTF-8' `
       -Headers @{ Referer = $base + 'index.do?contentUrl=/cms/rate/' + $referer }
  Start-Sleep -Milliseconds 300
  return $r.Content
}

# numbers in the currency's row, in column order
function Get-Row($html, $code) {
  $i = $html.IndexOf("$code</u>")
  if ($i -lt 0) { $i = $html.IndexOf(" $code") }
  if ($i -lt 0) { return $null }
  $end = $html.IndexOf('</tr>', $i)
  $row = $html.Substring($i, $end - $i)
  $nums = [regex]::Matches($row, '<td[^>]*>\s*([\d,]+\.\d+)\s*</td>') | ForEach-Object { [double]($_.Groups[1].Value -replace ',', '') }
  $span = [regex]::Match($html.Substring([Math]::Max(0, $i - 400), 400), "'$code','(\d{8})','(\d{8})'")
  return @{ nums = @($nums); from = $span.Groups[1].Value; to = $span.Groups[2].Value }
}

# monthly / yearly average: [cashBuy, cashSell, send, receive, check, base, ...]
function Get-Average($kind, $y, $m) {
  if ($kind -eq 'month') {
    $last = [DateTime]::DaysInMonth($y, $m)
    $mm = '{0:D2}' -f $m
    $body = "inqDvCd=2&tmpInqStrDtY_m=$y&tmpInqStrDtM_m=$mm&tmpPbldDvCd=1&inqStrDt=$y${mm}01&inqEndDt=$y$mm$last&pbldDvCd=1"
  } else {
    $body = "inqDvCd=3&tmpInqStrDtY_y=$y&tmpPbldDvCd=1&inqStrDt=${y}0101&inqEndDt=${y}1231&pbldDvCd=1"
  }
  $row = Get-Row (Send-Hana 'wpfxd651_06i_01.do' $body 'wpfxd651_06i.do') $cur
  if (-not $row -or $row.nums.Count -lt 6) { return $null }
  return [ordered]@{ send = $row.nums[2]; base = $row.nums[5]; cashBuy = $row.nums[0]; from = $row.from; to = $row.to }
}

$today = Get-Date
$Y = $today.Year
$data = @{}
if (Test-Path $cache) {
  (Get-Content $cache -Raw -Encoding UTF8 | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $data[$_.Name] = $_.Value }
}

foreach ($y in ($Y - 2)..$Y) {
  $lastMonth = if ($y -eq $Y) { $today.Month } else { 12 }
  foreach ($m in 1..$lastMonth) {
    $key = '{0}-{1:D2}' -f $y, $m
    if ($data[$key] -and $data[$key].final) { continue }
    Write-Host "  $key ..." -NoNewline
    try {
      $a = Get-Average 'month' $y $m
      if ($a) {
        $a.final = ($today -gt (Get-Date -Year $y -Month $m -Day 1).AddMonths(1).AddDays(2))
        $data[$key] = $a; Write-Host " $($a.send)"
      } else { Write-Host ' (no data)' }
    } catch { Write-Host " failed: $($_.Exception.Message)" }
  }
  $key = "$y"
  if (-not ($data[$key] -and $data[$key].final)) {
    try {
      $a = Get-Average 'year' $y 1
      if ($a) { $a.final = ($y -lt $Y -and $today.Month -gt 1); $data[$key] = $a; Write-Host "  $y year $($a.send)" }
    } catch { Write-Host "  $y year failed: $($_.Exception.Message)" }
  }
}

# today's rate (latest notice)
$now = $null
try {
  $d = $today.ToString('yyyyMMdd')
  $html = Send-Hana 'wpfxd651_01i_01.do' "ajax=true&curCd=&tmpInqStrDt=$($today.ToString('yyyy-MM-dd'))&pbldDvCd=3&pbldSqn=&inqStrDt=$d&inqKindCd=1&hid_key_data=" 'wpfxd651_01i.do'
  $row = Get-Row $html $cur
  # [cashBuy, spread, cashSell, spread, send, receive, check, base, ...]
  $t = [regex]::Match($html, '(\d{4})\D{1,3}(\d{2})\D{1,3}(\d{2})\D{1,3}\s*</strong>\s*<strong>\s*(\d{2})\D{1,3}(\d{2})\D{1,3}(\d{2})')
  $sq = [regex]::Match($html, '\((\d+)\D{0,3}\)</strong>')
  if ($row -and $row.nums.Count -ge 8) {
    $now = [ordered]@{
      send = $row.nums[4]; receive = $row.nums[5]; base = $row.nums[7]; cashBuy = $row.nums[0]; cashSell = $row.nums[2]
      noticed = ('{0}-{1}-{2} {3}:{4}' -f $t.Groups[1].Value, $t.Groups[2].Value, $t.Groups[3].Value, $t.Groups[4].Value, $t.Groups[5].Value)
      round = $sq.Groups[1].Value
    }
    Write-Host "  today send $($now.send)"
  }
} catch { Write-Host "  today failed: $($_.Exception.Message)" }
# keep the last good "today" if this run could not get one
if ($now) { $data['today'] = $now } elseif ($data['today']) { $now = $data['today']; Write-Host '  today: kept last value' }

($data | ConvertTo-Json -Depth 4) | Out-File $cache -Encoding utf8
$payload = [ordered]@{ currency = $cur; fetched = $today.ToString('yyyy-MM-dd HH:mm'); today = $now; rates = $data }
('window.HANA = ' + ($payload | ConvertTo-Json -Depth 5 -Compress) + ';') | Out-File $out -Encoding utf8
Write-Host "saved data.js"
