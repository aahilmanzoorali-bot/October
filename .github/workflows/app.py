import os, json, base64, datetime, ast, operator, mimetypes, uuid
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename
from groq import Groq
from google import genai
from google.genai import types

app = Flask(__name__, static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = 18 * 1024 * 1024
UPLOAD_DIR = Path(os.getenv("OCTOBER_UPLOAD_DIR", "/tmp/october-uploads"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx", ".csv", ".json", ".py", ".js", ".ts", ".html", ".css", ".yaml", ".yml", ".xml", ".log", ".zip"}

SYSTEM = """You are OCTOBER, a capable, calm personal AI assistant inspired by a futuristic desktop assistant.
Help with planning, coding explanations and multitasking. Be clear and honest. Never claim to have performed an action you did not perform.
For consequential actions, explain what you intend to do and ask for confirmation before acting. Do not access accounts or devices unless a tool explicitly provides that capability.
Keep answers concise unless detail is requested."""

def calculator(expression):
    allowed = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
               ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
               ast.USub: operator.neg, ast.UAdd: operator.pos}
    def walk(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float): return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in allowed:
            return allowed[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in allowed:
            return allowed[type(node.op)](walk(node.operand))
        raise ValueError("Only basic arithmetic is supported.")
    return str(walk(ast.parse(expression, mode="eval").body))

TOOLS = [
 {"type":"function","function":{"name":"calculator","description":"Evaluate a basic arithmetic expression safely.","parameters":{"type":"object","properties":{"expression":{"type":"string"}},"required":["expression"]}}},
 {"type":"function","function":{"name":"get_current_time","description":"Get the current server time in UTC.","parameters":{"type":"object","properties":{}}}}
]
def run_tool(name, args):
    if name == "calculator": return calculator(args.get("expression",""))
    if name == "get_current_time": return datetime.datetime.now(datetime.timezone.utc).isoformat()
    return "Tool not available."

@app.get("/")
def home(): return send_from_directory("static", "index.html")

@app.get("/health")
def health(): return jsonify(status="ok", app="OCTOBER", version="2.0")

@app.post("/api/chat")
def chat():
    if not os.getenv("GROQ_API_KEY"):
        return jsonify(error="Add GROQ_API_KEY in your Render environment variables."), 503
    data = request.get_json(force=True)
    history = data.get("messages", [])[-24:]
    messages = [{"role":"system","content":SYSTEM}]
    for m in history:
        if m.get("role") in ("user","assistant") and isinstance(m.get("content"),str):
            messages.append({"role":m["role"],"content":m["content"][:8000]})
    try:
        client = Groq(api_key=os.environ["GROQ_API_KEY"])
        for _ in range(4):
            result = client.chat.completions.create(
                model=os.getenv("GROQ_MODEL","llama-3.3-70b-versatile"),
                messages=messages, tools=TOOLS, tool_choice="auto", temperature=0.6)
            msg = result.choices[0].message
            if not msg.tool_calls: return jsonify(reply=msg.content or "I couldn't generate a response.")
            messages.append({"role":"assistant","content":msg.content or "",
                             "tool_calls":[t.model_dump() for t in msg.tool_calls]})
            for call in msg.tool_calls:
                try: args = json.loads(call.function.arguments or "{}")
                except Exception: args = {}
                try: output = run_tool(call.function.name, args)
                except Exception as exc: output = "Tool error: " + str(exc)
                messages.append({"role":"tool","tool_call_id":call.id,"content":str(output)})
        return jsonify(reply="I reached the tool-call limit. Please try a simpler request.")
    except Exception:
        app.logger.exception("Groq chat failed")
        return jsonify(error="Chat service error. Check your Groq key and model settings."), 502

@app.post("/api/upload")
def upload():
    if "files" not in request.files: return jsonify(error="Choose files to upload."), 400
    saved = []
    for f in request.files.getlist("files"):
        name = secure_filename(f.filename or "")
        suffix = Path(name).suffix.lower()
        if not name or suffix not in ALLOWED_EXTENSIONS:
            continue
        stored = f"{uuid.uuid4().hex}_{name}"
        target = UPLOAD_DIR / stored
        f.save(target)
        saved.append({"name": name, "size": target.stat().st_size, "id": stored})
    if not saved: return jsonify(error="No supported files were uploaded."), 400
    return jsonify(files=saved, note="Uploads are temporary on Render and may disappear when the service restarts.")

@app.post("/api/transcribe")
def transcribe():
    if not os.getenv("GEMINI_API_KEY"): return jsonify(error="Add GEMINI_API_KEY in Render."), 503
    upload = request.files.get("audio")
    if not upload: return jsonify(error="No audio file received."), 400
    try:
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        response = client.models.generate_content(
            model=os.getenv("GEMINI_STT_MODEL","gemini-2.5-flash"),
            contents=[types.Part.from_bytes(data=upload.read(), mime_type=upload.mimetype or "audio/webm"),
                      "Transcribe the spoken words exactly. Return only the transcription."])
        return jsonify(text=response.text or "")
    except Exception:
        app.logger.exception("Gemini transcription failed")
        return jsonify(error="Speech recognition failed. Check Gemini settings or try again."), 502

@app.post("/api/speak")
def speak():
    if not os.getenv("GEMINI_API_KEY"): return jsonify(error="Add GEMINI_API_KEY in Render."), 503
    text = (request.get_json(force=True).get("text") or "").strip()[:2500]
    if not text: return jsonify(error="No text to speak."), 400
    try:
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        response = client.models.generate_content(
            model=os.getenv("GEMINI_TTS_MODEL","gemini-2.5-flash-preview-tts"),
            contents="Read naturally and clearly: " + text,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore")))))
        audio = response.candidates[0].content.parts[0].inline_data.data
        return jsonify(audio=base64.b64encode(audio).decode("ascii"), mime="audio/wav")
    except Exception:
        app.logger.exception("Gemini speech generation failed")
        return jsonify(error="Speech generation failed. Check Gemini settings or try again."), 502

if __name__ == "__main__":
    app.run(host=os.getenv("HOST","127.0.0.1"), port=int(os.getenv("PORT","8000")))
