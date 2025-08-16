#!/bin/bash
# Local Health Advisor - Quick Setup Script for macOS

set -e  # Exit on error

echo "🏥 Local Health Advisor - Quick Setup"
echo "===================================="

# Check if we're in the right directory
if [[ ! -f "setup.sh" ]]; then
    echo "❌ Please run this script from the project root directory"
    exit 1
fi

# Check prerequisites
echo "🔍 Checking prerequisites..."

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found. Please install Python 3.11+"
    exit 1
fi

PYTHON_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
echo "✅ Python $PYTHON_VERSION found"

# Check Node.js
if ! command -v node &> /dev/null; then
    echo "❌ Node.js not found. Please install Node.js 18+"
    exit 1
fi

NODE_VERSION=$(node --version)
echo "✅ Node.js $NODE_VERSION found"

# Check Ollama
if ! command -v ollama &> /dev/null; then
    echo "❌ Ollama not found. Please install Ollama first"
    exit 1
fi

echo "✅ Ollama found"

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/version > /dev/null 2>&1; then
    echo "🚀 Starting Ollama server..."
    ollama serve &
    OLLAMA_PID=$!
    sleep 3
else
    echo "✅ Ollama server is running"
fi

# Check required models
echo "📦 Checking required AI models..."

if ! ollama list | grep -q "llama3.2:3b-instruct-q4_K_M"; then
    echo "📥 Downloading main AI model (2GB)..."
    ollama pull llama3.2:3b-instruct-q4_K_M
else
    echo "✅ Main AI model found"
fi

if ! ollama list | grep -q "nomic-embed-text:latest"; then
    echo "📥 Downloading embedding model (274MB)..."
    ollama pull nomic-embed-text:latest
else
    echo "✅ Embedding model found"
fi

# Install Tesseract if needed
echo "🔍 Checking Tesseract OCR..."
if ! command -v tesseract &> /dev/null; then
    if command -v brew &> /dev/null; then
        echo "📥 Installing Tesseract via Homebrew..."
        brew install tesseract
    else
        echo "❌ Tesseract not found and Homebrew not available"
        echo "   Please install Tesseract manually: brew install tesseract"
        exit 1
    fi
else
    echo "✅ Tesseract found"
fi

# Setup backend
echo "🔧 Setting up backend..."
cd backend

# Create virtual environment if it doesn't exist
if [[ ! -d "venv" ]]; then
    echo "📦 Creating Python virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install Python dependencies
echo "📦 Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Create .env file if it doesn't exist
if [[ ! -f ".env" ]]; then
    echo "⚙️  Creating configuration file..."
    cat > .env << EOF
# Local Health Advisor Configuration

# Database
DATABASE_URL=sqlite:///./data/health_advisor.db
ANALYTICS_DB_URL=duckdb:///./data/analytics.db

# Ollama Configuration
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b-instruct-q4_K_M
OLLAMA_EMBEDDING_MODEL=nomic-embed-text:latest

# Privacy Settings (local-only by default)
TELEMETRY_ENABLED=false
EXTERNAL_APIS_ENABLED=false

# OCR Configuration
TESSERACT_PATH=$(which tesseract)

# Performance
MAX_PDF_SIZE_MB=50
LLM_TIMEOUT=60
CACHE_TTL_SECONDS=3600

# Development
DEBUG=false
EOF
fi

# Initialize database
echo "🗄️  Initializing database..."
python -c "
import asyncio
from core.database import init_database
asyncio.run(init_database())
print('Database initialized successfully!')
"

cd ..

# Setup frontend
echo "🎨 Setting up frontend..."
cd frontend

# Install Node.js dependencies
echo "📦 Installing Node.js dependencies..."
npm install

cd ..

# Check for Garmin script
echo "🔍 Checking for Garmin script..."
if [[ ! -f "backend/garmin_dump_all_n1.py" ]]; then
    echo "⚠️  Garmin script not found!"
    echo "   Please copy your garmin_dump_all_n1.py to backend/ directory"
    echo "   cp /path/to/your/garmin_dump_all_n1.py backend/"
else
    echo "✅ Garmin script found"
    chmod +x backend/garmin_dump_all_n1.py
fi

# Create start script
echo "📝 Creating start script..."
cat > start.sh << 'EOF'
#!/bin/bash
# Start Local Health Advisor

echo "🏥 Starting Local Health Advisor..."

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/version > /dev/null 2>&1; then
    echo "🚀 Starting Ollama..."
    ollama serve &
    sleep 3
fi

# Start backend in background
echo "🔧 Starting backend server..."
cd backend
source venv/bin/activate
python main.py &
BACKEND_PID=$!
cd ..

# Start frontend
echo "🎨 Starting frontend server..."
cd frontend
npm run dev &
FRONTEND_PID=$!
cd ..

echo ""
echo "✅ Local Health Advisor is starting up!"
echo ""
echo "📱 Frontend: http://localhost:3000"
echo "🔧 Backend:  http://localhost:8000"  
echo "📚 API Docs: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop all services"

# Wait for interrupt
trap 'echo "🛑 Stopping services..."; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit' INT
wait
EOF

chmod +x start.sh

echo ""
echo "🎉 Setup complete!"
echo ""
echo "🚀 To start the application:"
echo "   ./start.sh"
echo ""
echo "📖 Or start services manually:"
echo "   Backend:  cd backend && source venv/bin/activate && python main.py"
echo "   Frontend: cd frontend && npm run dev"
echo ""
echo "📱 Then visit: http://localhost:3000"
echo ""
echo "💡 First steps:"
echo "   1. Set up your profile in Settings"
echo "   2. Copy your Garmin script to backend/garmin_dump_all_n1.py (if not done)"
echo "   3. Sync your Garmin data"
echo "   4. Upload a lab report PDF"
echo "   5. Ask your AI health advisor questions!"
echo ""