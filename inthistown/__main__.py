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
    p.add_argument("--story", help="data/stories/<id>.json: produce exactly this developed story "
                                   "(a 'direction' field uses the V5 director script of that name)")
    p.add_argument("--pid", help="production folder name under output/ (default: timestamp)")
    s = sub.add_parser("story", help="write and score a story without rendering")
    s.add_argument("--idea")
    s.add_argument("--theme")
    r = sub.add_parser("resume")
    r.add_argument("pid")
    g = sub.add_parser("regen")
    g.add_argument("pid")
    g.add_argument("shots", nargs="+", type=int)
    sub.add_parser("list")
    i = sub.add_parser("ideas", help="run the idea pipeline (score, reject, top 3) without producing")
    i.add_argument("--idea")
    i.add_argument("--json", action="store_true")
    e = sub.add_parser("export-story", help="print a developed story as JSON (template for data/stories)")
    e.add_argument("sid")
    c = sub.add_parser("check-story", help="critic + 11-question preflight for a data/stories/*.json file")
    c.add_argument("path")
    w = sub.add_parser("web")
    w.add_argument("--port", type=int, default=8765)
    w.add_argument("--no-browser", action="store_true")
    sub.add_parser("voice-test")
    cw = sub.add_parser("check-world", help="In This World gates: dossier, pattern, generic, swap test, retention plan")
    cw.add_argument("path")
    rt = sub.add_parser("retention", help="retention learning DB (real YouTube statistics only)")
    rt.add_argument("action", choices=["add", "report"])
    rt.add_argument("file", nargs="?")
    sub.add_parser("setup")
    a = ap.parse_args(argv)

    if a.cmd in (None, "web"):
        from .web.app import serve
        serve(port=getattr(a, "port", 8765), open_browser=not getattr(a, "no_browser", False))
    elif a.cmd == "produce":
        from .pipeline import produce
        import json as _json
        script = open(a.script, encoding="utf-8").read() if a.script else None
        story = _json.load(open(a.story, encoding="utf-8")) if a.story else None
        for i in range(a.count):
            res = produce(idea=a.idea, script=script, theme=a.theme, progress_cb=_progress, story=story,
                          pid=a.pid if a.count == 1 else None)
            print()
            qa = res["qa"]
            print(f"done: {res['video']}  QA {'PASSED' if qa['passed'] else 'WARNINGS'} "
                  f"({len(qa['fails'])} fails)  title: {res['meta']['title']}")
    elif a.cmd == "story":
        from .story.generator import generate_story
        st = generate_story(idea=a.idea, theme=a.theme)
        print(json.dumps({"title": st["title"], "score": st["score"], "ideation": st.get("ideation"),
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
    elif a.cmd == "ideas":
        import random
        from . import db
        from .story import critic, ideas, generator as G
        from .story.stories import STORIES
        used = db.used_stories()
        rng = random.Random(0)
        res = ideas.ideate(STORIES, used, idea=a.idea, develop=lambda st: G._develop(st, rng),
                           critic_fn=lambda d: (G._normalize_cast(d), critic.critique(d, used))[1])
        rep = res["report"]
        if a.json:
            print(json.dumps(rep, indent=1, ensure_ascii=False))
        else:
            print(f"{rep['ideas_considered']} ideas (used: {sorted({u.get('kit') for u in used})})")
            for it in rep["ideas"]:
                print(f"  V4 {it['v4_total']:5.2f} {it['pattern'] or '-'} {'dev ' if it['developed'] else 'idea'} "
                      f"{it['id']:<20} {it['rule'][:56]:<56} {it['rejected'] or ''}")
            print("top 3:", json.dumps(rep["top3"], ensure_ascii=False))
            print("chosen:", rep.get("chosen"), "| best pitches to develop:", rep["best_pitches_to_develop"])
            if rep.get("preflight"):
                for q in rep["preflight"]["answers"]:
                    print(f"  [{'x' if q['yes'] else ' '}] {q['q']} ({q['kind']})")
    elif a.cmd == "export-story":
        from .story.stories import STORIES
        st = next(s for s in STORIES if s["id"] == a.sid)
        print(json.dumps({k: v for k, v in st.items() if k not in ("alts", "source_file")}, indent=1,
                         ensure_ascii=False))
    elif a.cmd == "check-story":
        import random
        from . import db
        from .story import critic, ideas, generator as G
        st = json.loads(open(a.path, encoding="utf-8").read())
        st.setdefault("alts", {})
        used = db.used_stories()
        card = dict(id=st["id"], story=st["id"], rule=st.get("rule", ""), categories=st.get("categories", []),
                    mechanics=st.get("mechanics", []), premise=st.get("logline", ""), tags=st.get("tags", []),
                    pattern=st.get("pattern"), generic_ok=st.get("generic_ok"))
        ok = True
        # V4 gates on the story itself: world simulation, anti-generic filter, exchangeability test
        sc0 = ideas.score_idea(card, used, ideas.load_trends(), st)
        print(f"V4: pattern {sc0['pattern'] or '-'} ({ideas.PATTERNS.get(sc0['pattern'], 'fehlt')}), "
              f"world effects {sc0['world_effects']}/{ideas.MIN_WORLD_EFFECTS}, "
              f"generic {sc0['generic'] or 'none'}, swap share {sc0['swap_share']}, V4 score {sc0['v4_total']}")
        rej = ideas.reject_reason(card, sc0, set())
        if sc0["world_effects"] < ideas.MIN_WORLD_EFFECTS:
            rej = rej or f"Weltsimulation fehlt: {sc0['world_effects']} < {ideas.MIN_WORLD_EFFECTS} Alltagsfolgen ('world')"
        if not st.get("swap_test"):
            rej = rej or "Austauschbarkeitstest nicht dokumentiert ('swap_test')"
        if rej:
            print("   - V4 FAILED:", rej)
            ok = False
        if st.get("retention"):          # V6: town retention windows (35-45 s, surprise 15-25 s)
            from .story import world_engine as WE
            rc = WE.retention_check(st, fmt=st.get("format", "town"))
            for mo in rc["moments"]:
                print(f"  [{'x' if mo['ok'] else ' '}] {mo['kind']:<18} {mo['t']} s (limit {mo['limit']}"
                      f"{', from ' + str(mo['earliest']) if mo.get('earliest') else ''}) {mo.get('what', '')}")
            if not rc["ok"]:
                print("   - RETENTION FAILED:", rc["missing"] or f"max gap {rc['max_gap_s']} s")
                ok = False
        for d in G._develop(st, random.Random(0)):
            G._normalize_cast(d)
            cr = critic.critique(d, used)
            sc = ideas.score_idea(card, used, ideas.load_trends(), st, cr)
            pf = ideas.preflight(sc["scores"], cr)
            ok &= cr["passed"] and pf["passed"]
            print(f"{d['variant']}: critic {cr['total']} passed={cr['passed']} est {cr['est_seconds']} s, "
                  f"idea score {sc['total']}, preflight {'passed' if pf['passed'] else 'FAILED'}")
            for x in cr["failed_criteria"] + cr["issues"]:
                print("   -", x)
            for r in cr["beats"]:
                if not r["ok"]:
                    print(f"   - beat {r['i'] + 1} \"{r['text']}\": {r['issues']}")
            for q in pf["answers"]:
                if not q["yes"]:
                    print("   - preflight no:", q["q"])
        raise SystemExit(0 if ok else 1)
    elif a.cmd == "list":
        from . import db
        for r in db.list_productions():
            print(f"{r['id']}  {r['status']:<20} {(r.get('meta') or {}).get('title', '')}")
    elif a.cmd == "voice-test":
        import runpy
        from .config import ROOT
        runpy.run_path(str(ROOT / "tools" / "voice_test.py"), run_name="__main__")
    elif a.cmd == "check-world":
        from . import db
        from .story import world_engine as WE
        st = json.loads(open(a.path, encoding="utf-8").read())
        res = WE.world_story_gates(st, db.used_stories())
        m = res["metrics"]
        print(f"World: pattern {st.get('pattern')} ({m['pattern']}), dossier {m['dossier']}/{len(WE.WORLD_QUESTIONS)}, "
              f"swap share {m['swap_share']}, generic {m['generic'] or 'none'}, ~{m['est_seconds']} s")
        for mo in m["retention"]["moments"]:
            print(f"  [{'x' if mo['ok'] else ' '}] {mo['kind']:<18} {mo['t']} s (limit {mo['limit']}) {mo.get('what', '')}")
        for p_ in res["problems"]:
            print("   - FAILED:", p_)
        print("passed" if res["passed"] else "FAILED")
        raise SystemExit(0 if res["passed"] else 1)
    elif a.cmd == "retention":
        from . import retention as R
        if a.action == "add":
            print("gespeichert:", R.add(a.file))
        else:
            print(R.report())
    elif a.cmd == "setup":
        from .setup_models import main as setup_main
        setup_main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
