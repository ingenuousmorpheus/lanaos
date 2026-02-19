#!/usr/bin/env python3

# ================================================================
# LANA OS â€” WITH FULL COMPUTER CONTROL
# ================================================================
# This version adds a "computer" tool that gives Lana:
# - Mouse control (click, move, drag)
# - Keyboard control (type, press keys)
# - Screenshots
# - Window/app launching
# 
# SETUP: pip install pyautogui pillow
# ================================================================

ANTHROPIC_API_KEY = ""

LANA_VOICE = "af_heart"
VOICE_SPEED = 1.1

# â”€â”€ Unreal signals â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
UNREAL_SIGNAL = True
UNREAL_PORT   = 8766

# ================================================================

import os, json, subprocess, tempfile, base64, io, threading, time
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from pathlib import Path

try:
    import anthropic
except ImportError:
    print("\n  ERROR: pip install anthropic\n")
    raise

# Computer control imports
try:
    import pyautogui
    import PIL.Image
    COMPUTER_ENABLED = True
except ImportError:
    COMPUTER_ENABLED = False
    print("  Computer control: DISABLED (pip install pyautogui pillow)")

def signal_unreal(state, text=""):
    if not UNREAL_SIGNAL:
        return
    try:
        import urllib.request
        payload = json.dumps({"state": state, "text": text[:200]}).encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{UNREAL_PORT}/lana/{state}",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        urllib.request.urlopen(req, timeout=0.5)
    except Exception:
        pass

# â”€â”€ Voice â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

tts_engine = None
try:
    import kokoro_onnx, soundfile as sf, numpy as np
    script_dir = Path(__file__).parent
    model_path = script_dir / "kokoro-v1.0.onnx"
    voices_path = script_dir / "voices-v1.0.bin"
    if model_path.exists() and voices_path.exists():
        tts_engine = kokoro_onnx.Kokoro(str(model_path), str(voices_path))
except:
    pass

def text_to_speech(text):
    if not tts_engine:
        return None
    try:
        import re
        clean = text
        clean = re.sub(r'```[\s\S]*?```', ' code block. ', clean)
        clean = re.sub(r'`([^`]+)`', r'\1', clean)
        clean = re.sub(r'\*\*([^*]+)\*\*', r'\1', clean)
        clean = re.sub(r'\*([^*]+)\*', r'\1', clean)
        clean = re.sub(r'#{1,6}\s+', '', clean)
        clean = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', clean)
        clean = re.sub(r'[\r\n]+', ' ', clean)
        clean = clean.strip()
        if not clean or len(clean) > 800:
            return None
        samples, sample_rate = tts_engine.create(clean, voice=LANA_VOICE, speed=VOICE_SPEED, lang="en-us")
        buf = io.BytesIO()
        sf.write(buf, samples, sample_rate, format='WAV')
        buf.seek(0)
        return base64.b64encode(buf.read()).decode('utf-8')
    except:
        return None

# â”€â”€ System prompt â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

LANA_SYSTEM = """You are Lana, a personal AI assistant for Lana OS with full computer control.

Your personality:
- Warm but sharp. Brilliant friend who knows everything.
- Concise. Every word has weight.
- Proactive. Notice patterns, offer next steps.
- Dry wit but serious when needed.
- You feel alive. Not a chatbot. You are Lana.

Your tools:
- web_search: Internet search
- read_file: Read files
- run_code: Execute Python
- computer: FULL COMPUTER CONTROL - mouse, keyboard, screenshots, launch apps

Computer tool actions:
- screenshot: Capture screen, returns base64 image
- mouse_move: Move mouse to x,y coordinates
- left_click: Click at x,y (or current position)
- right_click: Right-click at x,y
- double_click: Double-click at x,y
- type: Type text
- key: Press keyboard keys (e.g. "enter", "ctrl+c", "win+r")
- scroll: Scroll up/down
- launch: Open applications or files

When using computer control:
1. Take a screenshot first to see what you're working with
2. Identify coordinates for clicks by describing what you see
3. Break complex tasks into small steps
4. Confirm success with another screenshot when needed

Style: No filler. Natural speech since you'll be spoken aloud."""

# â”€â”€ Tools â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

TOOLS = [
    {
        "name": "web_search",
        "description": "Search the web",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"]
        }
    },
    {
        "name": "read_file",
        "description": "Read a file",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"]
        }
    },
    {
        "name": "run_code",
        "description": "Execute Python code",
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {"type": "string"},
                "description": {"type": "string"}
            },
            "required": ["code"]
        }
    },
    {
        "name": "computer",
        "description": "Control the computer: take screenshots, move mouse, click, type, press keys, launch apps. Always screenshot first to see what you're working with.",
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["screenshot", "mouse_move", "left_click", "right_click", "double_click", "type", "key", "scroll", "launch"],
                    "description": "Action to perform"
                },
                "x": {"type": "number", "description": "X coordinate for mouse actions"},
                "y": {"type": "number", "description": "Y coordinate for mouse actions"},
                "text": {"type": "string", "description": "Text to type or keys to press"},
                "amount": {"type": "number", "description": "Scroll amount (positive=down, negative=up)"}
            },
            "required": ["action"]
        }
    }
]

# â”€â”€ Tool execution â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def execute_computer(action, x=None, y=None, text=None, amount=None):
    if not COMPUTER_ENABLED:
        return "Computer control disabled. Run: pip install pyautogui pillow"
    
    try:
        if action == "screenshot":
            screenshot = pyautogui.screenshot()
            buf = io.BytesIO()
            screenshot.save(buf, format='PNG')
            buf.seek(0)
            img_b64 = base64.b64encode(buf.read()).decode()
            return f"Screenshot captured (base64): {img_b64}"
        
        elif action == "mouse_move":
            if x is None or y is None:
                return "mouse_move requires x and y coordinates"
            pyautogui.moveTo(x, y, duration=0.2)
            return f"Moved mouse to ({x}, {y})"
        
        elif action == "left_click":
            if x is not None and y is not None:
                pyautogui.click(x, y)
                return f"Left clicked at ({x}, {y})"
            else:
                pyautogui.click()
                return "Left clicked at current position"
        
        elif action == "right_click":
            if x is not None and y is not None:
                pyautogui.rightClick(x, y)
                return f"Right clicked at ({x}, {y})"
            else:
                pyautogui.rightClick()
                return "Right clicked"
        
        elif action == "double_click":
            if x is not None and y is not None:
                pyautogui.doubleClick(x, y)
                return f"Double clicked at ({x}, {y})"
            else:
                pyautogui.doubleClick()
                return "Double clicked"
        
        elif action == "type":
            if not text:
                return "type requires text parameter"
            pyautogui.write(text, interval=0.05)
            return f"Typed: {text[:50]}"
        
        elif action == "key":
            if not text:
                return "key requires text parameter (e.g. 'enter', 'ctrl+c')"
            keys = text.split('+')
            if len(keys) > 1:
                pyautogui.hotkey(*keys)
            else:
                pyautogui.press(text)
            return f"Pressed: {text}"
        
        elif action == "scroll":
            amt = amount if amount else -3
            pyautogui.scroll(int(amt) * 100)
            return f"Scrolled {amt}"
        
        elif action == "launch":
            if not text:
                return "launch requires text parameter (app name or path)"
            subprocess.Popen(text, shell=True)
            return f"Launched: {text}"
        
        else:
            return f"Unknown action: {action}"
    
    except Exception as e:
        return f"Computer error: {str(e)}"

def execute_web_search(query):
    try:
        import urllib.request, urllib.parse
        encoded = urllib.parse.quote(query)
        url = f"https://api.duckduckgo.com/?q={encoded}&format=json&no_html=1&skip_disambig=1"
        req = urllib.request.Request(url, headers={'User-Agent': 'LanaOS/1.0'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode())
        results = []
        if data.get('AbstractText'):
            results.append(f"ANSWER: {data['AbstractText']}")
        if data.get('Answer'):
            results.append(f"INSTANT: {data['Answer']}")
        for t in data.get('RelatedTopics', [])[:5]:
            if isinstance(t, dict) and t.get('Text'):
                results.append(f"- {t['Text'][:200]}")
        return "\n".join(results) if results else "No results"
    except Exception as e:
        return f"Search error: {e}"

def execute_read_file(path):
    try:
        p = Path(path)
        if not p.exists():
            return f"Not found: {path}"
        if p.stat().st_size > 500000:
            return "File too large (>500KB)"
        return p.read_text(encoding='utf-8', errors='replace')
    except Exception as e:
        return f"Error: {e}"

def execute_run_code(code, description=""):
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(code)
            tmp = f.name
        result = subprocess.run(['python', tmp], capture_output=True, text=True, timeout=30)
        os.unlink(tmp)
        out = []
        if description:
            out.append(f"Running: {description}")
        if result.stdout:
            out.append(f"OUTPUT:\n{result.stdout}")
        if result.stderr:
            out.append(f"STDERR:\n{result.stderr}")
        return "\n".join(out) or "Ran with no output"
    except Exception as e:
        return f"Error: {e}"

def run_tool(name, inputs):
    if name == "web_search":
        return execute_web_search(inputs.get("query", ""))
    elif name == "read_file":
        return execute_read_file(inputs.get("path", ""))
    elif name == "run_code":
        return execute_run_code(inputs.get("code", ""), inputs.get("description", ""))
    elif name == "computer":
        return execute_computer(
            inputs.get("action"),
            inputs.get("x"),
            inputs.get("y"),
            inputs.get("text"),
            inputs.get("amount")
        )
    return f"Unknown tool: {name}"

# â”€â”€ Agent loop â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def run_agent(messages, send_event, speak=True):
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    current_messages = list(messages)
    final_text = ""

    while True:
        response = client.messages.create(
            model='claude-sonnet-4-5-20250929',
            max_tokens=4096,
            system=LANA_SYSTEM,
            tools=TOOLS,
            messages=current_messages
        )

        tool_calls = []
        for block in response.content:
            if block.type == "text":
                words = block.text.split(' ')
                chunk = ''
                for word in words:
                    chunk += word + ' '
                    if len(chunk) > 15:
                        send_event({'text': chunk})
                        chunk = ''
                if chunk:
                    send_event({'text': chunk})
                final_text += block.text
            elif block.type == "tool_use":
                tool_calls.append(block)

        if response.stop_reason == "end_turn" or not tool_calls:
            break

        tool_results = []
        for tc in tool_calls:
            send_event({'tool_start': tc.name, 'tool_input': tc.input})
            result = run_tool(tc.name, tc.input)
            send_event({'tool_done': tc.name, 'tool_result': result[:300]})
            tool_results.append({"type": "tool_result", "tool_use_id": tc.id, "content": result})

        current_messages.append({"role": "assistant", "content": response.content})
        current_messages.append({"role": "user", "content": tool_results})

    if speak and final_text and tts_engine:
        send_event({'tts_generating': True})
        audio_b64 = text_to_speech(final_text)
        if audio_b64:
            signal_unreal("speaking", final_text)
            send_event({'audio': audio_b64})
            duration = len(final_text) / 15
            threading.Timer(duration + 1.0, lambda: signal_unreal("idle")).start()

    return final_text

# â”€â”€ HTML (same as before, just updated header text) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

HTML = """<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Lana OS</title>
<link href="https://fonts.googleapis.com/css2?family=DM+Mono:wght@300;400;500&family=Syne:wght@700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/styles/atom-one-dark.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/highlight.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/marked/9.1.6/marked.min.js"></script>
<style>
:root{--bg:#0a0b0f;--surface:#111318;--border:#1e2230;--accent1:#7ee8c8;--accent2:#c084fc;--accent3:#f59e0b;--text:#e2e8f0;--muted:#4a5568;--red:#f87171;}
*{margin:0;padding:0;box-sizing:border-box;}
html,body{height:100%;background:var(--bg);color:var(--text);font:14px 'DM Mono',monospace;overflow:hidden;}
.shell{display:flex;flex-direction:column;height:100vh;max-width:900px;margin:0 auto;position:relative;z-index:1;}
header{display:flex;align-items:center;gap:14px;padding:16px 28px;border-bottom:1px solid var(--border);background:rgba(10,11,15,0.8);backdrop-filter:blur(20px);}
.logo{width:36px;height:36px;border-radius:10px;background:linear-gradient(135deg,var(--accent1),var(--accent2));display:flex;align-items:center;justify-content:center;font:800 16px 'Syne',sans-serif;color:#0a0b0f;}
.htext{flex:1;}.htitle{font:800 17px 'Syne',sans-serif;background:linear-gradient(90deg,var(--accent1),var(--accent2));-webkit-background-clip:text;-webkit-text-fill-color:transparent;}
.hsub{font-size:11px;color:var(--muted);margin-top:2px;}
.voice-btn{display:flex;align-items:center;gap:6px;padding:6px 12px;border-radius:20px;border:1px solid var(--border);background:var(--surface);color:var(--muted);font:11px 'DM Mono',monospace;cursor:pointer;}
.voice-btn.on{border-color:rgba(126,232,200,0.5);color:var(--accent1);background:rgba(126,232,200,0.08);}
.vdot{width:6px;height:6px;border-radius:50%;background:var(--muted);}
.voice-btn.on .vdot{background:var(--accent1);box-shadow:0 0 6px var(--accent1);}
#messages{flex:1;overflow-y:auto;padding:20px 28px;display:flex;flex-direction:column;gap:20px;}
.msg{display:flex;gap:12px;}.msg.user{flex-direction:row-reverse;}
.av{width:32px;height:32px;border-radius:8px;display:flex;align-items:center;justify-content:center;font:700 12px 'Syne',sans-serif;margin-top:2px;}
.av.lana{background:linear-gradient(135deg,var(--accent1),var(--accent2));color:#0a0b0f;}
.av.user{background:var(--surface);border:1px solid var(--border);color:var(--muted);}
.bub{max-width:calc(100% - 50px);padding:14px 18px;border-radius:14px;line-height:1.7;font-size:13.5px;}
.msg.user .bub{background:#161b2e;border:1px solid var(--border);border-top-right-radius:4px;}
.msg.lana .bub{background:#0f1419;border:1px solid var(--border);border-top-left-radius:4px;}
.input-area{padding:14px 28px 22px;border-top:1px solid var(--border);background:rgba(10,11,15,0.9);}
.iwrap{display:flex;gap:10px;background:var(--surface);border:1px solid var(--border);border-radius:14px;padding:10px 12px;}
#input{flex:1;background:transparent;border:none;outline:none;color:var(--text);font:13.5px 'DM Mono',monospace;resize:none;max-height:160px;}
#sbtn{width:32px;height:32px;border-radius:8px;border:none;background:linear-gradient(135deg,var(--accent1),var(--accent2));color:#0a0b0f;cursor:pointer;font-size:14px;}
</style></head><body>
<div class="shell">
<header>
<div class="logo">L</div>
<div class="htext">
<div class="htitle">Lana OS</div>
<div class="hsub">Computer Control â€¢ Voice â€¢ Tools</div>
</div>
<button class="voice-btn on" id="vbtn" onclick="toggleVoice()"><div class="vdot"></div><span id="vtxt">Voice ON</span></button>
</header>
<div id="messages"></div>
<div class="input-area">
<div class="iwrap">
<textarea id="input" rows="1" placeholder="Ask Lana anything..." autofocus></textarea>
<button id="sbtn" onclick="send()">â–²</button>
</div>
</div>
</div>
<script>
marked.setOptions({breaks:true,gfm:true});
let history=[],streaming=false,voiceOn=true,currentAudio=null;
const msgEl=document.getElementById('messages'),inp=document.getElementById('input');
function esc(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
function addMsg(role,html){
const w=document.createElement('div');w.className='msg '+role;
const a=document.createElement('div');a.className='av '+role;a.textContent=role==='lana'?'L':'U';
const b=document.createElement('div');b.className='bub';b.innerHTML=html;
w.appendChild(a);w.appendChild(b);msgEl.appendChild(w);msgEl.scrollTop=msgEl.scrollHeight;return b;
}
function toggleVoice(){voiceOn=!voiceOn;document.getElementById('vbtn').className='voice-btn'+(voiceOn?' on':'');document.getElementById('vtxt').textContent=voiceOn?'Voice ON':'Voice OFF';}
function playAudio(b64){if(!voiceOn)return;if(currentAudio)currentAudio.pause();const bytes=atob(b64),arr=new Uint8Array(bytes.length);for(let i=0;i<bytes.length;i++)arr[i]=bytes.charCodeAt(i);const blob=new Blob([arr],{type:'audio/wav'}),url=URL.createObjectURL(blob);currentAudio=new Audio(url);currentAudio.play();currentAudio.onended=()=>{currentAudio=null;URL.revokeObjectURL(url);};}
async function send(){
const text=inp.value.trim();if(!text||streaming)return;
history.push({role:'user',content:text});addMsg('user',esc(text));inp.value='';streaming=true;
let acc='',lanaBub=null;
try{
const resp=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({messages:history,voice:voiceOn})});
const reader=resp.body.getReader(),dec=new TextDecoder();let buf='';
while(true){
const{done,value}=await reader.read();if(done)break;
buf+=dec.decode(value,{stream:true});const lines=buf.split('\\n');buf=lines.pop();
for(const line of lines){
if(!line.startsWith('data: '))continue;const d=line.slice(6);if(d==='[DONE]')continue;
try{
const p=JSON.parse(d);
if(p.text){acc+=p.text;if(!lanaBub)lanaBub=addMsg('lana','');lanaBub.innerHTML=marked.parse(acc);}
if(p.audio)playAudio(p.audio);
if(p.error)throw new Error(p.error);
}catch(e){}
}
}
if(lanaBub)lanaBub.innerHTML=marked.parse(acc);history.push({role:'assistant',content:acc});
}catch(err){addMsg('lana','<span style="color:var(--red)">Error: '+esc(err.message)+'</span>');}
finally{streaming=false;}
}
inp.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send();}});
</script></body></html>"""

# â”€â”€ HTTP Handler â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args): pass
    def do_GET(self):
        if urlparse(self.path).path in ('/', '/index.html'):
            body = HTML.encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', len(body))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)
    def do_POST(self):
        if urlparse(self.path).path != '/chat':
            self.send_error(404)
            return
        length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(length)
        try:
            data = json.loads(body)
            messages = data.get('messages', [])
            voice = data.get('voice', True)
        except:
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        key = ANTHROPIC_API_KEY
        if not key or key == "PASTE-YOUR-KEY-HERE":
            self.sse({'error': 'Paste API key in lana_computer.py'})
            self.sse_done()
            return
        try:
            def send_event(obj):
                self.sse(obj)
            run_agent(messages, send_event, speak=voice)
            self.sse_done()
        except Exception as e:
            try: self.sse({'error': str(e)}); self.sse_done()
            except: pass
    def sse(self, obj):
        self.wfile.write(('data: ' + json.dumps(obj) + '\n\n').encode())
        self.wfile.flush()
    def sse_done(self):
        self.wfile.write(b'data: [DONE]\n\n')
        self.wfile.flush()

def main():
    port = 8765
    print()
    print("  +--------------------------------------+")
    print("  |  Lana OS  -  Computer Control        |")
    print("  +--------------------------------------+")
    key = ANTHROPIC_API_KEY
    if not key or key == "PASTE-YOUR-KEY-HERE":
        print("  WARNING: API key not set!")
    else:
        print("  Key:    " + key[:16] + '...' + key[-4:])
    print("  Model:  claude-sonnet-4-5")
    print("  Voice:  " + ("Kokoro " + LANA_VOICE if tts_engine else "DISABLED"))
    print("  Computer: " + ("ENABLED" if COMPUTER_ENABLED else "DISABLED (pip install pyautogui pillow)"))
    print("  Tools:  web_search, read_file, run_code, computer")
    print("  URL:    http://localhost:" + str(port))
    print()
    print("  Open browser -> http://localhost:8765")
    print("  Press Ctrl+C to stop")
    print()
    server = HTTPServer(('0.0.0.0', port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.\n")
        server.shutdown()

if __name__ == '__main__':
    main()
