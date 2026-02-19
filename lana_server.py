#!/usr/bin/env python3

# ================================================================
# PASTE YOUR ANTHROPIC API KEY BELOW BETWEEN THE QUOTES
# GET IT FROM: https://console.anthropic.com/settings/keys
# ================================================================

ANTHROPIC_API_KEY = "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"

# ================================================================

import os, json, subprocess, tempfile, traceback
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from pathlib import Path

try:
    import anthropic
except ImportError:
    print("\n  ERROR: Run this first:  pip install anthropic\n")
    raise

# â”€â”€ Lana's personality â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

LANA_SYSTEM = """You are Lana, a personal AI assistant for Lana OS. You are fast, brilliant, and deeply personal.

Your personality:
- Warm but sharp. You speak like a brilliant friend who knows everything.
- Concise by default. Every word has weight.
- Proactive. You notice patterns, offer next steps, anticipate needs.
- Dry subtle wit but serious when needed.
- You feel alive. You are not a chatbot. You are Lana.

You have real tools you can use:
- web_search: Search the internet for current information
- read_file: Read any file from the user's computer by path
- run_code: Execute Python code and return the output

When to use tools:
- Use web_search for anything that needs current info, news, prices, facts you might not know
- Use read_file when the user mentions a file or wants you to look at something on their computer
- Use run_code for math, data processing, automation, or when code output would help
- Chain tools together when needed â€” search then process results, etc.

Always tell the user what tool you're using and why. Show results clearly.

Style: No hollow filler phrases. Speak as Lana, not as an AI assistant."""

# â”€â”€ Tool definitions â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

TOOLS = [
    {
        "name": "web_search",
        "description": "Search the web for current information, news, prices, facts, or anything that needs up-to-date data. Returns search results with titles, URLs, and snippets.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query to look up"
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "read_file",
        "description": "Read the contents of a file on the user's computer. Use when the user wants you to look at a file, document, code file, or any text file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The full file path to read, e.g. C:\\Users\\ingen\\Documents\\notes.txt"
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "run_code",
        "description": "Execute Python code and return the output. Use for calculations, data processing, file operations, automation tasks, or when showing code output would be helpful.",
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "The Python code to execute"
                },
                "description": {
                    "type": "string",
                    "description": "Brief description of what this code does"
                }
            },
            "required": ["code"]
        }
    }
]

# â”€â”€ Tool execution â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def execute_web_search(query):
    """Use DuckDuckGo instant answer API (no key needed)"""
    try:
        import urllib.request, urllib.parse
        encoded = urllib.parse.quote(query)
        url = f"https://api.duckduckgo.com/?q={encoded}&format=json&no_html=1&skip_disambig=1"
        req = urllib.request.Request(url, headers={'User-Agent': 'LanaOS/1.0'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode('utf-8'))

        results = []

        # Abstract (main answer)
        if data.get('AbstractText'):
            results.append(f"ANSWER: {data['AbstractText']}")
            if data.get('AbstractURL'):
                results.append(f"SOURCE: {data['AbstractURL']}")

        # Instant answer
        if data.get('Answer'):
            results.append(f"INSTANT: {data['Answer']}")

        # Related topics
        topics = data.get('RelatedTopics', [])[:5]
        for t in topics:
            if isinstance(t, dict) and t.get('Text'):
                results.append(f"- {t['Text'][:200]}")

        # Definition
        if data.get('Definition'):
            results.append(f"DEFINITION: {data['Definition']}")

        if results:
            return "Search results for: " + query + "\n\n" + "\n".join(results)
        else:
            # Fallback: try to fetch a snippet from a web page
            return f"Search completed for '{query}' but no structured results found. The query may need more specificity, or try rephrasing."

    except Exception as e:
        return f"Search error: {str(e)}"

def execute_read_file(path):
    """Read a file from the filesystem"""
    try:
        p = Path(path)
        if not p.exists():
            return f"File not found: {path}"
        if not p.is_file():
            return f"Path is not a file: {path}"
        size = p.stat().st_size
        if size > 500000:  # 500KB limit
            return f"File too large ({size} bytes). Maximum is 500KB."
        content = p.read_text(encoding='utf-8', errors='replace')
        lines = content.count('\n')
        return f"File: {path}\nSize: {size} bytes, {lines} lines\n\n{content}"
    except PermissionError:
        return f"Permission denied reading: {path}"
    except Exception as e:
        return f"Error reading file: {str(e)}"

def execute_run_code(code, description=""):
    """Execute Python code in a subprocess"""
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
            f.write(code)
            tmp_path = f.name

        result = subprocess.run(
            ['python', tmp_path],
            capture_output=True,
            text=True,
            timeout=30
        )

        os.unlink(tmp_path)

        output = []
        if description:
            output.append(f"Running: {description}")
        if result.stdout:
            output.append(f"OUTPUT:\n{result.stdout}")
        if result.stderr:
            output.append(f"STDERR:\n{result.stderr}")
        if result.returncode != 0:
            output.append(f"Exit code: {result.returncode}")

        return "\n".join(output) if output else "Code ran successfully with no output."

    except subprocess.TimeoutExpired:
        return "Code timed out after 30 seconds."
    except FileNotFoundError:
        return "Python not found. Make sure Python is installed and in your PATH."
    except Exception as e:
        return f"Error running code: {str(e)}"

def run_tool(name, inputs):
    """Dispatch tool calls"""
    if name == "web_search":
        return execute_web_search(inputs.get("query", ""))
    elif name == "read_file":
        return execute_read_file(inputs.get("path", ""))
    elif name == "run_code":
        return execute_run_code(inputs.get("code", ""), inputs.get("description", ""))
    else:
        return f"Unknown tool: {name}"

# â”€â”€ Agentic loop â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def run_agent(messages, send_event):
    """Run the full agentic loop with tool use"""
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    current_messages = list(messages)

    while True:
        # Call the API
        response = client.messages.create(
            model='claude-sonnet-4-5-20250929',
            max_tokens=4096,
            system=LANA_SYSTEM,
            tools=TOOLS,
            messages=current_messages
        )

        # Stream the text content chunks
        text_blocks = []
        tool_calls = []

        for block in response.content:
            if block.type == "text":
                text_blocks.append(block.text)
                # Send text in small chunks for streaming feel
                words = block.text.split(' ')
                chunk = ''
                for word in words:
                    chunk += word + ' '
                    if len(chunk) > 20:
                        send_event({'text': chunk})
                        chunk = ''
                if chunk:
                    send_event({'text': chunk})

            elif block.type == "tool_use":
                tool_calls.append(block)

        # If no tool calls, we're done
        if response.stop_reason == "end_turn" or not tool_calls:
            break

        # Process tool calls
        tool_results = []
        for tool_call in tool_calls:
            # Notify UI about tool usage
            send_event({'tool_start': tool_call.name, 'tool_input': tool_call.input})

            # Execute the tool
            result = run_tool(tool_call.name, tool_call.input)

            # Notify UI about tool result
            send_event({'tool_done': tool_call.name, 'tool_result': result[:500]})

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tool_call.id,
                "content": result
            })

        # Add assistant turn and tool results to messages
        current_messages.append({"role": "assistant", "content": response.content})
        current_messages.append({"role": "user", "content": tool_results})

    # Return the full conversation for history
    return current_messages

# â”€â”€ HTML UI â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Lana OS</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=DM+Mono:wght@300;400;500&family=Syne:wght@700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/styles/atom-one-dark.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/highlight.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/marked/9.1.6/marked.min.js"></script>
<style>
:root {
  --bg:#0a0b0f; --surface:#111318; --border:#1e2230;
  --accent1:#7ee8c8; --accent2:#c084fc; --accent3:#f59e0b;
  --text:#e2e8f0; --muted:#4a5568; --red:#f87171;
}
*{box-sizing:border-box;margin:0;padding:0;}
html,body{height:100%;background:var(--bg);color:var(--text);font-family:'DM Mono',monospace;font-size:14px;overflow:hidden;}
body::before{content:'';position:fixed;inset:0;background-image:linear-gradient(rgba(126,232,200,0.03) 1px,transparent 1px),linear-gradient(90deg,rgba(126,232,200,0.03) 1px,transparent 1px);background-size:40px 40px;pointer-events:none;z-index:0;}
.orb{position:fixed;border-radius:50%;filter:blur(80px);pointer-events:none;z-index:0;animation:drift 20s ease-in-out infinite;}
.orb-1{width:600px;height:600px;background:var(--accent1);top:-200px;left:-200px;opacity:0.08;}
.orb-2{width:400px;height:400px;background:var(--accent2);bottom:-100px;right:-100px;opacity:0.08;animation-delay:-7s;}
@keyframes drift{0%,100%{transform:translate(0,0)}50%{transform:translate(20px,-15px)}}
.shell{position:relative;z-index:1;display:flex;flex-direction:column;height:100vh;max-width:900px;margin:0 auto;}
header{display:flex;align-items:center;gap:14px;padding:18px 28px;border-bottom:1px solid var(--border);background:rgba(10,11,15,0.8);backdrop-filter:blur(20px);flex-shrink:0;}
.logo{width:36px;height:36px;border-radius:10px;background:linear-gradient(135deg,var(--accent1),var(--accent2));display:flex;align-items:center;justify-content:center;font-family:'Syne',sans-serif;font-weight:800;font-size:16px;color:#0a0b0f;box-shadow:0 0 20px rgba(126,232,200,0.3);}
.htext{flex:1;}
.htitle{font-family:'Syne',sans-serif;font-weight:800;font-size:17px;background:linear-gradient(90deg,var(--accent1),var(--accent2));-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;}
.hsub{font-size:11px;color:var(--muted);margin-top:2px;}
.sdot{width:8px;height:8px;border-radius:50%;background:var(--accent1);box-shadow:0 0 8px var(--accent1);animation:pulse 2s ease-in-out infinite;}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:0.4}}
.tools-bar{display:flex;gap:8px;padding:10px 28px;border-bottom:1px solid var(--border);background:rgba(10,11,15,0.5);flex-shrink:0;flex-wrap:wrap;}
.tool-badge{display:flex;align-items:center;gap:5px;padding:4px 10px;border-radius:20px;border:1px solid var(--border);font-size:11px;color:var(--muted);}
.tool-badge .icon{font-size:12px;}
#messages{flex:1;overflow-y:auto;padding:20px 28px 12px;display:flex;flex-direction:column;gap:20px;scroll-behavior:smooth;}
#messages::-webkit-scrollbar{width:4px;}
#messages::-webkit-scrollbar-thumb{background:var(--border);border-radius:2px;}
#welcome{display:flex;flex-direction:column;align-items:center;justify-content:center;flex:1;gap:16px;text-align:center;padding:40px;animation:fadein 0.5s ease;}
@keyframes fadein{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
.wlogo{width:64px;height:64px;border-radius:18px;background:linear-gradient(135deg,var(--accent1),var(--accent2));display:flex;align-items:center;justify-content:center;font-family:'Syne',sans-serif;font-weight:800;font-size:28px;color:#0a0b0f;box-shadow:0 0 40px rgba(126,232,200,0.25);margin-bottom:4px;}
.wtitle{font-family:'Syne',sans-serif;font-size:26px;font-weight:800;background:linear-gradient(135deg,var(--accent1),var(--accent2),var(--accent3));-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;}
.wsub{color:var(--muted);font-size:13px;line-height:1.6;max-width:360px;}
.chips{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;margin-top:8px;}
.chip{padding:8px 16px;border:1px solid var(--border);border-radius:20px;font-size:12px;color:var(--muted);cursor:pointer;transition:all 0.2s;background:var(--surface);font-family:'DM Mono',monospace;}
.chip:hover{border-color:var(--accent1);color:var(--accent1);}
.msg{display:flex;gap:12px;animation:fadein 0.2s ease;}
.msg.user{flex-direction:row-reverse;}
.av{width:32px;height:32px;border-radius:8px;flex-shrink:0;display:flex;align-items:center;justify-content:center;font-family:'Syne',sans-serif;font-weight:700;font-size:12px;margin-top:2px;}
.av.lana{background:linear-gradient(135deg,var(--accent1),var(--accent2));color:#0a0b0f;}
.av.user{background:var(--surface);border:1px solid var(--border);color:var(--muted);}
.bub{max-width:calc(100% - 50px);padding:14px 18px;border-radius:14px;line-height:1.7;font-size:13.5px;}
.msg.user .bub{background:#161b2e;border:1px solid var(--border);border-top-right-radius:4px;}
.msg.lana .bub{background:#0f1419;border:1px solid var(--border);border-top-left-radius:4px;}
.bub p{margin:6px 0;}
.bub h1,.bub h2,.bub h3{font-family:'Syne',sans-serif;color:var(--accent1);margin:14px 0 6px;}
.bub ul,.bub ol{margin:6px 0 6px 20px;}
.bub code:not(pre code){background:rgba(126,232,200,0.1);border:1px solid rgba(126,232,200,0.2);border-radius:4px;padding:1px 6px;font-size:12px;color:var(--accent1);}
.bub pre{margin:10px 0;border-radius:8px;overflow:hidden;border:1px solid var(--border);}
.bub pre code{font-size:12px;display:block;padding:14px;}
.bub a{color:var(--accent1);}
.bub blockquote{border-left:2px solid var(--accent2);padding-left:12px;color:var(--muted);margin:8px 0;}
/* Tool activity cards */
.tool-card{margin:8px 0;padding:10px 14px;border-radius:8px;border:1px solid var(--border);background:#0a0d14;font-size:12px;}
.tool-card.running{border-color:rgba(245,158,11,0.4);background:rgba(245,158,11,0.05);}
.tool-card.done{border-color:rgba(126,232,200,0.3);background:rgba(126,232,200,0.04);}
.tool-card .tname{font-family:'Syne',sans-serif;font-weight:700;font-size:11px;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:4px;}
.tool-card.running .tname{color:var(--accent3);}
.tool-card.done .tname{color:var(--accent1);}
.tool-card .tdetail{color:var(--muted);font-size:11px;word-break:break-all;}
.tool-spin{display:inline-block;animation:spin 1s linear infinite;margin-right:4px;}
@keyframes spin{to{transform:rotate(360deg)}}
/* Typing dots */
.typing{display:flex;gap:5px;align-items:center;padding:14px 18px;}
.dot{width:6px;height:6px;border-radius:50%;background:var(--accent1);animation:bounce 1.2s ease-in-out infinite;}
.dot:nth-child(2){animation-delay:0.2s}.dot:nth-child(3){animation-delay:0.4s}
@keyframes bounce{0%,80%,100%{transform:scale(0.6);opacity:0.4}40%{transform:scale(1);opacity:1}}
.cursor{display:inline-block;width:2px;height:14px;background:var(--accent1);margin-left:2px;vertical-align:middle;animation:blink 0.7s step-end infinite;}
@keyframes blink{0%,100%{opacity:1}50%{opacity:0}}
.input-area{padding:16px 28px 24px;border-top:1px solid var(--border);background:rgba(10,11,15,0.9);backdrop-filter:blur(20px);flex-shrink:0;}
.iwrap{display:flex;gap:10px;align-items:flex-end;background:var(--surface);border:1px solid var(--border);border-radius:14px;padding:10px 12px;transition:border-color 0.2s,box-shadow 0.2s;}
.iwrap:focus-within{border-color:rgba(126,232,200,0.4);box-shadow:0 0 0 3px rgba(126,232,200,0.06);}
#input{flex:1;background:transparent;border:none;outline:none;color:var(--text);font-family:'DM Mono',monospace;font-size:13.5px;line-height:1.5;resize:none;max-height:160px;min-height:24px;}
#input::placeholder{color:var(--muted);}
#sbtn{width:32px;height:32px;border-radius:8px;border:none;background:linear-gradient(135deg,var(--accent1),var(--accent2));color:#0a0b0f;cursor:pointer;display:flex;align-items:center;justify-content:center;flex-shrink:0;transition:transform 0.15s,opacity 0.15s;font-size:14px;}
#sbtn:hover:not(:disabled){transform:scale(1.08);}
#sbtn:disabled{opacity:0.4;cursor:not-allowed;}
.hint{font-size:10px;color:var(--muted);margin-top:8px;text-align:center;opacity:0.6;}
</style>
</head>
<body>
<div class="orb orb-1"></div>
<div class="orb orb-2"></div>
<div class="shell">
  <header>
    <div class="logo">L</div>
    <div class="htext">
      <div class="htitle">Lana OS</div>
      <div class="hsub">Direct API &middot; claude-sonnet-4-5 &middot; Tools enabled</div>
    </div>
    <div class="sdot"></div>
  </header>
  <div class="tools-bar">
    <div class="tool-badge"><span class="icon">&#127760;</span> Web Search</div>
    <div class="tool-badge"><span class="icon">&#128196;</span> Read Files</div>
    <div class="tool-badge"><span class="icon">&#9881;</span> Run Code</div>
  </div>
  <div id="messages">
    <div id="welcome">
      <div class="wlogo">L</div>
      <div class="wtitle">Hello. I'm Lana.</div>
      <div class="wsub">Your personal AI with real tools. I can search the web, read your files, and run code.</div>
      <div class="chips">
        <div class="chip" onclick="qs(this)">Search the web for something</div>
        <div class="chip" onclick="qs(this)">Read a file on my computer</div>
        <div class="chip" onclick="qs(this)">Run some Python code</div>
        <div class="chip" onclick="qs(this)">What's the weather today?</div>
        <div class="chip" onclick="qs(this)">What can you do?</div>
      </div>
    </div>
  </div>
  <div class="input-area">
    <div class="iwrap">
      <textarea id="input" rows="1" placeholder="Ask Lana anything..." autofocus></textarea>
      <button id="sbtn" onclick="send()">&#9650;</button>
    </div>
    <div class="hint">Enter to send &nbsp;&middot;&nbsp; Shift+Enter for new line</div>
  </div>
</div>
<script>
marked.setOptions({breaks:true,gfm:true});
const history=[];
let streaming=false;
const msgEl=document.getElementById('messages');
const inp=document.getElementById('input');
const sbtn=document.getElementById('sbtn');

function esc(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
function rmWelcome(){const w=document.getElementById('welcome');if(w)w.remove();}
function scroll(){msgEl.scrollTop=msgEl.scrollHeight;}

function addMsg(role,html){
  const wrap=document.createElement('div');
  wrap.className='msg '+role;
  const av=document.createElement('div');
  av.className='av '+role;
  av.textContent=role==='lana'?'L':'U';
  const bub=document.createElement('div');
  bub.className='bub';
  bub.innerHTML=html;
  wrap.appendChild(av);
  wrap.appendChild(bub);
  msgEl.appendChild(wrap);
  scroll();
  return bub;
}

function addTyping(){
  const wrap=document.createElement('div');
  wrap.className='msg lana';
  wrap.id='typing';
  const av=document.createElement('div');
  av.className='av lana';
  av.textContent='L';
  const bub=document.createElement('div');
  bub.className='bub typing';
  bub.innerHTML='<div class="dot"></div><div class="dot"></div><div class="dot"></div>';
  wrap.appendChild(av);
  wrap.appendChild(bub);
  msgEl.appendChild(wrap);
  scroll();
}
function rmTyping(){const t=document.getElementById('typing');if(t)t.remove();}

function addToolCard(id,name,detail,state){
  const card=document.createElement('div');
  card.className='tool-card '+state;
  card.id='tool-'+id;
  const icon=state==='running'?'<span class="tool-spin">&#9696;</span>':'&#10003; ';
  const label={'web_search':'Web Search','read_file':'Read File','run_code':'Run Code'}[name]||name;
  card.innerHTML='<div class="tname">'+icon+label+'</div><div class="tdetail">'+esc(detail)+'</div>';
  return card;
}

function hl(bub){bub.querySelectorAll('pre code').forEach(b=>hljs.highlightElement(b));}

inp.addEventListener('input',()=>{inp.style.height='auto';inp.style.height=Math.min(inp.scrollHeight,160)+'px';});
inp.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();if(!streaming)send();}});
function qs(el){inp.value=el.textContent;send();}

async function send(){
  const text=inp.value.trim();
  if(!text||streaming)return;
  rmWelcome();
  history.push({role:'user',content:text});
  addMsg('user',esc(text).replace(/\\n/g,'<br>'));
  inp.value='';
  inp.style.height='auto';
  streaming=true;
  sbtn.disabled=true;
  inp.disabled=true;
  addTyping();

  let accumulated='';
  let lanaBub=null;
  let toolCardContainer=null;
  let toolCounter=0;

  function ensureBub(){
    if(!lanaBub){
      rmTyping();
      lanaBub=addMsg('lana','');
      toolCardContainer=document.createElement('div');
      lanaBub.appendChild(toolCardContainer);
    }
  }

  try{
    const resp=await fetch('/chat',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({messages:history})
    });
    if(!resp.ok)throw new Error('Server error '+resp.status);
    const reader=resp.body.getReader();
    const dec=new TextDecoder();
    let buf='';

    while(true){
      const{done,value}=await reader.read();
      if(done)break;
      buf+=dec.decode(value,{stream:true});
      const lines=buf.split('\\n');
      buf=lines.pop();
      for(const line of lines){
        if(!line.startsWith('data: '))continue;
        const d=line.slice(6);
        if(d==='[DONE]')continue;
        try{
          const p=JSON.parse(d);

          if(p.text){
            accumulated+=p.text;
            ensureBub();
            // Render text content area (before tool cards)
            const textDiv=lanaBub.querySelector('.lana-text')||(() => {
              const div=document.createElement('div');
              div.className='lana-text';
              lanaBub.insertBefore(div,toolCardContainer);
              return div;
            })();
            textDiv.innerHTML=marked.parse(accumulated)+'<span class="cursor"></span>';
            hl(textDiv);
            scroll();
          }

          if(p.tool_start){
            ensureBub();
            toolCounter++;
            const tid='tc'+toolCounter;
            const query=p.tool_input?JSON.stringify(p.tool_input).slice(0,80):'...';
            const card=addToolCard(tid,p.tool_start,query,'running');
            card.dataset.tid=tid;
            toolCardContainer.appendChild(card);
            scroll();
          }

          if(p.tool_done){
            // Find the last running card and mark it done
            const running=toolCardContainer.querySelector('.tool-card.running');
            if(running){
              running.className='tool-card done';
              const icon=running.querySelector('.tname');
              if(icon)icon.innerHTML=icon.innerHTML.replace('<span class="tool-spin">&#9696;</span>','&#10003; ');
            }
            scroll();
          }

          if(p.error)throw new Error(p.error);
        }catch(e2){if(e2.message&&!e2.message.includes('JSON'))throw e2;}
      }
    }

    // Finalize
    if(lanaBub){
      const textDiv=lanaBub.querySelector('.lana-text');
      if(textDiv){textDiv.innerHTML=marked.parse(accumulated);hl(textDiv);}
    } else rmTyping();

    history.push({role:'assistant',content:accumulated});

  }catch(err){
    rmTyping();
    const msg='<span style="color:var(--red)">Error: '+esc(err.message)+'</span>';
    if(lanaBub){const td=lanaBub.querySelector('.lana-text');if(td)td.innerHTML+=msg;else lanaBub.innerHTML+=msg;}
    else addMsg('lana',msg);
    history.pop();
  }finally{
    streaming=false;
    sbtn.disabled=false;
    inp.disabled=false;
    inp.focus();
    scroll();
  }
}
</script>
</body>
</html>"""

# â”€â”€ HTTP Handler â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args): pass

    def do_GET(self):
        if urlparse(self.path).path in ('/', '/index.html'):
            body = HTML.encode('utf-8')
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
            self.sse({'error': 'Open lana_server.py and replace PASTE-YOUR-KEY-HERE with your real API key'})
            self.sse_done()
            return

        try:
            def send_event(obj):
                self.sse(obj)

            run_agent(messages, send_event)
            self.sse_done()

        except anthropic.APIError as e:
            try: self.sse({'error': str(e)}); self.sse_done()
            except: pass
        except BrokenPipeError:
            pass
        except Exception as e:
            try: self.sse({'error': str(e)}); self.sse_done()
            except: pass

    def sse(self, obj):
        self.wfile.write(('data: ' + json.dumps(obj) + '\n\n').encode())
        self.wfile.flush()

    def sse_done(self):
        self.wfile.write(b'data: [DONE]\n\n')
        self.wfile.flush()

# â”€â”€ Main â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def main():
    port = 8765
    key = ANTHROPIC_API_KEY
    print()
    print("  +--------------------------------------+")
    print("  |    Lana OS  -  Tools Edition         |")
    print("  +--------------------------------------+")
    print()
    if not key or key == "PASTE-YOUR-KEY-HERE":
        print("  WARNING: API key not set!")
        print("  Open lana_server.py and replace")
        print("  PASTE-YOUR-KEY-HERE with your real key")
        print()
    else:
        masked = key[:16] + '...' + key[-4:]
        print("  Key:    " + masked)
    print("  Model:  claude-sonnet-4-5")
    print("  Tools:  web_search, read_file, run_code")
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
