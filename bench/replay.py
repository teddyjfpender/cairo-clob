"""Check the BookManager Sierra bundle and replay the six stateful workloads."""

import argparse
import hashlib
import json
import subprocess
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "target/release/clober_cairo_BookManager.contract_class.json"
REFERENCE = json.loads((HERE / "reference.json").read_bytes())


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def run(*args):
    return subprocess.check_output(args)


def normalize(row):
    # Retain ordered syscall arguments, results and charges. Absolute balances vary.
    positions = {
        "GetExecutionInfo": 2,
        "StorageWrite": 5,
        "StorageRead": 4,
        "EmitEvent": 4,
    }
    result = []
    for effect in row["effects"]:
        fields = list(effect)
        charge = int(fields[1]) - int(fields.pop(positions[fields[0]]))
        require(charge >= 0, "unexpected syscall refund")
        fields[1] = charge
        result.append(fields)
    return row["syscalls"], result


def check_effects(original, call, label):
    """Permit only repeated successful reads to disappear in read-only windows."""
    old_counts, old = normalize(original)
    new_counts, new = normalize(call)
    if old == new:
        require(old_counts == new_counts, label + " syscall counts")
        return 0
    require(
        original["status"] == call["status"] == "success", label + " failed effects"
    )
    seen = set()
    i = 0
    for effect in old:
        read = effect[0] == "StorageRead" and len(effect) == 6 and effect[4] == "0"
        if i < len(new) and effect == new[i]:
            i += 1
        else:
            require(read and tuple(effect) in seen, label + " changed effect")
        if read:
            seen.add(tuple(effect))
        else:
            seen.clear()
    require(i == len(new), label + " inserted effect")
    removed = len(old) - i
    expected = Counter(old_counts)
    expected["StorageRead"] -= removed
    require(expected == Counter(new_counts), label + " syscall counts")
    return removed


def trace_shape(original, selected):
    """Number complete effect tuples consistently across the two calls."""
    ids = {}

    def actions(call):
        result = []
        for effect in normalize(call)[1]:
            read = effect[0] == "StorageRead" and len(effect) == 6 and effect[4] == "0"
            index = ids.setdefault(json.dumps(effect, sort_keys=True), len(ids))
            result.append(("fetchRead " if read else "barrier ") + str(index))
        return "compact [] [" + ",".join(result) + "]"

    return actions(original) + " = " + actions(selected)


def replay(work, classes):
    shapes = set()
    for stage, path in classes.items():
        run("hc-oracle", "class-inputs", path, "-o", work / stage)
        run("hc-oracle", "class-casm", path, "-o", work / stage / "stock.json")

    print("workload    calls     baseline       source     selected")
    for name, expected in REFERENCE["workloads"].items():
        plan = json.loads((HERE / "scenarios" / f"{name}.json").read_bytes())
        plan["include_effects"] = True
        scenario = work / "scenario.json"
        scenario.write_text(json.dumps(plan))
        require(len(plan["calls"]) == expected["calls"], f"{name} count changed")
        totals = []
        base = []
        for stage, path in classes.items():
            d = work / stage
            calls = json.loads(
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
                base = calls
            removed = 0
            for i, (spec, original, call) in enumerate(
                zip(plan["calls"], base, calls, strict=True)
            ):
                label = f"{stage} {name}[{i}] {spec['name']}"
                require(call["name"] == spec["name"], label + " wrong entry")
                require(
                    call["status"] == spec.get("status", "success"), label + " status"
                )
                require(
                    [int(x) for x in call["values"]]
                    == [int(str(x), 0) for x in spec["expect"]],
                    label + " response",
                )
                require(
                    original["execution_context"] == call["execution_context"],
                    label + " context",
                )
                difference = check_effects(original, call, label)
                removed += difference
                if stage == "selected" and difference:
                    shapes.add(trace_shape(original, call))
                require(
                    call["gas_counter"] + call["gas_consumed"]
                    == spec.get("gas", 1 << 40),
                    label + " accounting",
                )
                if stage == "selected":
                    require(
                        call["gas_consumed"] <= original["gas_consumed"],
                        label + " regression",
                    )
            if stage != "baseline":
                require(removed == expected["removed_reads"], f"{name} {stage} reads")
            gas = sum(c["gas_consumed"] for c in calls)
            require(gas == expected[stage], f"{name} {stage} gas changed to {gas}")
            totals.append(gas)
        print(f"{name:10} {len(base):6}", *(f"{n:12}" for n in totals), flush=True)

    statements = {
        line.split(" : ", 1)[1].split(" := ", 1)[0]
        for line in (HERE / "ReadReuse.lean").read_text().splitlines()
        if line.startswith("theorem replay")
    }
    require(shapes == statements, "observed traces differ from Lean obligations")
    print(
        f"Matched {len(shapes)} trace shapes. Run lean bench/ReadReuse.lean to check proofs."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        with zipfile.ZipFile(HERE / "classes.zip") as z:
            z.extractall(work)
        classes = {
            "baseline": work / "baseline.contract_class.json",
            "source": SOURCE,
            "selected": work / "selected.contract_class.json",
        }
        for stage, path in classes.items():
            require(path.is_file(), f"Missing {path}. Run scarb --release build first.")
            require(
                hashlib.sha256(path.read_bytes()).hexdigest()
                == REFERENCE["sha256"][stage],
                f"{stage} class digest mismatch",
            )
        receipt = json.loads(
            run(
                "hc",
                "verify",
                work / "bundle",
                "--against",
                SOURCE,
                "--contract",
                "--class",
                classes["selected"],
                "--json",
            )
        )
        require(
            receipt["class"]["class_hash"] == REFERENCE["selected_class_hash"],
            "wrong class",
        )
        require(
            receipt["never_dearer"]["entries"] == list(range(67)),
            "incomplete entry coverage",
        )
        print("Verified the Sierra pass on 67 entry points.", flush=True)
        if not args.verify_only:
            replay(work, classes)


if __name__ == "__main__":
    main()
