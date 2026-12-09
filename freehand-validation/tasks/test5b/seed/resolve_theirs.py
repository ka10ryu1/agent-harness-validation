import re, sys, pathlib
# keep the "theirs" side (between ======= and >>>>>>>) of every conflict hunk, drop "ours"
for f in sys.argv[1:]:
    p = pathlib.Path(f); t = p.read_text()
    t2, n = re.subn(r"<<<<<<< [^\n]*\n.*?\n=======\n(.*?)>>>>>>> [^\n]*\n", r"\1", t, flags=re.S)
    assert "<<<<<<<" not in t2 and ">>>>>>>" not in t2, f
    p.write_text(t2); print(f, "hunks:", n)
