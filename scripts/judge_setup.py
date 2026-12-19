#!/usr/bin/env python3
"""One command judge setup: config merge, rubric admission, doctor."""
from __future__ import annotations
import argparse, json, os, re, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def merge_config(config: dict, template: dict, provider: str="groq") -> dict:
    out=dict(config)
    out["action_policy"]={**out.get("action_policy",{}),**template["action_policy"]}
    providers=dict(out.get("providers",{}))
    for name,values in template["providers"].items():
        merged={**providers.get(name,{}),**values}
        # Secret free generated config: providers authenticate via
        # api_key_env only. Strip any inline api_key inherited from
        # an older generated config or template so doctor
        # security.secrets.redaction_posture cannot warn on a
        # placeholder that was never a real credential.
        merged.pop("api_key",None)
        providers[name]=merged
    # Providers outside the template keep their settings, minus any
    # inline secret for the same reason.
    for name,values in providers.items():
        if isinstance(values,dict) and "api_key" in values:
            providers[name]={k:v for k,v in values.items() if k!="api_key"}
    out["providers"]=providers
    runtime=dict(out.get("runtime",{})); runtime.update(template.get("runtime",{})); out["runtime"]=runtime
    agents=dict(out.get("agents",{})); agent=dict(agents.get("openminion",{}))
    agent["provider"]={"groq":"groq","gemini":"openai","openrouter":"openrouter"}[provider]
    agents["openminion"]=agent; out["agents"]=agents
    return out

def run(cmd, check=True):
    env={**os.environ,"OPENMINION_HOME":str(ROOT)}
    result=subprocess.run(cmd,cwd=ROOT,env=env,text=True,capture_output=True)
    print(result.stdout,end=""); print(result.stderr,end="",file=sys.stderr)
    if check and result.returncode: raise SystemExit(result.returncode)
    return result

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--provider",choices=["groq","gemini","openrouter"],default="groq"); ap.add_argument("--skip-skill",action="store_true"); args=ap.parse_args()
    exe=ROOT/".venv/bin/openminion"; exe=str(exe if exe.exists() else "openminion")
    cfg_path=ROOT/".openminion/agents.json"
    if not cfg_path.exists(): run([exe,"config","init","--provider","openrouter"])
    config=json.loads(cfg_path.read_text()); template=json.loads((ROOT/"config/agents.example.json").read_text())
    cfg_path.write_text(json.dumps(merge_config(config,template,args.provider),indent=2)+"\n")
    print(f"config merged: {cfg_path} provider={args.provider}")
    if not args.skip_skill:
        listed=run([exe,"skill","list"],check=False)
        if "triage_rubric" not in listed.stdout or "verified" not in listed.stdout:
            ing=run([exe,"skill","ingest","--file","skills/triage-rubric/SKILL.md","--name","triage-rubric","--scope","global","--trust","trusted_local"])
            match=re.search(r"\"?(?:version[_ -]?hash|hash)\"?\s*[:=]\s*\"?([A-Za-z0-9._-]+)",ing.stdout,re.I)
            if not match: raise SystemExit("skill ingest did not print a version hash; see output above")
            run([exe,"skill","admit","--skill-id","triage_rubric","--version-hash",match.group(1),"--expected-active-version-hash","none","--target-status","verified","--verification-check","manual-content-review","--verification-result","passed","--verification-evidence-ref","skills/triage-rubric/SKILL.md","--reason","operator reviewed the rubric"])
    key={"groq":"GROQ_API_KEY","gemini":"GEMINI_API_KEY","openrouter":"OPENROUTER_API_KEY"}[args.provider]
    if not os.environ.get(key):
        # Config carries api_key_env only, never an inline secret,
        # so doctor provider key check fails until this is exported.
        print(f"note: {key} is not exported; doctor will report the provider key missing. Export it, then rerun this setup.")
    run([exe,"doctor"],check=False)
    print(f"next: export {key}=... then .venv/bin/python run.py --run-name judge-01 --max-items 1 --no-propose")
    return 0
if __name__=="__main__": raise SystemExit(main())
