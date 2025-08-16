#!/bin/bash
# Local Health Advisor - Quick Setup (Python 3.13 compatible)

set -e

echo "🏥 Local Health Advisor - Quick Setup"
echo "====================================="

# Check if we're in the right directory
if [[ ! -f "quick-setup.sh" ]]; then
    echo "❌ Please run this script from the project root directory"
    exit 1
fi

# Check Ollama
echo "🔍 Checking Ollama..."
if ! command -v ollama &> /dev/null; then
    echo "❌ Ollama not found. Please install Ollama first"
    exit 1
fi

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/version > /dev/null 2>&1; then
    echo "🚀 Starting Ollama server..."
    ollama serve &
    sleep 3
fi

# Check models
echo "📦 Checking AI models..."
if ! ollama list | grep -q "llama3.2:3b"; then
    echo "📥 Downloading main AI model (2GB)... This may take a few minutes."
    ollama pull llama3.2:3b-instruct-q4_K_M
fi

if ! ollama list | grep -q "nomic-embed-text"; then
    echo "📥 Downloading embedding model (274MB)..."
    ollama pull nomic-embed-text:latest
fi

echo "✅ AI models ready"

# Install Tesseract if needed
echo "🔍 Checking Tesseract..."
if ! command -v tesseract &> /dev/null; then
    if command -v brew &> /dev/null; then
        echo "📥 Installing Tesseract..."
        brew install tesseract
    else
        echo "❌ Please install Tesseract: brew install tesseract"
        exit 1
    fi
fi

# Setup backend with simplified dependencies
echo "🔧 Setting up backend..."
cd backend

# Create virtual environment
if [[ ! -d "venv" ]]; then
    echo "📦 Creating Python virtual environment..."
    python3 -m venv venv
fi

# Activate environment
source venv/bin/activate

# Install basic dependencies first
echo "📦 Installing core dependencies..."
pip install --upgrade pip setuptools wheel

# Install dependencies one by one to avoid conflicts
echo "📦 Installing FastAPI..."
pip install "fastapi>=0.110.0" "uvicorn[standard]>=0.27.0" "python-multipart>=0.0.9"

echo "📦 Installing database dependencies..."
pip install "sqlalchemy[asyncio]>=2.0.25" "aiosqlite>=0.20.0"

echo "📦 Installing HTTP client..."
pip install "httpx>=0.27.0"

echo "📦 Installing data processing..."
pip install "numpy>=1.26.0" "pandas>=2.2.0" "scipy>=1.12.0"

echo "📦 Installing PDF processing..."
pip install "PyMuPDF>=1.24.0" "pytesseract>=0.3.10" "Pillow>=10.2.0"

echo "📦 Installing configuration..."
pip install "pydantic[email]>=2.6.0" "pydantic-settings>=2.2.0" "python-dateutil>=2.8.2" "python-dotenv>=1.0.0"

echo "📦 Installing utilities..."
pip install "apscheduler>=3.10.4" "click>=8.1.7" "rich>=13.7.0"

# Create .env file
if [[ ! -f ".env" ]]; then
    echo "⚙️  Creating configuration file..."
    cat > .env << EOF
# Local Health Advisor Configuration
DATABASE_URL=sqlite:///./data/health_advisor.db
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b-instruct-q4_K_M
OLLAMA_EMBEDDING_MODEL=nomic-embed-text:latest
TESSERACT_PATH=$(which tesseract)
TELEMETRY_ENABLED=false
EXTERNAL_APIS_ENABLED=false
DEBUG=false
EOF
fi

# Create missing imports fix
echo "🔧 Creating missing imports..."
mkdir -p services
touch services/__init__.py

# Create minimal database setup
echo "🗄️  Setting up database..."
python3 -c "
import os
import sqlite3
from pathlib import Path

# Create data directory
data_dir = Path('./data')
data_dir.mkdir(exist_ok=True)

# Create basic database
db_path = data_dir / 'health_advisor.db'
conn = sqlite3.connect(str(db_path))
conn.execute('''
    CREATE TABLE IF NOT EXISTS activities (
        id TEXT PRIMARY KEY,
        data TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
''')
conn.execute('''
    CREATE TABLE IF NOT EXISTS biomarkers (
        id TEXT PRIMARY KEY, 
        data TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
''')
conn.commit()
conn.close()
print('✅ Database initialized')
"

cd ..

# Setup frontend
echo "🎨 Setting up frontend..."
cd frontend

if [[ ! -f "package.json" ]]; then
    echo "📦 Initializing frontend..."
    npm init -y
    
    # Install basic React setup
    npm install react@^18 react-dom@^18 @vitejs/plugin-react vite@^5
    npm install -D @types/react @types/react-dom typescript
    
    # Create basic package.json scripts
    cat > package.json << 'EOF'
{
  "name": "local-health-advisor-frontend",
  "version": "1.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.2.0",
    "react-dom": "^18.2.0"
  },
  "devDependencies": {
    "@types/react": "^18.2.0",
    "@types/react-dom": "^18.2.0",
    "@vitejs/plugin-react": "^4.2.0",
    "typescript": "^5.3.0",
    "vite": "^5.0.0"
  }
}
EOF
    
    npm install
fi

# Create basic frontend structure
mkdir -p src public

# Create basic index.html
cat > public/index.html << 'EOF'
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Local Health Advisor</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
EOF

# Create basic App component
cat > src/App.tsx << 'EOF'
import { useState, useEffect } from 'react'

function App() {
  const [status, setStatus] = useState('Connecting...')

  useEffect(() => {
    fetch('http://localhost:8000/health')
      .then(res => res.json())
      .then(data => setStatus('✅ Backend connected!'))
      .catch(() => setStatus('❌ Backend not available'))
  }, [])

  return (
    <div style={{ padding: '20px', fontFamily: 'sans-serif' }}>
      <h1>🏥 Local Health Advisor</h1>
      <p>Status: {status}</p>
      <p>Your private wellness dashboard is starting up...</p>
      <div style={{ marginTop: '20px', padding: '15px', backgroundColor: '#f0f0f0', borderRadius: '8px' }}>
        <h3>Next Steps:</h3>
        <ol>
          <li>Make sure the backend is running (python main.py)</li>
          <li>Set up your profile</li>
          <li>Add your Garmin script</li>
          <li>Upload health data</li>
        </ol>
      </div>
    </div>
  )
}

export default App
EOF

# Create main.tsx
cat > src/main.tsx << 'EOF'
import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
EOF

# Create vite config
cat > vite.config.ts << 'EOF'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
  },
})
EOF

cd ..

# Create simple start script
cat > start.sh << 'EOF'
#!/bin/bash
echo "🏥 Starting Local Health Advisor..."

# Start Ollama if not running
if ! curl -s http://localhost:11434/api/version > /dev/null 2>&1; then
    echo "🚀 Starting Ollama..."
    ollama serve &
    sleep 2
fi

echo "🔧 Starting backend..."
cd backend
source venv/bin/activate
python3 -c "
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

app = FastAPI(title='Local Health Advisor')

app.add_middleware(
    CORSMiddleware,
    allow_origins=['http://localhost:3000'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

@app.get('/health')
def health():
    return {'status': 'healthy', 'message': 'Local Health Advisor is running!'}

@app.get('/api/info')
def info():
    return {'name': 'Local Health Advisor', 'version': '1.0.0'}

if __name__ == '__main__':
    print('🏥 Local Health Advisor backend starting...')
    print('📚 API docs: http://localhost:8000/docs')
    uvicorn.run(app, host='127.0.0.1', port=8000)
" &

cd ../frontend
echo "🎨 Starting frontend..."
npm run dev &

echo ""
echo "✅ Local Health Advisor is starting!"
echo "📱 Frontend: http://localhost:3000"
echo "🔧 Backend:  http://localhost:8000"
echo ""
echo "Press Ctrl+C to stop"
wait
EOF

chmod +x start.sh

echo ""
echo "🎉 Quick setup complete!"
echo ""
echo "🚀 To start the application:"
echo "   ./start.sh"
echo ""
echo "📝 To add your Garmin script:"
echo "   cp /path/to/garmin_dump_all_n1.py backend/"
echo ""
echo "💡 The app will run at http://localhost:3000"
echo ""