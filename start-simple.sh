#!/bin/bash
echo "🏥 Starting Local Health Advisor (Simple Version)..."

# Start Ollama if not running
if ! curl -s http://localhost:11434/api/version > /dev/null 2>&1; then
    echo "🚀 Starting Ollama..."
    ollama serve &
    sleep 3
fi

# Start backend
echo "🔧 Starting backend server..."
cd backend
source venv/bin/activate

# Create a simple main.py if it doesn't exist or is incomplete
cat > simple_main.py << 'EOF'
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import uvicorn

app = FastAPI(
    title="Local Health Advisor",
    description="Private wellness dashboard with AI insights",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check endpoint
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "Local Health Advisor is running!",
        "version": "1.0.0"
    }

@app.get("/api/info")
def app_info():
    return {
        "name": "Local Health Advisor",
        "description": "Private wellness dashboard",
        "features": [
            "Local LLM analysis",
            "Garmin data integration", 
            "PDF lab report processing",
            "Correlation analysis",
            "Complete privacy"
        ]
    }

# Serve frontend static files
frontend_path = Path(__file__).parent.parent / "frontend"
if frontend_path.exists():
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")

if __name__ == "__main__":
    print("🏥 Local Health Advisor Backend Starting...")
    print("📱 Frontend: http://localhost:8000")
    print("📚 API Docs: http://localhost:8000/docs")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")
EOF

python simple_main.py &
BACKEND_PID=$!

cd ..

echo ""
echo "✅ Local Health Advisor is running!"
echo ""
echo "📱 Application: http://localhost:8000"
echo "📚 API Documentation: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop"

# Wait for interrupt
trap 'echo "🛑 Stopping services..."; kill $BACKEND_PID 2>/dev/null; exit' INT
wait