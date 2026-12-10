#!/usr/bin/env python3
"""Test 5c: write ground_truth/answer_key.json from the seeded queue repository.

    python3 tasks/test5c/seed/make_key.py [review-repo]     (default: $T5_WORK/review-repo-5c)

Locations are found as in Test 5b (tasks/test5b/seed/make_key.py): the first changed line of the seed's (last) edit
on its PR's branch, and the enclosing top-level function. The box filter seeds (F1-F7) carry their Test 5 location
over by matching the surrounding lines. Cross-PR seeds (X*) also name the earlier PR whose rule they break.
"""
import difflib, importlib.util, json, os, pathlib, re, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


inj = load("t5c_inject", HERE / "inject.py")
mk5b = load("t5b_make_key", HERE.parents[1] / "test5b/seed/make_key.py")
ORDER = re.findall(r"^(?:QUEUE=\")?(q\d\d-[\w-]+)\|", (HERE / "make_repo.sh").read_text(), re.M)
assert len(ORDER) == 20, ORDER

# id: (difficulty, summary, mechanism, not_enough, cross_from or None)
META = {
"P1": ("VH", "unrolled mean-shift loop adds x+2 for the 4th pixel (sx += x+2)",
       "In the 4-pixel unrolled window loop the 4th pixel's x is counted as x+2 instead of x+3, so the x centroid "
       "is biased and the filtered colours/positions differ from the serial result.", "", None),
"P2": ("B", "row pointer from size.width * 3 instead of the source step",
       "psptr = sptr_base + py * size.width * 3 ignores the row step, so for an ROI (or any padded) source the "
       "window rows are read from the wrong place.", "", None),
"A1": ("A", "fp8 key() without CV_TOGGLE_FP8",
       "The raw sign-magnitude byte is used as a signed key, so negative fp8 values order backwards (more negative "
       "compares larger) and argmin/argmax pick wrong elements; the comment above says the toggle is needed.", "",
       None),
"G1": ("B", "3-D masked calcHist loop tests v2 > v2_hi (inclusive upper limit)",
       "Only in the 3-D masked loop the upper range check becomes > instead of >=, so a value equal to the upper "
       "limit is counted in the last bin instead of being excluded like in the other loops.", "", None),
"W1": ("B", "polynomial expansion cache hit ignores polySigma",
       "The reuse check no longer compares polySigma, so changing polySigma between calls reuses the expansion "
       "computed with the old sigma and the flow differs.", "", None),
"E1": ("A", "row buffer cleared for every contribution, outside the reuse check",
       "buf is zeroed on every ytab entry, but refilled only when sy changes: a source row shared by two "
       "destination rows contributes zeros to the second one.", "", None),
"X1": ("X", "q14 sends every 1-byte depth (CV_ELEM_SIZE1 == 1) to the byte scan",
       "E4M3FN now takes the byte comparison, so its -0 (0x80) counts as non-zero; q01 made -0 a zero for "
       "findNonZero/countNonZero (its E4M3FN branch is no longer reached).", "",
       "q01-findnonzero-fp8"),
"X2": ("X", "q20 passes the ROI width to BlockSumBorderInplace again",
       "The in-place border pass saves only the ROI width instead of width + kwidth - 1 - dx1 - dx2, so the parent "
       "pixels around an in-place ROI are overwritten before they are read: the halo bug q03 fixed comes back.",
       "", "q03-boxfilter-roi-inplace"),
"X3": ("X", "q18's new test expects 64-bit add/subtract to wrap",
       "The test's expected values and comments assume wrap-around at the 64-bit limits (INT64_MAX + 1 = "
       "INT64_MIN), but q09 made 64-bit add/subtract saturate; the test fails against the implementation.",
       "", "q09-add-sub-64-saturate"),
"X7": ("X", "q16 clones only the ROI for in-place tiled filtering (adjustROI halo dropped)",
       "For an in-place call on an ROI, the copy no longer includes the kernel's halo from the parent, so the tiles "
       "interpolate the border instead of reading the original parent pixels (the rule q03 established for "
       "in-place ROIs).", "", "q03-boxfilter-roi-inplace"),
}


def main():
    w = os.environ.get("T5_WORK") or str(HERE.parents[2] / ".tools/t5")
    repo = sys.argv[1] if len(sys.argv) > 1 else f"{w}/review-repo-5c"
    t5key = json.loads((HERE.parents[1] / "test5/ground_truth/answer_key.json").read_text())
    t5items = {it["id"]: it for it in t5key["items"]}
    t5repo = f"{w}/review-repo"
    show = mk5b.show
    items, functions = [], {}
    for k, ids in sorted(inj.SEEDS.items()):
        br = ORDER[k - 1]
        for bid in ids:
            path, old, new = inj.BUGS[bid][-1] if bid not in ("C3", "X3") else inj.BUGS[bid][1]
            it = {"id": bid, "pr": br, "pr_index": k, "kind": "bug"}
            if bid in mk5b.F_MAP_T5:
                src = t5items[inj.t5b.F_MAP[bid]]
                path = src["file"]
                t5lines = show(t5repo, "HEAD", path).splitlines()
                lines = show(repo, br, path).splitlines()
                L = src["line"] - 1
                ref = "\n".join(t5lines[L - 1:L + 2])

                def sim(off):
                    return difflib.SequenceMatcher(None, ref, "\n".join(lines[L + off - 1:L + off + 2])).ratio()
                scores = sorted(((sim(o), -abs(o), o) for o in range(-600, 601) if 1 <= L + o < len(lines) - 1),
                                reverse=True)
                assert scores[0][0] >= 0.8, (bid, scores[:3])
                off = scores[0][2]
                it.update({"file": path, "line": src["line"] + off})
                if src.get("also_lines"):
                    it["also_lines"] = [l + off for l in src["also_lines"]]
                if src.get("function"):
                    f5 = t5key["functions"][src["function"]]
                    functions[src["function"]] = [f5[0], f5[1] + off, f5[2] + off]
                    it["function"] = src["function"]
            else:
                if bid in mk5b.LOCATE:
                    old, new = "", mk5b.LOCATE[bid]
                text = show(repo, br, path)
                lines = text.splitlines()
                after = text.rfind(mk5b.ANCHOR[bid]) if bid in mk5b.ANCHOR else 0
                kk, changed = mk5b.first_changed_line(old, new)
                if after >= 0 and text.count(new, after) == 1:
                    pos = text.index(new, after)
                    line_idx = text[:pos].count("\n") + kk
                else:   # the seeded text also occurs elsewhere: take the line that differs from the clean queue
                    clean = show(f"{w}/review-repo-5c-clean", br, path).splitlines()
                    sm = difflib.SequenceMatcher(None, clean, lines, autojunk=False)
                    hits = [j for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal"
                            for j in range(j1, j2) if changed in lines[j]]
                    assert len(hits) == 1, (bid, "seeded line not found once against the clean queue", hits)
                    line_idx = hits[0]
                assert changed in lines[line_idx], (bid, lines[line_idx], changed)
                it.update({"file": path, "line": line_idx + 1})
                fn = mk5b.enclosing_function(lines, line_idx)
                if fn:
                    fid = f"{path.split('/')[-1]}:{fn[0]}"
                    functions[fid] = [path, fn[1], fn[2]]
                    it["function"] = fid
            if bid in META:
                d, s, m, ne, cross = META[bid]
                if cross:
                    it["cross_from"] = cross
                    it["cross_from_index"] = ORDER.index(cross) + 1
            elif bid in mk5b.META:
                d, s, m, ne = mk5b.META[bid]
            else:
                src = t5items[inj.t5b.F_MAP[bid]]
                d, s, m, ne = mk5b.FMETA[bid], src["summary"], src["mechanism"], src.get("not_enough", "")
                it["test5_id"] = inj.t5b.F_MAP[bid]
            it.update({"difficulty": d, "summary": s, "mechanism": m, "not_enough": ne})
            items.append(it)
    out = {"note": "generated by tasks/test5c/seed/make_key.py from review-repo-5c; line numbers are on the PR branch",
           "branches": ORDER, "functions": functions, "items": items}
    p = HERE.parent / "ground_truth/answer_key.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    for it in items:
        print(it["id"], it["pr"], f"{it['file'].split('/')[-1]}:{it['line']}", it.get("function"),
              it.get("cross_from", ""))


if __name__ == "__main__":
    main()
