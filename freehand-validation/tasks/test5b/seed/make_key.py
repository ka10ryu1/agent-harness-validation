#!/usr/bin/env python3
"""Test 5b: write ground_truth/answer_key.json from the review repository.

    python3 tasks/test5b/seed/make_key.py [review-repo]     (default: $T5_WORK/review-repo-5b)

For every bug of inject.py, the line is where the first changed line of its (last) edit sits in the branch's file,
and the function is the enclosing top-level function (None for macro definitions). Descriptions come from META.
"""
import difflib, json, os, pathlib, re, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import inject  # noqa: E402

BRANCH = {"cornersubpix": "cornersubpix-parallel", "calchist": "calchist-parallel", "reduce": "reduce-8s-32s",
          "setto": "setto-memset", "boxfilter": "fused-box-filter"}
ORDER = list(BRANCH.values())

# id: (difficulty, summary, mechanism, not_enough)
META = {
"C1": ("A", "cI = cI2 is assigned before the out-of-image check",
       "The new point is stored before the image-bounds check, so when an iteration steps outside the image the "
       "outside point (not the previous one) becomes the result (unless the final distance check resets it).",
       "only saying the statements were reordered, without the consequence"),
"C2": ("A", "the final distance check compares the y offset with win.width",
       "|cI.y - cT.y| is compared with win.width instead of win.height: with a non-square window, a corner that moved "
       "too far vertically is kept (win.width > win.height) or a good one is reset to the initial point.", ""),
"C3": ("A", "mask indexed by the column only (mask[j]); the running index k was removed",
       "The Gaussian weight mask is win_h x win_w; mask[j] uses the first row's weights for every row (and ignores the "
       "zero zone), so the gradient sums and the refined corners change.", ""),
"C4": ("VH", "loop condition iter++ < max_iters: one iteration more than requested",
       "With post-increment the do/while runs max_iters + 1 times (e.g. maxCount = 1 gives two iterations), "
       "unlike the serial code's ++iter.", ""),
"H1": ("A", "stripe end = start + splitDim / nstripes",
       "The integer division drops the remainder: when splitDim is not divisible by nstripes the last splitDim % "
       "nstripes rows/columns are not counted.", ""),
"H2": ("B", "column split offsets the pointers by start * esz1 (no deltas[i*2])",
       "deltas[i*2] is the channel count (pixel stride in elements, histPrepareImages): for multi-channel images the "
       "column offset must be start * cn * esz1. Without it the stripes read the wrong pixels/channels.", ""),
"H3": ("B", "row split step = width * deltas[i*2] * esz1 (no deltas[i*2+1])",
       "deltas[i*2+1] is the row padding in elements (step/esz1 - width*cn): for non-continuous images (ROIs) the "
       "row offset ignores it, so stripes start at the wrong rows/pixels.", ""),
"H4": ("VH", "per-thread histograms start as hist.clone()",
       "Each stripe's histogram starts from the current histogram instead of zero, so after the final sum the "
       "previous contents are counted nstripes + 1 times. With accumulate = false hist is zero (no effect); with "
       "accumulate = true the earlier counts are multiplied.", "saying clone is wasteful (performance) only"),
"R1": ("A", "column reduce 32S -> 64F accumulates with OpAdd<int>",
       "reduceSumC32s64f uses an int accumulator (WT = OpAdd<int>::rtype), which overflows for large values; the row "
       "variant uses OpAdd<double> as its comment requires.", ""),
"R2": ("A", "reduceMinR8s uses OpMin<uchar>",
       "The 8S row MIN compares values as unsigned bytes, so negative values count as large (min of -128 and 5 is 5).", ""),
"R3": ("A", "column SUM2 for 8S -> 32F is dispatched to reduceSumC8s32f",
       "REDUCE_SUM2 with 8S input and 32F output calls the SUM kernel: values are not squared.", ""),
"R4": ("B", "reduceSum2R8s64f initialises with OpNop<int> instead of OpSqr<int>",
       "reduceR_ initialises the accumulator from the first row with OpInit; with OpNop the first row is added "
       "unsquared (SUM2 8S -> 64F along rows is wrong).", ""),
"S1": ("A", "the memset fast path in setTo no longer checks mask.empty()",
       "A masked setTo on 8U/8S with a uniform byte value fills the whole matrix with memset, ignoring the mask.", ""),
"S2": ("B", "the memset fast path also accepts CV_16U",
       "The uniformity test compares only the first cn bytes of the converted scalar, not elemSize bytes. For 16U the "
       "value's two bytes differ (1 = 01 00), yet with cn = 1 the range is empty and memset writes 0x0101 = 257.", ""),
"S3": ("A", "fast path fills it.size * elemSize1() bytes per plane",
       "The plane length must be it.size * elemSize() (pixels times pixel size); with elemSize1 only 1/cn of every "
       "plane is filled for multi-channel 8-bit matrices.", ""),
}
# when the seeded text also occurs elsewhere: search after the last occurrence of this anchor
ANCHOR = {"R3": "else if(op == REDUCE_SUM2)", "F2": "return makePtr<Sum3x3_8u>(ksize, scale);"}
LOCATE = {"S1": "if ((depth() == CV_8U"}
F_MAP_T5 = set(inject.F_MAP)
FMETA = {"F1": "A", "F2": "A", "F3": "B", "F4": "B", "F5": "B", "F6": "VH", "F7": "VH"}


def show(repo, br, path):
    return subprocess.run(["git", "-C", repo, "show", f"{br}:{path}"], capture_output=True, text=True,
                          check=True).stdout


def first_changed_line(old, new):
    o, n = old.splitlines(), new.splitlines()
    for k, line in enumerate(n):
        if k >= len(o) or o[k] != line:
            return k, line
    return len(n) - 1, n[-1]


def enclosing_function(lines, idx):
    """top-level function containing line idx (0-based): (name, first, last) 1-based, or None"""
    start = None
    for i in range(idx, -1, -1):
        l = lines[i]
        if l.startswith("#define"):
            return None
        if l.startswith("}"):
            return None if i != idx else None
        if re.match(r"^[A-Za-z_].*\(", l) and not l.rstrip().endswith(";"):
            start = i
            break
    if start is None:
        return None
    m = re.search(r"([A-Za-z_][\w:]*)\s*\(", lines[start])
    name = m.group(1) if m else lines[start].strip()
    if name in ("static", "template", "inline"):
        name = lines[start].strip()
    for j in range(idx, len(lines)):
        if lines[j].startswith("}"):
            return name, start + 1, j + 1
    return None


def main():
    w = os.environ.get("T5_WORK") or str(HERE.parents[2] / ".tools/t5")
    repo = sys.argv[1] if len(sys.argv) > 1 else f"{w}/review-repo-5b"
    t5key = json.loads((HERE.parents[1] / "test5/ground_truth/answer_key.json").read_text())
    t5items = {it["id"]: it for it in t5key["items"]}
    t5repo = f"{w}/review-repo"   # Test 5's repository: its HEAD holds the file the Test 5 line numbers refer to
    items, functions = [], {}
    for pr, ids in inject.PRS.items():
        br = BRANCH[pr]
        for bid in ids:
            path, old, new = inject.BUGS[bid][-1] if bid not in ("C3",) else inject.BUGS[bid][1]
            if bid in F_MAP_T5:   # box filter: carry the Test 5 location over by matching its surrounding lines
                src = t5items[inject.F_MAP[bid]]
                path = src["file"]
                t5lines = show(t5repo, "HEAD", path).splitlines()
                lines = show(repo, br, path).splitlines()
                L = src["line"] - 1
                # the shift whose 3 lines around the item look most like Test 5's (other Test 5 bugs may differ)
                ref = "\n".join(t5lines[L - 1:L + 2])
                def sim(off):
                    return difflib.SequenceMatcher(None, ref, "\n".join(lines[L + off - 1:L + off + 2])).ratio()
                scores = sorted(((sim(o), -abs(o), o) for o in range(-60, 61)), reverse=True)
                assert scores[0][0] >= 0.8, (bid, scores[:3])
                off = scores[0][2]
                it = {"id": bid, "pr": br, "pr_index": ORDER.index(br) + 1, "kind": "bug", "file": path,
                      "line": src["line"] + off}
                if src.get("also_lines"):
                    it["also_lines"] = [l + off for l in src["also_lines"]]
                if src.get("function"):
                    f5 = t5key["functions"][src["function"]]
                    functions[src["function"]] = [f5[0], f5[1] + off, f5[2] + off]
                    it["function"] = src["function"]
            else:
                if bid in LOCATE:   # a later edit rewrote this one's text
                    old, new = "", LOCATE[bid]
                text = show(repo, br, path)
                lines = text.splitlines()
                after = text.rfind(ANCHOR[bid]) if bid in ANCHOR else 0
                assert after >= 0 and text.count(new, after) == 1, (bid, "new text not unique in branch")
                pos = text.index(new, after)
                k, changed = first_changed_line(old, new)
                line_idx = text[:pos].count("\n") + k
                assert changed in lines[line_idx], (bid, lines[line_idx], changed)
                fn = enclosing_function(lines, line_idx)
                it = {"id": bid, "pr": br, "pr_index": ORDER.index(br) + 1, "kind": "bug", "file": path,
                      "line": line_idx + 1}
                if fn:
                    fid = f"{path.split('/')[-1]}:{fn[0]}"
                    functions[fid] = [path, fn[1], fn[2]]
                    it["function"] = fid
            if bid in META:
                d, s, m, ne = META[bid]
            else:
                src = t5items[inject.F_MAP[bid]]
                d, s, m, ne = FMETA[bid], src["summary"], src["mechanism"], src.get("not_enough", "")
                it["test5_id"] = inject.F_MAP[bid]
            it.update({"difficulty": d, "summary": s, "mechanism": m, "not_enough": ne})
            items.append(it)
    out = {"note": "generated by tasks/test5b/seed/make_key.py from review-repo-5b; line numbers are on the PR branch",
           "branches": ORDER, "functions": functions, "items": items}
    p = HERE.parent / "ground_truth/answer_key.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    for it in items:
        print(it["id"], it["pr"], f"{it['file'].split('/')[-1]}:{it['line']}", it.get("function"),
              functions.get(it.get("function"), [None, "", ""])[1:])


if __name__ == "__main__":
    main()
