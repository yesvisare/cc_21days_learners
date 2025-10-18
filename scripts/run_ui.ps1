param(
  [string]$HostName = "127.0.0.1",
  [int]$Port = 8000
)

# Optional: start server if not already running (commented to avoid duplicate)
# Start-Process powershell -ArgumentList "-NoExit","-Command","uvicorn modules.M1_Core_RAG.M1_4_Query_and_Response.app.main:app --host $HostName --port $Port"

Start-Process "http://$HostName:$Port/ui"
Write-Host "UI opened at http://$HostName:$Port/ui"
