# Integrated Admissions Kiosk System

A production-ready, comprehensive admissions kiosk system that orchestrates discovery testing, learning DNA profiling, certificate generation, and WhatsApp delivery in a unified workflow.

## 🎯 Overview

The Integrated Admissions Kiosk System provides a complete end-to-end solution for educational institutions to:

- **Assess** student learning aptitude through adaptive discovery tests
- **Generate** AI-powered learning DNA profiles
- **Create** professional certificates with detailed analytics
- **Deliver** certificates via WhatsApp with tracking
- **Monitor** complete workflow with comprehensive logging

## 🏗️ Architecture

### Core Components

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Frontend      │    │   API Layer      │    │  Service Layer │
│                 │    │                  │    │                 │
│ • Dashboard     │◄──►│ • REST Endpoints │◄──►│ • Kiosk Service │
│ • Kiosk Controls│    │ • Validation     │    │ • Discovery     │
│ • Status Display│    │ • Error Handling │    │ • Certificate   │
│ • Logs View     │    │ • Middleware     │    │ • WhatsApp      │
└─────────────────┘    └──────────────────┘    └─────────────────┘
         │                       │                       │
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Database      │    │   AI Agents      │    │  External       │
│                 │    │                  │    │  Services       │
│ • Sessions      │    │ • Learning DNA   │    │ • Twilio/WhatsApp│
│ • Profiles      │    │ • Profile Gen    │    │ • PDF Generation│
│ • Certificates  │    │ • Fallback Logic │    │ • Error Recovery│
│ • Delivery Logs │    │ • Scoring        │    │                 │
└─────────────────┘    └──────────────────┘    └─────────────────┘
```

### Key Services

#### 1. AdmissionsKioskService
**Primary orchestrator** for the complete workflow:
- Session management and state tracking
- Workflow coordination between services
- Error handling and recovery
- Performance monitoring

#### 2. DiscoveryTestService
**Adaptive assessment engine**:
- 5-dimension aptitude testing
- Adaptive difficulty based on performance
- Real-time scoring and analytics
- Session persistence

#### 3. LearningDNACertificateService
**Certificate generation and delivery**:
- Professional PDF creation with QR codes
- Public/private access control
- Expiration management
- WhatsApp integration

#### 4. WhatsApp Service
**Delivery and communication**:
- Template-based messaging
- Media attachment support
- Delivery status tracking
- Retry logic with exponential backoff

## 🚀 Quick Start

### Prerequisites

- Python 3.9+
- PostgreSQL database
- Twilio account (for WhatsApp)
- Redis (optional, for caching)

### Installation

1. **Clone and setup**:
```bash
git clone <repository-url>
cd admissions-kiosk
pip install -r requirements.txt
```

2. **Environment configuration**:
```bash
cp .env.example .env
# Edit .env with your configuration
```

3. **Database setup**:
```bash
# Run database migrations
psql -d your_database -f migrations/create_admissions_kiosk_tables.sql
```

4. **Start the application**:
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Environment Variables

```bash
# Database
DATABASE_URL=postgresql://user:password@localhost/kiosk_db
SUPABASE_URL=your_supabase_url
SUPABASE_KEY=your_supabase_key

# WhatsApp/Twilio
TWILIO_ACCOUNT_SID=your_twilio_sid
TWILIO_AUTH_TOKEN=your_twilio_token
TWILIO_WHATSAPP_NUMBER=your_whatsapp_number

# AI Services
GEMINI_API_KEY=your_gemini_api_key
OPENAI_API_KEY=your_openai_api_key

# Application
DEBUG=false
LOG_LEVEL=INFO
MAX_CONCURRENT_SESSIONS=100
```

## 📋 API Documentation

### Base URL: `http://localhost:8000/admissions-kiosk`

### Core Endpoints

#### Session Management
```http
POST /session/create
GET  /session/{session_id}/status
```

#### Discovery Test
```http
POST /discovery/start
POST /discovery/answer
```

#### Learning Profile & Certificate
```http
POST /profile/generate
POST /certificate/generate
POST /certificate/deliver
GET  /certificate/download/{token}
```

#### Workflow & Utilities
```http
POST /workflow/complete
GET  /session/{session_id}/delivery-logs
POST /admin/cleanup
GET  /health
```

### Example: Complete Workflow

```bash
# 1. Create session
curl -X POST "http://localhost:8000/admissions-kiosk/session/create" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 123,
    "student_name": "John Doe",
    "parent_phone": "+1234567890"
  }'

# 2. Run complete workflow (single API call)
curl -X POST "http://localhost:8000/admissions-kiosk/workflow/complete" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 123,
    "student_name": "John Doe",
    "parent_phone": "+1234567890",
    "simulated_answers": ["A", "B", "C", "A", "B"],
    "delivery_mode": "secure_link"
  }'
```

## 🎨 Frontend Integration

### Dashboard Features

The integrated dashboard provides:

- **Real-time session monitoring**
- **One-click workflow execution**
- **Interactive kiosk controls**
- **Live status updates**
- **Delivery log viewing**
- **Certificate preview**

### Key JavaScript Functions

```javascript
// Start integrated kiosk workflow
await startKioskDiscoveryTest();

// Generate learning profile and certificate
await generateLearningDNAPDF();

// Send via WhatsApp
await sendCertificateWhatsApp();

// Run complete workflow simulation
await simulateKioskCompletion();

// View delivery logs
await viewDeliveryLogs();

// Preview certificates
await previewCertificates();
```

## 🧪 Testing

### Run All Tests
```bash
# Unit and integration tests
pytest tests/test_admissions_kiosk.py -v

# API endpoint tests
pytest tests/test_api_endpoints.py -v

# Frontend integration tests
pytest tests/test_frontend_integration.py -v
```

### Integration Validation
```bash
# Comprehensive system validation
python validate_integration.py

# View detailed results
cat integration_validation_results.json
```

### Test Coverage

- ✅ Service layer functionality
- ✅ API endpoint validation
- ✅ Database operations
- ✅ Error handling scenarios
- ✅ Frontend integration
- ✅ Performance metrics
- ✅ Concurrent operations

## 📊 Monitoring & Logging

### Error Handling

The system includes comprehensive error handling:

```python
from app.core.error_handling import KioskError, error_logger

try:
    # Your operation
    pass
except KioskError as e:
    error_logger.log_error(e, request)
    # Handle error
```

### Performance Monitoring

```python
from app.core.error_handling import error_logger

# Log performance metrics
error_logger.log_performance_metric(
    operation="certificate_generation",
    duration_ms=1500,
    success=True,
    session_id=session_id
)
```

### Health Checks

```bash
# System health status
curl http://localhost:8000/admissions-kiosk/health

# Response includes:
# - Active sessions count
# - Service status
# - Supported workflows
```

## 🔧 Configuration

### Service Configuration

```python
# In app/services/admissions_kiosk_service.py
class AdmissionsKioskService:
    def __init__(self):
        self._cleanup_interval = 3600  # 1 hour
        self._session_timeout = 7200   # 2 hours
```

### WhatsApp Templates

```python
# In whatsapp_service.py
WHATSAPP_TEMPLATES = {
    "certificate_delivery_media": "Hello Parent, {student_name}'s certificate is ready...",
    "certificate_delivery_link": "Hello Parent, {student_name}'s certificate link: {download_url}",
    "certificate_delivery_failure": "We generated {student_name}'s certificate, but delivery failed..."
}
```

## 🚀 Production Deployment

### Docker Deployment

```dockerfile
# Dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Docker Compose

```yaml
# docker-compose.yml
version: '3.8'
services:
  kiosk-api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - TWILIO_ACCOUNT_SID=${TWILIO_ACCOUNT_SID}
      - TWILIO_AUTH_TOKEN=${TWILIO_AUTH_TOKEN}
    depends_on:
      - postgres
      - redis

  postgres:
    image: postgres:13
    environment:
      POSTGRES_DB: kiosk_db
      POSTGRES_USER: kiosk_user
      POSTGRES_PASSWORD: kiosk_password
    volumes:
      - postgres_data:/var/lib/postgresql/data

  redis:
    image: redis:6-alpine
    ports:
      - "6379:6379"

volumes:
  postgres_data:
```

### Environment-Specific Configs

```bash
# Production
export DEBUG=false
export LOG_LEVEL=WARNING
export MAX_CONCURRENT_SESSIONS=1000

# Development
export DEBUG=true
export LOG_LEVEL=DEBUG
export MAX_CONCURRENT_SESSIONS=10
```

## 🔒 Security Considerations

### Data Protection

- **PII Encryption**: Sensitive data encrypted at rest
- **Access Control**: Role-based permissions
- **Audit Logging**: Complete audit trail
- **Data Retention**: Configurable retention policies

### API Security

- **Input Validation**: Comprehensive validation on all inputs
- **Rate Limiting**: Prevent abuse and DoS attacks
- **CORS Configuration**: Proper cross-origin setup
- **Authentication**: JWT-based auth (optional)

### Certificate Security

- **Private Tokens**: Secure access for private certificates
- **Expiration**: Automatic token expiration
- **Access Levels**: Public vs private certificate access
- **QR Code Security**: Dashboard access control

## 📈 Performance Optimization

### Caching Strategy

```python
# Redis caching for frequently accessed data
import redis

redis_client = redis.Redis(host='localhost', port=6379, db=0)

# Cache learning profiles
cache_key = f"learning_profile:{user_id}"
redis_client.setex(cache_key, 3600, profile_json)
```

### Database Optimization

```sql
-- Indexes for performance
CREATE INDEX idx_kiosk_sessions_user_status 
ON kiosk_sessions(user_id, workflow_status);

-- Partitioning for large tables
CREATE TABLE delivery_logs_2024 PARTITION OF delivery_logs
FOR VALUES FROM ('2024-01-01') TO ('2025-01-01');
```

### Async Operations

```python
# Background certificate generation
from celery import Celery

app = Celery('kiosk')

@app.task
def generate_certificate_async(session_id):
    # Generate certificate in background
    pass
```

## 🔄 Maintenance

### Regular Tasks

1. **Session Cleanup**: Clean expired sessions
```bash
curl -X POST http://localhost:8000/admissions-kiosk/admin/cleanup
```

2. **Log Rotation**: Rotate application logs
3. **Database Maintenance**: Vacuum and analyze tables
4. **Certificate Cleanup**: Remove expired certificates

### Monitoring Alerts

- **Error Rate**: Alert if error rate > 5%
- **Response Time**: Alert if avg response time > 2s
- **WhatsApp Delivery**: Alert if delivery failure rate > 10%
- **Database Performance**: Alert on slow queries

## 🐛 Troubleshooting

### Common Issues

#### 1. WhatsApp Delivery Failed
```bash
# Check Twilio credentials
curl -X POST http://localhost:8000/admissions-kiosk/health

# Verify phone number format
# Must start with + and include country code
```

#### 2. Certificate Generation Failed
```bash
# Check PDF directory permissions
ls -la pdfs/learning_dna_certificates/

# Verify ReportLab installation
pip show reportlab
```

#### 3. Database Connection Issues
```bash
# Test database connectivity
python -c "from db import supabase; print(supabase.table('users').select('count').execute())"

# Check connection string
echo $DATABASE_URL
```

### Debug Mode

```python
# Enable debug logging
import logging
logging.getLogger("kiosk_error_handler").setLevel(logging.DEBUG)

# Enable detailed error responses
export DEBUG=true
```

## 📚 API Reference

### Response Formats

#### Success Response
```json
{
  "success": true,
  "message": "Operation completed successfully",
  "data": {
    "session_id": "uuid-string",
    "status": "completed"
  }
}
```

#### Error Response
```json
{
  "error": "Error message",
  "error_code": "ERROR_CODE",
  "category": "validation",
  "severity": "medium",
  "session_id": "uuid-string",
  "timestamp": "2023-01-01T12:00:00Z"
}
```

### Status Codes

| Status | Meaning |
|--------|---------|
| 200 | Success |
| 400 | Bad Request (Validation Error) |
| 401 | Unauthorized |
| 403 | Forbidden |
| 404 | Not Found |
| 422 | Unprocessable Entity (Business Logic Error) |
| 500 | Internal Server Error |

## 🤝 Contributing

### Development Workflow

1. **Fork** the repository
2. **Create** feature branch
3. **Add** tests for new functionality
4. **Run** validation suite
5. **Submit** pull request

### Code Standards

- **Python**: PEP 8 compliance
- **Type Hints**: Full type annotation
- **Documentation**: Comprehensive docstrings
- **Testing**: >90% code coverage

### Pre-commit Hooks

```bash
# Install pre-commit hooks
pre-commit install

# Run checks
pre-commit run --all-files
```

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

### Get Help

- **Documentation**: This README and inline code comments
- **Issues**: GitHub Issues for bug reports
- **Discussions**: GitHub Discussions for questions
- **Email**: support@yourorganization.com

### Emergency Contacts

- **Technical Lead**: tech-lead@yourorganization.com
- **DevOps**: devops@yourorganization.com
- **Product Manager**: pm@yourorganization.com

---

## 🎉 Summary

The Integrated Admissions Kiosk System provides a complete, production-ready solution for educational assessment and certificate delivery. With comprehensive error handling, monitoring, and testing, it's designed for reliable operation in production environments.

**Key Features:**
- ✅ End-to-end workflow orchestration
- ✅ AI-powered learning profiles
- ✅ Professional certificate generation
- ✅ WhatsApp delivery with tracking
- ✅ Comprehensive error handling
- ✅ Production-ready monitoring
- ✅ Full test coverage
- ✅ Scalable architecture

**Ready for production deployment!** 🚀
