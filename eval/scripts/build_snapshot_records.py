"""Build eval/snapshot/records.jsonl: newest extractor record per ID across rounds,
excluding IDs whose latest review verdict is still `revise`.

Reads only eval/snapshot/batch_*/ (never the live run folder).
Usage: python3 eval/scripts/build_snapshot_records.py eval/snapshot
"""
import json
import re
import sys
from pathlib import Path


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def round_of(path, prefix):
    return int(re.fullmatch(rf"{prefix}_r(\d+)\.jsonl", path.name).group(1))


def main(snap):
    snap = Path(snap)
    out, excluded, summary = [], [], []
    batches = sorted(snap.glob("batch_*"), key=lambda p: int(p.name.split("_")[1]))
    for bdir in batches:
        ids = bdir.joinpath("ids.txt").read_text().split()
        latest, latest_round = {}, {}
        for p in sorted(bdir.glob("extract_r*.jsonl"), key=lambda p: round_of(p, "extract")):
            r = round_of(p, "extract")
            for rec in read_jsonl(p):
                latest[rec["ID"]] = rec
                latest_round[rec["ID"]] = r
        verdict, verdict_round = {}, {}
        for p in sorted(bdir.glob("review_r*.jsonl"), key=lambda p: round_of(p, "review")):
            r = round_of(p, "review")
            for rev in read_jsonl(p):
                verdict[rev["ID"]] = rev["verdict"]
                verdict_round[rev["ID"]] = r
        missing = [i for i in ids if i not in latest]
        n_kept = 0
        for i in ids:
            if i not in latest:
                continue
            v = verdict.get(i)
            # review_r(k+1) judges extract_rk; a newer extract without its review is unreviewed
            unreviewed = verdict_round.get(i, 0) <= latest_round[i]
            if v == "revise" or v is None or unreviewed:
                excluded.append((bdir.name, i, v, latest_round[i], verdict_round.get(i)))
                continue
            rec = dict(latest[i])
            rec["_snapshot"] = {"batch": bdir.name, "extract_round": latest_round[i],
                                "review_round": verdict_round[i], "verdict": v}
            out.append(rec)
            n_kept += 1
        summary.append((bdir.name, len(ids), n_kept, missing))
    with open(snap / "records.jsonl", "w", encoding="utf-8") as f:
        for rec in out:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    for name, n_ids, n_kept, missing in summary:
        print(f"{name}: ids={n_ids} kept={n_kept} missing_from_extract={missing}")
    print(f"total kept={len(out)}")
    print("excluded (batch, ID, latest_verdict, extract_round, review_round):")
    for e in excluded:
        print("  ", e)
    if not excluded:
        print("   none")


if __name__ == "__main__":
    main(sys.argv[1])
