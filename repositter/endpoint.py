"""Live endpoint: POST /classify, POST /quorum, POST /chat, GET /health.

Stdlib only. Route order: Portal Gemma when CORTENSOR_API_KEY is set, else
Groq. The response carries the typed report plus route, latency and token
usage so a judge can time it. No key is ever echoed.
"""
from __future__ import annotations
import json, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .benchmark import GroqClassifier, INSTRUCTIONS
from .portal import PortalGemmaClassifier, portal_key_present
from .quorum import quorum_classify
from .chat import chat_reply

def classify_item(item, repo_slug="unknown/unknown", portal=None, groq=None):
    started=time.time()
    if portal is not None or portal_key_present():
        clf=portal or PortalGemmaClassifier()
        result=clf.classify(instructions=INSTRUCTIONS,item=item,repo_slug=repo_slug)
        return {"ok":True,"route":"portal-gemma","model":"gemma4","seconds":round(time.time()-started,3),"completion_id":result.completion_id,"attempts":result.attempts,"report":result.report.model_dump()}
    outcome=(groq or GroqClassifier()).classify(item=item,repo_slug=repo_slug)
    return {"ok":True,"route":"groq","model":outcome.model,"seconds":round(time.time()-started,3),"prompt_tokens":outcome.prompt_tokens,"completion_tokens":outcome.completion_tokens,"attempts":outcome.attempts,"report":outcome.report.model_dump()}

def quorum_item(item, repo_slug="unknown/unknown"):
    result=quorum_classify(item,repo_slug)
    return {"ok":True,"route":"quorum",**result.public()}

def make_handler(classify_fn=classify_item, quorum_fn=quorum_item, chat_fn=chat_reply):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def _cors_origin(self):
            origin=self.headers.get("Origin","")
            allowed={"https://godson-droid.github.io"}
            if origin in allowed or origin.startswith(("http://127.0.0.1","http://localhost","https://127.0.0.1","https://localhost")):
                return origin
            return ""
        def _send(self,code,payload):
            raw=json.dumps(payload).encode(); self.send_response(code)
            self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(raw)))
            origin=self._cors_origin()
            if origin:
                self.send_header("Access-Control-Allow-Origin",origin)
                self.send_header("Access-Control-Allow-Methods","GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers","Content-Type")
                self.send_header("Access-Control-Allow-Private-Network","true")
                self.send_header("Vary","Origin")
            self.end_headers(); self.wfile.write(raw)
        def do_OPTIONS(self):
            self._send(204,{})
        def do_GET(self):
            if self.path=="/health": self._send(200,{"ok":True,"service":"repositter-classify","portal_key_present":portal_key_present(),"routes":["/classify","/quorum","/chat"]})
            else: self._send(404,{"ok":False,"error":"not found"})
        def do_POST(self):
            if self.path not in ("/classify","/quorum","/chat"): return self._send(404,{"ok":False,"error":"not found"})
            try:
                length=int(self.headers.get("Content-Length") or 0)
                payload=json.loads(self.rfile.read(length) or b"{}")
                if self.path=="/chat":
                    return self._send(200,chat_fn(str(payload.get("message","")),payload.get("history") or []))
                item={"number":int(payload.get("number",0)),"kind":payload.get("kind","issue"),"title":str(payload["title"]),"body_excerpt":str(payload.get("body",""))[:3000],"labels":[],"author":"","created_at":"","comments":0}
                fn=quorum_fn if self.path=="/quorum" else classify_fn
                self._send(200,fn(item,payload.get("repo","unknown/unknown")))
            except Exception as exc:
                self._send(400,{"ok":False,"error":f"{type(exc).__name__}: {exc}"[:300]})
    return Handler

def serve(host="127.0.0.1",port=8765):
    ThreadingHTTPServer((host,port),make_handler()).serve_forever()
