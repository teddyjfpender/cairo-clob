"""Append a snapshot for a trusted CLOB commit after replaying its archived workloads."""

import argparse
import hashlib
import io
import json
import subprocess
import tarfile
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

from replay import HERE, check_effects, require, run


def sha(data):
    return hashlib.sha256(data).hexdigest()


def metrics(rows, refs):
    gas = sorted(x["gas_consumed"] for x in rows)
    base = sum(x["gas_consumed"] for x in refs)

    def counts(field):
        counts = Counter()
        for x in rows:
            counts.update(x[field])
        return dict(sorted(counts.items()))

    delta = [
        x["gas_consumed"] - y["gas_consumed"] for x, y in zip(rows, refs, strict=True)
    ]
    return {
        "calls": len(rows),
        "panics": sum(x["status"] == "panic" for x in rows),
        "gas": sum(gas),
        "gas_saved": base - sum(gas),
        "saved_pct": round(100 * (base - sum(gas)) / base, 6) if base else None,
        "gas_min": min(gas),
        "gas_median_low": gas[(len(gas) - 1) // 2],
        "gas_p95": gas[(95 * len(gas) - 1) // 100],
        "gas_max": max(gas),
        "cheaper": sum(d < 0 for d in delta),
        "tied": delta.count(0),
        "dearer": sum(d > 0 for d in delta),
        "worst_increase": max(0, max(delta)),
        "steps": sum(x["steps"] for x in rows),
        "memory_holes": sum(x["memory_holes"] for x in rows),
        "syscalls": counts("syscalls"),
        "builtins": counts("builtins"),
    }


def snapshot(root, commit, stamp):
    bench = root / "bench"
    ref = json.loads((bench / "reference.json").read_bytes())
    with zipfile.ZipFile(bench / "classes.zip") as bundle:
        bundle.extractall(root)
    paths = {
        "baseline": root / "baseline.contract_class.json",
        "source": root / "target/release/clober_cairo_BookManager.contract_class.json",
        "selected": root / "selected.contract_class.json",
    }
    cases = {
        n: (bench / "scenarios" / (n + ".json")).read_bytes()
        for n in sorted(ref["workloads"])
    }
    result = {
        "committed_at": stamp,
        "scarb": run("scarb", "--version").decode().splitlines()[0],
        "workloads_sha256": sha(
            json.dumps({n: sha(v) for n, v in cases.items()}, sort_keys=True).encode()
        ),
        "stages": {},
    }
    base = {}
    for stage, path in paths.items():
        raw = path.read_bytes()
        require(sha(raw) == ref["sha256"][stage], "class digest changed")
        d = root / ("replay-" + stage)
        run("hc-oracle", "class-inputs", path, "-o", d)
        run("hc-oracle", "class-casm", path, "-o", d / "stock.json")
        data = {
            "sha256": sha(raw),
            "class_hash": run("hc-oracle", "class-hash", path).decode().strip(),
            "bytes": len(raw),
            "sierra_felts": len(json.loads(raw)["sierra_program"]),
            "stock_words": len(json.loads((d / "stock.json").read_bytes())["bytecode"]),
            "scenarios": {},
        }
        rows = []
        for name, case in cases.items():
            plan = json.loads(case)
            scenario = d / "scenario.json"
            scenario.write_text(json.dumps(dict(plan, include_effects=True)))
            obs = json.loads(
                run(
                    "o2-run",
                    "contract",
                    d / "input.sierra.json",
                    "--entry-costs",
                    d / "input.entries.json",
                    "--class",
                    path,
                    "--stock",
                    d / "stock.json",
                    "--scenario",
                    scenario,
                )
            )["calls"]
            if stage == "baseline":
                base[name] = obs
            for call, original, spec in zip(
                obs, base[name], plan["calls"], strict=True
            ):
                require(
                    call["name"] == spec["name"]
                    and call["status"] == spec.get("status", "success")
                    and list(map(int, call["values"]))
                    == [int(str(x), 0) for x in spec["expect"]],
                    "behavior changed",
                )
                require(
                    call["execution_context"] == original["execution_context"],
                    "context changed",
                )
                check_effects(original, call, name)
            stats = metrics(obs, base[name])
            expected = ref["workloads"][name]
            require(
                stats["gas"] == expected[stage] and stats["calls"] == expected["calls"],
                "measurements changed",
            )
            require(stage != "selected" or stats["dearer"] == 0, "regression")
            data["scenarios"][name] = stats
            rows.extend(obs)
        refs = [x for group in base.values() for x in group]
        data["total"] = metrics(rows, refs)
        data["entries"] = {
            k: metrics(
                [x for x in rows if x["name"] == k], [x for x in refs if x["name"] == k]
            )
            for k in sorted({x["name"] for x in rows})
        }
        result["stages"][stage] = data
        print(commit, stage, data["total"]["gas"], flush=True)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("commits", nargs="+")
    args = p.parse_args()
    path = HERE / "history.json"
    history = json.loads(path.read_bytes()) if path.exists() else {}
    for rev in args.commits:
        commit = (
            run("git", "rev-parse", "--verify", "--end-of-options", rev + "^{commit}")
            .decode()
            .strip()
        )
        stamp = run("git", "show", "-s", "--format=%cI", commit).decode().strip()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with tarfile.open(
                fileobj=io.BytesIO(run("git", "archive", commit))
            ) as archive:
                archive.extractall(root, filter="data")
            subprocess.run(["scarb", "--release", "build"], cwd=root, check=True)
            record = snapshot(root, commit, stamp)
        require(
            history.setdefault(commit, record) == record,
            "conflicting existing snapshot",
        )
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(history, indent=2) + "\n")
        tmp.replace(path)


if __name__ == "__main__":
    main()
