import os
from dotenv import load_dotenv
import httpx
from supabase import create_client, Client, ClientOptions

# Load environment variables from .env file
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("SUPABASE_URL and SUPABASE_KEY must be set in the .env file")

# Create a reusable Supabase client instance
# Separate pooled connections prevent a dropped HTTP/2 stream from failing simultaneous reads.
supabase: Client = create_client(
    SUPABASE_URL, SUPABASE_KEY,
    options=ClientOptions(httpx_client=httpx.Client(http2=False, timeout=20)),
)

"""
Example Usage:

In your other FastAPI files (e.g., main.py or routers/users.py), you can import the `supabase` client and use it directly:

```python
from fastapi import APIRouter
from db import supabase

router = APIRouter()

@router.get("/users")
def get_users():
    # Example: Fetching all rows from the 'user' table
    response = supabase.table("user").select("*").execute()
    return response.data

@router.post("/users")
def create_user(username: str, role: str, school_id: int):
    # Example: Inserting a new row into the 'user' table
    data = {
        "username": username,
        "role": role,
        "school_id": school_id
    }
    response = supabase.table("user").insert(data).execute()
    return response.data
```
"""

