# Deploy ORCHESTRIX

Both apps can use the same GitHub repository and branch. The backend runs on Render and the static frontend runs on Vercel.

## Render backend

| Setting | Value |
| --- | --- |
| Root Directory | `backend` |
| Runtime | Python |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn main:app --host 0.0.0.0 --port $PORT --workers 1` |
| Health Check Path | `/health` |
| Instance | Free for testing |

Set credentials in Render **Environment** using the names in [backend/.env.example](backend/.env.example). Keep Supabase, Twilio, Gemini, Groq and JWT secrets on Render. Set `PUBLIC_BASE_URL` to the actual HTTPS Render URL without a trailing slash. Configure Twilio's inbound webhook as `POST https://<service>.onrender.com/whatsapp-webhook`.

`GROQ_API_KEY` enables transcription. The default `whisper-large-v3-turbo` runs remotely and feeds transcribed questions into the same authorized WhatsApp reply flow. Optional `GROQ_TRANSCRIPTION_MODEL=whisper-large-v3` selects the larger model. `GEMINI_API_KEY` supplies the existing coach and hosted curriculum embeddings. Re-upload curriculum documents if their only copy was in a local vector index.

Use synthetic data for the cloud smoke test. The free service's filesystem is temporary. WhatsApp pairings, inbox history, uploaded curriculum indexes, and generated media stored on disk can disappear after restarts. Keep `FAMILY_INBOX=off` until verified pairings and necessary persistent storage are set up for the deployed environment. Review existing authentication and authorization before using live student records.

## Vercel frontend

Import the same repository, use **Other** for the framework and set **Root Directory** to `frontend`. The checked-in Vercel configuration publishes `public` and forwards API requests to Render. Add `BACKEND_URL=https://<service>.onrender.com` in Vercel's environment settings, then deploy. Once Vercel gives you a URL, set `FRONTEND_URL` on Render to that URL. If you use Google sign-in through Supabase, allow the Vercel URL's `/static/login.html` return path there.

## Verify

Open Render's `/health`, then check login, Dashboard, Agentic Hub and a sample PDF from the Vercel URL. Test `/voice-whatsapp/transcribe` with an administrator session and a short non-sensitive recording before testing Twilio. Check Render's memory during concurrent requests, including report generation and predictive analytics.

For local development, run the backend from `backend` with its own untracked `.env`. With `FRONTEND_URL` empty, FastAPI serves the local frontend from the sibling folder.
