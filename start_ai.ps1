Write-Host "Starting AI-Powered Symptom Checker..." -ForegroundColor Green
Write-Host "The application will be available at: http://localhost:5001" -ForegroundColor Yellow
Write-Host "Press Ctrl+C to stop the server" -ForegroundColor Cyan
Write-Host ""

try {
    python -c "from ai_symptom_checker import app, socketio; socketio.run(app, debug=True, port=5001, host='127.0.0.1')"
} catch {
    Write-Host "Error starting AI application. Trying original version..." -ForegroundColor Red
    try {
        python -c "from app import app, socketio; socketio.run(app, debug=True, port=5000, host='127.0.0.1')"
        Write-Host "Original version started at: http://localhost:5000" -ForegroundColor Green
    } catch {
        Write-Host "Error starting application: $_" -ForegroundColor Red
    }
}
