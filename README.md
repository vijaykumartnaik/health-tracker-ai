# Local Health Advisor

A private, local-first wellness dashboard with AI insights powered by Ollama. Analyze your wearable data, lab results, and health metrics with complete privacy - everything runs on your Mac.

## 🎯 Features

- **Private & Local-First**: All data stays on your machine
- **AI Health Insights**: Powered by local LLM (Ollama)
- **Garmin Integration**: Import all your fitness data
- **PDF Lab Report Processing**: OCR and biomarker extraction
- **Correlation Analysis**: Discover patterns in your health data
- **Interactive Dashboards**: Modern, responsive UI
- **Multi-modal Data**: Activities, sleep, biomarkers, and more

## 🔧 Quick Start (macOS)

### Prerequisites

1. **macOS 12.0+** (Apple Silicon or Intel)
2. **Python 3.11+**
3. **Node.js 18+**
4. **Ollama** (for AI features)

### Step 1: Install Ollama

```bash
# Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# Pull required models (3.5GB total)
ollama pull llama3.2:3b-instruct-q4_K_M    # Main chat model (2GB)
ollama pull nomic-embed-text:latest         # Embeddings model (274MB)

# Verify installation
ollama list
```

### Step 2: Install Dependencies

```bash
# Clone the repository
git clone <repository-url> local-health-advisor
cd local-health-advisor

# Install Python dependencies
cd backend
python -m venv venv
source venv/bin/activate  # macOS/Linux
pip install -r requirements.txt

# Install Node.js dependencies  
cd ../frontend
npm install
```

### Step 3: Install System Dependencies

```bash
# Install Tesseract for OCR (using Homebrew)
brew install tesseract

# Verify installation
tesseract --version
```

### Step 4: Setup Configuration

```bash
# Copy environment file
cd ../backend
cp .env.example .env

# Edit configuration (optional)
nano .env
```

**Default .env settings:**
```ini
# Database
DATABASE_URL=sqlite:///./data/health_advisor.db

# Ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b-instruct-q4_K_M
OLLAMA_EMBEDDING_MODEL=nomic-embed-text:latest

# Privacy settings
TELEMETRY_ENABLED=false
EXTERNAL_APIS_ENABLED=false

# OCR
TESSERACT_PATH=/opt/homebrew/bin/tesseract
```

### Step 5: Initialize Database

```bash
# Still in backend directory
python -c "
import asyncio
from core.database import init_database
asyncio.run(init_database())
print('Database initialized successfully!')
"
```

### Step 6: Add Your Garmin Script

```bash
# Copy your existing Garmin script to the backend directory
cp /path/to/your/garmin_dump_all_n1.py ./garmin_dump_all_n1.py

# Make it executable
chmod +x ./garmin_dump_all_n1.py

# Test it works (optional)
python garmin_dump_all_n1.py --help
```

### Step 7: Start the Application

#### Terminal 1 - Backend API
```bash
cd backend
source venv/bin/activate
python main.py
```

#### Terminal 2 - Frontend (in another terminal)
```bash
cd frontend
npm run dev
```

#### Terminal 3 - Ollama (if not running as service)
```bash
ollama serve
```

### Step 8: Access the Application

Open your browser and go to:
- **Main Application**: http://localhost:3000
- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

## 📱 First Steps in the App

1. **Set up your profile** in Settings (age, weight, goals)
2. **Import Garmin data**: Go to Settings → Device Sync → Sync Now
3. **Upload a lab report**: Go to Health Records → Upload PDF
4. **Explore your dashboard**: View health score and insights
5. **Chat with AI**: Ask questions about your health data

## 🔄 Daily Usage

### Automatic Background Sync
The app automatically:
- Checks for new Garmin data every 4 hours
- Generates daily health insights at 2 AM  
- Cleans up old cache files

### Manual Operations
- **Sync Garmin data**: Settings → Device Sync → Sync Now
- **Upload lab reports**: Health Records → Upload PDF
- **Ask health questions**: AI Insights → Chat
- **View correlations**: AI Insights → Correlation Heatmap

## 🛠️ Troubleshooting

### Common Issues

#### 1. Ollama Connection Failed
```bash
# Check if Ollama is running
curl http://localhost:11434/api/version

# If not running, start it
ollama serve

# Check if models are downloaded
ollama list
```

#### 2. Database Issues
```bash
# Reset database (WARNING: deletes all data)
rm -rf backend/data/health_advisor.db
python -c "
import asyncio
from core.database import init_database
asyncio.run(init_database())
"
```

#### 3. Tesseract Not Found
```bash
# Reinstall Tesseract
brew reinstall tesseract

# Find Tesseract path
which tesseract

# Update .env file with correct path
echo "TESSERACT_PATH=$(which tesseract)" >> .env
```

#### 4. Garmin Script Issues
```bash
# Test your Garmin script independently
python garmin_dump_all_n1.py --from 2024-01-01 --to 2024-01-02 --output test.json

# Check if it creates a valid JSON file
python -c "import json; print(json.load(open('test.json'))['activities'][0])"
```

### Performance Tips

#### Memory Usage (8GB RAM)
- Close other applications when processing large datasets
- Limit Garmin sync to recent data (90 days) initially
- Process PDFs one at a time

#### Storage Management
```bash
# Check data directory size
du -sh backend/data/

# Clean up old caches (done automatically)
rm -rf backend/data/cache/*
rm -rf backend/data/uploads/*.pdf  # After processing
```

## 🔐 Privacy & Security

### Data Storage Locations
- **Health data**: `backend/data/health_advisor.db`
- **Analytics**: `backend/data/analytics.db`  
- **Uploaded files**: `backend/data/uploads/`
- **Vector embeddings**: `backend/data/embeddings/`
- **Logs**: `backend/data/logs/`

### Privacy Controls
- All processing happens locally
- No data sent to external services (except Garmin sync)
- Configurable data retention (default: 3 years)
- Export all data anytime

### Backup Your Data
```bash
# Create backup
tar -czf health-backup-$(date +%Y%m%d).tar.gz backend/data/

# Restore from backup
tar -xzf health-backup-YYYYMMDD.tar.gz
```

## 🧪 Development Mode

### Backend Development
```bash
cd backend
pip install -e .
python main.py --reload
```

### Frontend Development
```bash
cd frontend
npm run dev
```

### Running Tests
```bash
# Backend tests
cd backend
pytest

# Frontend tests
cd frontend
npm test
```

## 📊 System Resources

### Typical Resource Usage
- **RAM**: 2-4GB (depending on data size)
- **Storage**: 1-5GB (varies with data)
- **CPU**: Low when idle, moderate during AI processing

### Model Performance
- **llama3.2:3b**: ~2-5 seconds per response on M2
- **nomic-embed-text**: ~100ms per embedding

## 🔧 Advanced Configuration

### Custom Models
```bash
# Use different Ollama model
ollama pull llama3.1:8b-instruct-q4_K_M  # Larger, more capable
# Update OLLAMA_MODEL in .env
```

### Database Optimization
```python
# Enable WAL mode for better concurrency (in database.py)
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
```

### Garmin Sync Customization
```python
# Modify garmin_service.py for different sync intervals
# or custom data filtering
```

## 📞 Support

### Logs and Debugging
- **Application logs**: `backend/data/logs/health_advisor.log`
- **Debug mode**: Set `DEBUG=true` in `.env`
- **Verbose logging**: Set log level to `DEBUG`

### Getting Help
1. Check logs for error messages
2. Verify all prerequisites are installed
3. Test components individually (Ollama, Tesseract, Garmin script)
4. Check GitHub issues for similar problems

### System Info for Support
```bash
# Generate system info
echo "macOS Version: $(sw_vers -productVersion)"
echo "Python Version: $(python --version)"
echo "Node Version: $(node --version)"
echo "Ollama Version: $(ollama --version)"
echo "Tesseract Version: $(tesseract --version | head -1)"
echo "Available RAM: $(sysctl hw.memsize | awk '{print $2/1024/1024/1024 " GB"}')"
echo "Available Disk: $(df -h . | tail -1 | awk '{print $4}')"
```

## 📈 What's Next?

After setup, explore these features:
1. **Health Score**: Understand your composite wellness score
2. **AI Chat**: Ask questions about your data patterns  
3. **Correlation Analysis**: Discover hidden relationships
4. **Goal Tracking**: Set and monitor health objectives
5. **Trend Prediction**: See forecasts for key metrics

---

**🔒 Remember**: Everything stays on your Mac. Your health data never leaves your device unless you explicitly choose to sync with Garmin.