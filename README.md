# FastAPI Backend

A basic FastAPI project with a root GET endpoint and a health POST endpoint.

## Prerequisites
- Python 3.7+

## Installation

1. Create and activate a virtual environment (recommended):
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

2. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Running the Server Locally

To start the server with auto-reload enabled (useful for development):

```bash
uvicorn main:app --reload
```

The API will be available at: `http://127.0.0.1:8000`

### Endpoints
- `GET /` - Returns `{"status": "running"}`
- `POST /health` - Returns `{"message": "API working"}`
