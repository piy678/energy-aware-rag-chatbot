# Uploads the synthetic demo documents to the upload service (http://localhost:8000).
# Run from the project folder:  .\demo_data\upload_demo_docs.ps1
$docs = @(
  @{ file = "campaign_spring_eu.pdf";   category = "campaign";       scope = "regional"; roles = "line_staff,senior_manager" },
  @{ file = "pricing_rules_global.pdf"; category = "pricing";        scope = "global";   roles = "senior_manager" },
  @{ file = "sales_training_eu.pdf";    category = "sales_training"; scope = "regional"; roles = "line_staff,senior_manager" },
  @{ file = "company_policy.pdf";       category = "company_policy"; scope = "global";   roles = "line_staff,senior_manager" },
  @{ file = "hr_salary_bands_eu.pdf";   category = "hr_personal";    scope = "regional"; roles = "senior_manager" }
)
foreach ($d in $docs) {
  Write-Host "Uploading $($d.file) ..."
  curl.exe -s -F "file=@$PSScriptRoot\$($d.file)" -F "category=$($d.category)" -F "scope=$($d.scope)" -F "allowed_roles=$($d.roles)" http://localhost:8000/upload
  Write-Host ""
}
