#!/usr/bin/env python3
"""Run the RepoSitter hosted classify / quorum / chat service.

Local:  python3 scripts/classify_server.py --port 8765
Hosted: HOST and PORT come from the environment (Render injects PORT);
provider keys come from CORTENSOR_API_KEY, GEMINI_API_KEY and
GROQ_API_KEY environment variables only. With no key set the service
answers in clearly labelled demo mode. See render.yaml / Dockerfile.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from repositter.endpoint import serve  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=None,
                        help="bind host (default: $HOST or 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None,
                        help="bind port (default: $PORT or 8765)")
    args = parser.parse_args()
    serve(args.host, args.port)
