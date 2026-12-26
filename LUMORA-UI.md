# Lumora web interface

Run from the fastapi_backend folder using PowerShell. The existing application configuration, database and provider credentials are required. Keep all private configuration outside static.

    .\venv\Scripts\python.exe -m pip install -r requirements.txt
    .\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000

Skip installation for the configured virtual environment. No Node server or frontend build step is required. Do not start a second server on the same port.

* http://127.0.0.1:8000/ opens the tour. Use the bottom-right control to pause or play.
* /static/login.html opens account access and remains the Google redirect target.
* /static/admin.html opens the authenticated dashboard. Press Ctrl+K or Cmd+K for shortcuts.
* /static/index.html opens the standalone authenticated Hub.

The static directory includes the Three.js module, GSAP and ScrollTrigger distributions and Inter Latin. Versions used are Three.js 0.170.0 and GSAP 3.13.0. Retain the bundled notices. Existing Tailwind, Font Awesome and Supabase scripts still require internet access.

Edit nova.css for tokens and layout, story.js for tour controls, scene.js for the renderer and desk.js for dashboard navigation. The animation uses a single WebGL2 canvas with a Canvas 2D fallback. Reduced motion starts paused. Account totals come from roster.js and the recent activity panel mirrors this tab’s Hub log.

Before deployment check the OAuth redirect allowlist for your host. Verify account edits, tests, alerts and WhatsApp delivery with dedicated test accounts and a consenting recipient. The delivery demo can send a real message.
