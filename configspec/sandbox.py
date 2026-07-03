"""Run generated `cfg` package in an isolated subprocess."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

_RUNNER = r'''
import json, sys, signal
try:
    import cfg
except BaseException as e:
    with open(sys.argv[2], "w") as f:
        f.write(json.dumps({"fatal": "import_error",
                            "detail": (type(e).__name__ + ": " + str(e))[:300]}) + "\n")
    sys.exit(0)
docs = json.load(open(sys.argv[1]))
out = open(sys.argv[2], "w")
def emit(o):
    out.write(json.dumps(o) + "\n"); out.flush()
class _T(Exception): pass
signal.signal(signal.SIGALRM, lambda *a: (_ for _ in ()).throw(_T()))
for i, d in enumerate(docs):
    signal.setitimer(signal.ITIMER_REAL, 0.5)
    try:
        r = cfg.process(d)
        emit({"i": i, "ok": isinstance(r, str), "out": r if isinstance(r, str) else None})
    except BaseException as e:
        emit({"i": i, "ok": False, "err": type(e).__name__})
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
out.close()
'''


def _preexec(cpu_seconds, mem_mb):
    def _set():
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))
            try:
                b = mem_mb * 1024 * 1024
                resource.setrlimit(resource.RLIMIT_AS, (b, b))
            except (ValueError, OSError):
                pass
        except Exception:
            pass
        try:
            os.setsid()
        except OSError:
            pass
    return _set


def materialize(files: dict, dest: str) -> None:
    for rel, src in files.items():
        p = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(src)


def run_documents(files: dict, documents: list, *,
                  total_timeout: float = 20.0, cpu_seconds: int = 10,
                  mem_mb: int = 512) -> dict:
    d = tempfile.mkdtemp(prefix="cfg_run_")
    try:
        materialize(files, d)
        doc_path = os.path.join(d, "_docs.json")
        res_path = os.path.join(d, "_out.jsonl")
        with open(doc_path, "w") as f:
            json.dump(documents, f)
        runner = os.path.join(d, "_runner.py")
        with open(runner, "w") as f:
            f.write(_RUNNER)
        env = {"PYTHONPATH": d, "PATH": os.environ.get("PATH", "")}
        proc = subprocess.Popen(
            [sys.executable, "-S", "-E", runner, doc_path, res_path],
            cwd=d, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            preexec_fn=_preexec(cpu_seconds, mem_mb),
        )
        timed_out = False
        fatal = None
        try:
            proc.communicate(timeout=total_timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(os.getpgid(proc.pid), 9)
            except (OSError, ProcessLookupError):
                proc.kill()
            proc.communicate()
        by_i = {}
        if os.path.isfile(res_path):
            with open(res_path) as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    o = json.loads(line)
                    if "fatal" in o:
                        fatal = o
                        break
                    by_i[o["i"]] = o
        outputs = []
        for i in range(len(documents)):
            r = by_i.get(i)
            outputs.append(r["out"] if (r and r.get("ok")) else None)
        return {"outputs": outputs, "fatal": fatal, "timed_out": timed_out}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def grade_groups(files: dict, hidden_groups: dict) -> dict:
    feats = list(hidden_groups.keys())
    flat, spans = [], {}
    for feat in feats:
        start = len(flat)
        flat.extend(p for p, _ in hidden_groups[feat])
        spans[feat] = (start, len(flat))
    res = run_documents(files, flat)
    outs = res["outputs"]
    passed = {}
    for feat in feats:
        s, e = spans[feat]
        exp = [x for _, x in hidden_groups[feat]]
        got = outs[s:e]
        passed[feat] = all(g == x for g, x in zip(got, exp))
    n = len(feats)
    return {
        "passed": passed,
        "n_groups": n,
        "n_passed": sum(passed.values()),
        "reward": (sum(passed.values()) / n) if n else 0.0,
        "fatal": res["fatal"],
        "timed_out": res["timed_out"],
    }
