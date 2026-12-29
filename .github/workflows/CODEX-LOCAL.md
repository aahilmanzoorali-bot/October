# OCTOBER + Codex CLI (PC companion plan)

The hosted Render service cannot directly control a process or files on your PC. Codex CLI must run locally on the computer where the project workspace lives.

## Local setup
1. Install Codex CLI using the official OpenAI instructions: https://developers.openai.com/codex/cli/
2. Sign in to Codex CLI on your PC.
3. Open a terminal in the project folder and run `codex`.
4. Use Codex CLI to work on the OCTOBER repository locally. Review proposed edits and commands before approving them.

## Important architecture note
This release includes the Codex workspace entry in the UI but does not expose a remote shell or automatically execute commands. A secure local companion service is a separate component: it should bind to 127.0.0.1 only, authenticate requests, restrict work to a selected workspace, and require approval before running commands or applying patches. Do not expose a Codex CLI endpoint publicly on Render.

## File uploads
The web interface accepts common source, text, document and archive files. Render's `/tmp` storage is ephemeral; files may disappear after restarts or redeploys. Use a persistent disk or an authenticated storage provider for durable file storage.
