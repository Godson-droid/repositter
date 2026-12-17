#!/usr/bin/env python3
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from repositter.endpoint import serve
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--host",default="127.0.0.1"); p.add_argument("--port",type=int,default=8765); a=p.parse_args()
    print(f"RepoSitter classify endpoint http://{a.host}:{a.port}  POST /classify  GET /health",flush=True); serve(a.host,a.port)
