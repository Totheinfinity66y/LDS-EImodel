param([Parameter(ValueFromRemainingArguments=$true)][string[]]$ArgsForRun)
py -3 (Join-Path $PSScriptRoot "run.py") @ArgsForRun
exit $LASTEXITCODE
