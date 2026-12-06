"""Command line interface.

    python -m inthistown web                 # start the local web app (recommended)
    python -m inthistown produce             # one random short
    python -m inthistown produce -n 3        # three different shorts
    python -m inthistown produce --idea "people can sell their memories"
    python -m inthistown produce --script my_story.txt
    python -m inthistown story               # only write + score a story (preview, nothing is rendered)
    python -m inthistown resume <id>         # continue a crashed / cancelled production
    python -m inthistown regen <id> 3 5      # new camera for shots 3 and 5 (only their frames re-render)
    python -m inthistown list                # history
    python -m inthistown voice-test          # compare narrator voices
    python -m inthistown setup               # download models / create assets
"""
from __future__ import annotations

import argparse
import json
import sys


def _progress(pid, step, frac, msg):
    print(f"\r[{pid}] {step:<10} {frac * 100:5.1f}%  {msg[:70]:<70}", end="", flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="inthistown", description="In This Town - YouTube Shorts generator")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("produce", help="generate finished shorts")
    p.add_argument("-n", "--count", type=int, default=1)
    p.add_argument("--idea", help="custom idea, e.g. 'everyone can see how long friendships last'")
    p.add_argument("--theme")
    p.add_argument("--script", help="text file: one sentence per line, first line starts with 'In this town'")
    s = sub.add_parser("story", help="write and score a story without rendering")
    s.add_argument("--idea")
    s.add_argument("--theme")
    r = sub.add_parser("resume")
    r.add_argument("pid")
    g = sub.add_parser("regen")
    g.add_argument("pid")
    g.add_argument("shots", nargs="+", type=int)
    sub.add_parser("list")
    w = sub.add_parser("web")
    w.add_argument("--port", type=int, default=8765)
    w.add_argument("--no-browser", action="store_true")
    sub.add_parser("voice-test")
    sub.add_parser("setup")
    a = ap.parse_args(argv)

    if a.cmd in (None, "web"):
        from .web.app import serve
        serve(port=getattr(a, "port", 8765), open_browser=not getattr(a, "no_browser", False))
    elif a.cmd == "produce":
        from .pipeline import produce
        script = open(a.script, encoding="utf-8").read() if a.script else None
        for i in range(a.count):
            res = produce(idea=a.idea, script=script, theme=a.theme, progress_cb=_progress)
            print()
            qa = res["qa"]
            print(f"done: {res['video']}  QA {'PASSED' if qa['passed'] else 'WARNINGS'} "
                  f"({len(qa['fails'])} fails)  title: {res['meta']['title']}")
    elif a.cmd == "story":
        from .story.generator import generate_story
        st = generate_story(idea=a.idea, theme=a.theme)
        print(json.dumps({"title": st["title"], "score": st["score"],
                          "text": [b["text"] for b in st["beats"]]}, indent=1, ensure_ascii=False))
    elif a.cmd == "resume":
        from .pipeline import Production
        res = Production(a.pid).run()
        print(res["video"])
    elif a.cmd == "regen":
        from .pipeline import Production
        P = Production(a.pid)
        P.regenerate_shots(a.shots, reason="user")
        res = P.run()
        print(res["video"])
    elif a.cmd == "list":
        from . import db
        for r in db.list_productions():
            print(f"{r['id']}  {r['status']:<20} {(r.get('meta') or {}).get('title', '')}")
    elif a.cmd == "voice-test":
        import runpy
        from .config import ROOT
        runpy.run_path(str(ROOT / "tools" / "voice_test.py"), run_name="__main__")
    elif a.cmd == "setup":
        from .setup_models import main as setup_main
        setup_main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
