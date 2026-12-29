# OCTOBER 2.0 — Windows Desktop AI

A Windows-first desktop AI workspace with a dynamic audio-reactive neural network, Groq chat/tool calling, Gemini STT/TTS and file uploads.

## Windows desktop app
See `desktop/README-WINDOWS.md` for setup, running the Electron desktop app and building an installer.

## Browser development mode
1. Install Python 3.10+.
2. `pip install -r requirements.txt`
3. Set `GROQ_API_KEY` and `GEMINI_API_KEY`.
4. Run `python app.py` and open `http://127.0.0.1:8000`.

## Render hosting
The existing `render.yaml` deploys the web dashboard. Render is optional for the Windows desktop app; local desktop mode runs its own backend. Add API keys as environment secrets if using Render.

## Codex CLI
See `CODEX-LOCAL.md` and `desktop/README-WINDOWS.md`. Codex CLI runs locally on the PC. OCTOBER does not provide remote shell access or unattended command execution.
