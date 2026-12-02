# Changes the simulated carbon signal in the cluster (values in gCO2e/kWh).
# Example: .\scripts\set_signal.ps1 -EuB 100     (eu-b becomes much cleaner)
# The controller then moves the QA service by itself. Never move the pod by hand.
param(
    [double]$EuA = 200,
    [double]$EuB = 200,
    [double]$UsA = 50,
    [double]$Eu = 180,
    [double]$Us = 420
)
$values = @{ "EU" = $Eu; "US" = $Us; "eu-a" = $EuA; "eu-b" = $EuB; "us-a" = $UsA } | ConvertTo-Json -Compress
$patch = @{ data = @{ "values.json" = $values } } | ConvertTo-Json -Compress
$file = Join-Path $env:TEMP "carbon-signal-patch.json"
$patch | Set-Content -Encoding ascii $file
kubectl patch configmap carbon-signal --type merge --patch-file $file
Write-Host "Signal set: $values (the pods see it within about one minute)"
