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
