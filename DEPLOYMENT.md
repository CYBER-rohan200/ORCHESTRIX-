# ORCHESTRIX deployment

Create `.env` from `.env.example` in this folder. Put Supabase, Twilio and Gemini credentials plus a long random JWT secret there. Keep `.env` private.

Install dependencies with `venv\Scripts\python.exe -m pip install -r requirements.txt`, then run `venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000`.

This repository excludes `.env`, the virtual environment, local SQLite inbox data, runtime logs, generated PDFs and local vectorstore files. Those are machine-specific or contain private data.

Set `PUBLIC_BASE_URL` to the HTTPS URL that reaches this FastAPI service. Configure the Twilio WhatsApp sender webhook as `POST https://your-host/whatsapp-webhook`. For local development, use an HTTPS tunnel and update `PUBLIC_BASE_URL` whenever the tunnel URL changes.

`SUPABASE_URL` and `SUPABASE_KEY` are required for the database. `GEMINI_API_KEY` enables Gemini coach and image generation. Local coach and diagram fallbacks remain available when Gemini is unavailable.
