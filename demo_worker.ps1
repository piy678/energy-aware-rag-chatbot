$t = (Get-Content .env | Select-String "^DEMO_UPLOAD_TOKEN=").ToString().Split("=",2)[1].Trim()

Write-Host "1. Switching the worker off"
kubectl scale deployment/document-worker --replicas=0
Write-Host "Waiting until the old worker pod is gone"
while (kubectl get pods -o name | Select-String "document-worker") { Start-Sleep -Seconds 2 }
Write-Host "Worker is off"

Write-Host "2. Uploading the file"
curl.exe -s -X POST http://localhost:8000/upload -H "X-Demo-Token: $t" --form-string "category=general" --form-string "scope=regional" --form-string "allowed_roles=line_staff" -F "file=@test.csv"
Write-Host ""

Write-Host "3. Documents waiting for the worker"
kubectl exec -i deployment/postgres -- psql -U rag_user -d rag_db -c "SELECT filename, status FROM documents WHERE status = 'pending';"

Read-Host "Take a screenshot, then press Enter"

Write-Host "4. Switching the worker on"
kubectl scale deployment/document-worker --replicas=1
kubectl rollout status deployment/document-worker
Start-Sleep -Seconds 30
kubectl logs deployment/document-worker --tail=10

Write-Host "5. Result"
kubectl exec -i deployment/postgres -- psql -U rag_user -d rag_db -c "SELECT filename, status FROM documents ORDER BY created_at DESC LIMIT 1;"