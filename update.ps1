# USD/KRW rates -> data.js
# Source: Korea Exim Bank open API (official). The work is done by update_rates.py;
# it needs the EXIM_KEY secret and leaves data.js unchanged without it.
# (Until 2026-12-14 this read Daum Finance's internal API, which is not a permitted route.)
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
& python3 (Join-Path $dir 'update_rates.py')
exit $LASTEXITCODE
