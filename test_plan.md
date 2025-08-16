# Test Plan - Local Health Advisor

## Overview
Comprehensive testing strategy for the Local Health Advisor application covering unit tests, integration tests, and user acceptance tests.

## Test Categories

### 1. UNIT TESTS

#### Backend Services Tests

**A. Data Models & Schemas (`tests/test_schemas.py`)**
```python
def test_activity_model_validation():
    """Test Activity model with valid/invalid data"""
    # Valid activity
    # Invalid duration (negative)
    # Missing required fields
    # Type validation

def test_biomarker_model_normalization():
    """Test biomarker unit normalization"""
    # mg/dL to mmol/L conversion
    # Reference range validation
    # Confidence score bounds

def test_llm_context_builder():
    """Test LLM context assembly"""
    # Complete context with all data
    # Partial context (missing biomarkers)
    # Empty context handling
```

**B. Garmin Service Tests (`tests/test_garmin_service.py`)**
```python
def test_garmin_sync_incremental():
    """Test incremental sync logic"""
    # First sync (full)
    # Subsequent sync (incremental only)
    # Duplicate detection
    # Date range filtering

def test_activity_parsing():
    """Test Garmin activity data parsing"""
    # Running activity with HR zones
    # Cycling with route data
    # Strength training (no GPS)
    # Malformed data handling

def test_sync_state_management():
    """Test sync state persistence"""
    # Update last timestamp
    # Handle sync failures
    # Reset sync state
```

**C. PDF Service Tests (`tests/test_pdf_service.py`)**
```python
def test_pdf_text_extraction():
    """Test PDF text extraction"""
    # Native PDF with selectable text
    # Scanned PDF requiring OCR
    # Password-protected PDF
    # Corrupted PDF file

def test_biomarker_pattern_matching():
    """Test biomarker extraction patterns"""
    # Standard lab report format
    # Non-standard formats
    # Multiple biomarkers per document
    # False positive handling

def test_reference_range_assignment():
    """Test reference range matching"""
    # Age-adjusted ranges
    # Gender-specific ranges
    # Unit conversion with ranges
```

**D. LLM Service Tests (`tests/test_llm_service.py`)**
```python
def test_prompt_generation():
    """Test prompt template assembly"""
    # General health analysis prompt
    # Correlation analysis prompt
    # Context length limits
    # Missing data handling

def test_response_parsing():
    """Test LLM response parsing"""
    # Valid JSON response
    # Malformed JSON fallback
    # Confidence score validation
    # UI card extraction

def test_ollama_integration():
    """Test Ollama API integration"""
    # Successful API call
    # Timeout handling
    # Service unavailable
    # Model not found
```

**E. Analytics Service Tests (`tests/test_analytics.py`)**
```python
def test_correlation_calculation():
    """Test correlation analysis"""
    # Strong positive correlation
    # Negative correlation
    # No correlation
    # Insufficient data

def test_trend_analysis():
    """Test trend detection"""
    # Increasing trend
    # Decreasing trend
    # Stable pattern
    # Volatile data

def test_prediction_accuracy():
    """Test trend forecasting"""
    # Linear trend extrapolation
    # Confidence intervals
    # Short-term vs long-term
    # Model validation
```

#### Frontend Component Tests

**F. React Component Tests (`frontend/src/__tests__/`)**
```javascript
// HealthScoreRing.test.tsx
describe('HealthScoreRing', () => {
  test('renders score correctly', () => {
    // Score display
    // Ring animation
    // Color coding by score
    // Accessibility labels
  });
});

// MetricCard.test.tsx  
describe('MetricCard', () => {
  test('displays metric with trend', () => {
    // Value formatting
    // Trend indicators
    // Loading states
    // Error states
  });
});

// ChatInterface.test.tsx
describe('ChatInterface', () => {
  test('handles user input and responses', () => {
    // Message sending
    // Response display
    // Loading indicators
    // Error handling
  });
});
```

### 2. INTEGRATION TESTS

#### API Integration Tests (`tests/integration/`)

**A. Database Integration (`test_database_integration.py`)**
```python
async def test_activity_crud_operations():
    """Test complete activity CRUD cycle"""
    # Create activity
    # Read activity
    # Update activity
    # Delete activity
    # Verify database state

async def test_analytics_data_flow():
    """Test data flow to analytics database"""
    # Insert activities in main DB
    # Trigger analytics update
    # Verify aggregated data
    # Check correlation calculations
```

**B. External Service Integration (`test_external_services.py`)**
```python
async def test_garmin_script_execution():
    """Test actual Garmin script execution"""
    # Valid credentials
    # Date range parameters
    # Output file generation
    # Data format validation

async def test_ollama_model_responses():
    """Test LLM model responses"""
    # Model availability
    # Response quality
    # Response time
    # Memory usage
```

**C. File Processing Integration (`test_file_processing.py`)**
```python
async def test_pdf_processing_pipeline():
    """Test complete PDF processing"""
    # Upload PDF file
    # OCR processing
    # Biomarker extraction
    # Database storage
    # Vector indexing

async def test_large_file_handling():
    """Test handling of large files"""
    # Maximum file size limits
    # Memory usage during processing
    # Progress tracking
    # Error recovery
```

### 3. END-TO-END TESTS

#### User Journey Tests (`tests/e2e/`)

**A. New User Onboarding (`test_onboarding.py`)**
```python
def test_first_user_experience():
    """Test complete new user flow"""
    # 1. Open application
    # 2. Set up profile
    # 3. Configure Garmin sync
    # 4. First data sync
    # 5. View dashboard
    # 6. Upload lab report
    # 7. Ask AI question
    # 8. Set health goal
```

**B. Daily Usage Scenarios (`test_daily_usage.py`)**
```python
def test_daily_dashboard_check():
    """Test typical daily usage"""
    # 1. Open dashboard
    # 2. Review health score
    # 3. Check recent activities
    # 4. Read AI insights
    # 5. Update goal progress

def test_lab_report_upload_flow():
    """Test lab report processing"""
    # 1. Navigate to Health Records
    # 2. Upload PDF file
    # 3. Wait for processing
    # 4. Review extracted biomarkers
    # 5. Edit/confirm values
    # 6. View updated trends
```

**C. Data Analysis Workflows (`test_analysis_workflows.py`)**
```python
def test_correlation_discovery():
    """Test correlation analysis workflow"""
    # 1. Navigate to AI Insights
    # 2. View correlation heatmap
    # 3. Click on strong correlation
    # 4. View detailed analysis
    # 5. Ask follow-up questions
    # 6. Get recommendations

def test_trend_analysis_workflow():
    """Test trend analysis and prediction"""
    # 1. Select biomarker timeline
    # 2. Choose time range
    # 3. View trend analysis
    # 4. Generate predictions
    # 5. Set trend-based goals
```

### 4. PERFORMANCE TESTS

#### Load Testing (`tests/performance/`)

**A. Database Performance (`test_db_performance.py`)**
```python
def test_large_dataset_queries():
    """Test performance with large datasets"""
    # 10K+ activities
    # 1K+ biomarkers
    # Complex correlation queries
    # Analytics aggregation speed

def test_concurrent_access():
    """Test concurrent database access"""
    # Multiple sync operations
    # Simultaneous read/write
    # Transaction handling
    # Deadlock prevention
```

**B. LLM Performance (`test_llm_performance.py`)**
```python
def test_response_times():
    """Test LLM response performance"""
    # Simple questions (<5s)
    # Complex analysis (<15s)
    # Batch processing
    # Memory usage patterns

def test_model_memory_usage():
    """Test model memory consumption"""
    # Initial model loading
    # Peak memory during inference
    # Memory cleanup
    # Multiple concurrent requests
```

**C. File Processing Performance (`test_file_performance.py`)**
```python
def test_pdf_processing_speed():
    """Test PDF processing performance"""
    # Single page document
    # Multi-page documents
    # OCR-heavy documents
    # Batch processing

def test_garmin_sync_performance():
    """Test Garmin sync performance"""
    # Full sync (1 year data)
    # Incremental sync
    # Large activity files
    # Network timeout handling
```

### 5. SECURITY & PRIVACY TESTS

#### Privacy Validation (`tests/privacy/`)

**A. Data Isolation (`test_data_privacy.py`)**
```python
def test_no_external_data_leakage():
    """Verify no data sent externally"""
    # Monitor network traffic
    # Verify local-only processing
    # Check for telemetry data
    # Validate encryption at rest

def test_user_data_separation():
    """Test multi-user data isolation"""
    # User profile separation
    # Data access controls
    # Session management
    # Data export boundaries
```

**B. Input Sanitization (`test_input_validation.py`)**
```python
def test_malicious_input_handling():
    """Test handling of malicious inputs"""
    # SQL injection attempts
    # XSS in chat inputs
    # File upload validation
    # Path traversal prevention

def test_data_validation():
    """Test comprehensive data validation"""
    # Biomarker value ranges
    # Date range validation
    # File type restrictions
    # Size limit enforcement
```

### 6. ACCESSIBILITY TESTS

#### A11y Compliance (`tests/accessibility/`)

**A. WCAG Compliance (`test_accessibility.py`)**
```python
def test_keyboard_navigation():
    """Test full keyboard navigation"""
    # Tab order correctness
    # Focus indicators
    # Skip links
    # Keyboard shortcuts

def test_screen_reader_compatibility():
    """Test screen reader support"""
    # ARIA labels
    # Semantic markup
    # Live regions
    # Alternative text
```

### 7. BROWSER & PLATFORM COMPATIBILITY

#### Cross-Platform Tests (`tests/compatibility/`)

**A. Browser Testing (`test_browser_compatibility.py`)**
```python
def test_chrome_compatibility():
    """Test Chrome browser features"""
    # Latest Chrome version
    # WebGL for charts
    # File API support
    # LocalStorage usage

def test_safari_compatibility():
    """Test Safari-specific features"""
    # Safari privacy settings
    # File upload handling
    # CSS grid layout
    # Date picker support
```

**B. macOS Version Testing (`test_macos_compatibility.py`)**
```python
def test_macos_monterey():
    """Test macOS 12.x compatibility"""
    # Python 3.11 support
    # File permissions
    # Security restrictions
    # Notification handling

def test_apple_silicon():
    """Test Apple Silicon compatibility"""
    # M1/M2 processor support
    # Native binary performance
    # Memory management
    # Power efficiency
```

## Test Execution Strategy

### Automated Testing Pipeline

```yaml
# .github/workflows/test.yml
name: Test Suite
on: [push, pull_request]

jobs:
  unit-tests:
    runs-on: ubuntu-latest
    steps:
      - name: Run unit tests
        run: pytest tests/unit/ -v --cov

  integration-tests:
    runs-on: macos-latest
    steps:
      - name: Setup Ollama
        run: |
          curl -fsSL https://ollama.ai/install.sh | sh
          ollama pull llama3.2:3b-instruct-q4_K_M
      - name: Run integration tests
        run: pytest tests/integration/ -v

  e2e-tests:
    runs-on: macos-latest
    steps:
      - name: Run E2E tests
        run: playwright test tests/e2e/
```

### Test Data Management

**Test Fixtures (`tests/fixtures/`)**
```python
# test_data.py
SAMPLE_ACTIVITY = {
    "activityId": "test_001",
    "activityType": "running",
    "startTimeGMT": "2024-01-15T07:00:00.000Z",
    "duration": 1725,  # 28:45
    "distance": 5200,  # 5.2 km
    "averageHR": 156,
    "calories": 312
}

SAMPLE_BIOMARKER = {
    "name": "Total Cholesterol",
    "value": 220,
    "unit": "mg/dL",
    "date": "2024-01-15",
    "reference_range": {"low": 0, "high": 200}
}

SAMPLE_PDF_CONTENT = """
    COMPREHENSIVE METABOLIC PANEL
    Patient: John Smith
    Date: 01/15/2024
    
    Total Cholesterol: 220 mg/dL  (Reference: <200)
    LDL Cholesterol: 145 mg/dL    (Reference: <100)
    HDL Cholesterol: 45 mg/dL     (Reference: >40)
    Triglycerides: 132 mg/dL      (Reference: <150)
"""
```

### Test Coverage Goals

| Component | Target Coverage |
|-----------|----------------|
| Backend Services | 90%+ |
| API Endpoints | 85%+ |
| Frontend Components | 80%+ |
| Integration Flows | 95%+ |
| Critical Paths | 100% |

### Test Execution Schedule

**Pre-Commit Tests**
- Unit tests (< 2 minutes)
- Linting and formatting
- Type checking

**CI/CD Pipeline**
- Full unit test suite
- Integration tests
- Security scans
- Performance benchmarks

**Release Testing**
- Full E2E test suite
- Cross-platform validation
- Performance regression tests
- Accessibility compliance

**Post-Release Monitoring**
- Error rate monitoring
- Performance metrics
- User behavior analytics
- Health check endpoints

## Test Environment Setup

### Local Development
```bash
# Install test dependencies
pip install pytest pytest-asyncio pytest-cov httpx

# Setup test database
export TEST_DATABASE_URL="sqlite:///:memory:"

# Run unit tests
pytest tests/unit/ -v

# Run with coverage
pytest --cov=backend tests/

# Run specific test category
pytest -m "unit and not slow"
```

### CI/CD Environment
```yaml
environment:
  TEST_MODE: true
  OLLAMA_BASE_URL: http://localhost:11434
  DATABASE_URL: postgresql://test:test@localhost:5432/test_db
  DISABLE_EXTERNAL_APIS: true
```

## Acceptance Criteria

### Feature Acceptance Tests

**Dashboard Load Time**
- Initial load: < 2 seconds
- Subsequent navigation: < 1 second
- Data refresh: < 5 seconds

**AI Response Quality**
- Relevance score: > 80%
- Response time: < 10 seconds
- Confidence accuracy: ±10%

**Data Processing Accuracy**
- Garmin sync: 100% data integrity
- PDF extraction: > 95% accuracy
- Correlation detection: > 90% statistical validity

**Privacy Compliance**
- Zero external data transmission (unless user-enabled)
- Complete data export capability
- Secure data deletion

### User Experience Metrics

**Usability Benchmarks**
- Task completion rate: > 95%
- User error rate: < 5%
- Accessibility compliance: WCAG 2.1 AA

**Performance Standards**
- Memory usage: < 4GB sustained
- CPU usage: < 50% average
- Storage growth: < 1GB/month

---

This comprehensive test plan ensures the Local Health Advisor is reliable, secure, and provides an excellent user experience across all supported platforms and use cases.