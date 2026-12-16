"""Build slides/triad_bisr.pptx — 16:9, 21 slides. Every number is read from paper/gen/numbers.tex.

Run python paper/gen_tables.py first, then (with python-pptx installed), from anywhere: paths are resolved relative to
this file's location (slides/), i.e. the repo root is its parent.
"""
import csv
import re
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_CONNECTOR
from pptx.oxml.ns import qn
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "triad_bisr.pptx"

# ---- palette / type ----
BG = RGBColor(0xFB, 0xFA, 0xF6)
INK = RGBColor(0x18, 0x18, 0x1A)
MUTED = RGBColor(0x5C, 0x5B, 0x57)
LINE = RGBColor(0xDE, 0xDB, 0xD1)
ACCENT = RGBColor(0x0F, 0x5C, 0x5A)
WARN = RGBColor(0x9A, 0x5B, 0x13)  # used only for the open sign-off items

TITLE_F, BODY_F, MONO_F = "Georgia", "Calibri", "Consolas"
SW, SH = Inches(13.333), Inches(7.5)
MARGIN = Inches(0.6)

prs = Presentation()
prs.slide_width, prs.slide_height = SW, SH
BLANK = prs.slide_layouts[6]


def _noline(shape):
    shape.line.fill.background()


def line(shapes, x, y, w, color=LINE, weight=Pt(0.75)):
    c = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, x, y, x + w, y)
    c.line.color.rgb = color
    c.line.width = weight
    return c


def text(slide, x, y, w, h, runs, size=19, font=BODY_F, color=INK,
         align=PP_ALIGN.LEFT, space_after=Pt(8), anchor=MSO_ANCHOR.TOP,
         bold=False, wrap=True):
    """runs: list of paragraphs; each paragraph is a str or list of
    (str, dict) run tuples where dict may set font/size/color/bold."""
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, para in enumerate(runs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = space_after
        if isinstance(para, str):
            para = [(para, {})]
        for s, st in para:
            r = p.add_run()
            r.text = s
            f = r.font
            f.size = Pt(st.get("size", size))
            f.name = st.get("font", font)
            f.color.rgb = st.get("color", color)
            f.bold = st.get("bold", bold)
    return tb


TITLES = {}


def new_slide(title, num):
    slide = prs.slides.add_slide(BLANK)
    TITLES[slide.slide_id] = title or "title"
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = BG
    if title:
        text(slide, MARGIN, Inches(0.42), SW - 2 * MARGIN, Inches(0.55),
             [title], font=TITLE_F, size=30)
        line(slide.shapes, MARGIN, Inches(1.12), SW - 2 * MARGIN)
    # footer
    text(slide, MARGIN, SH - Inches(0.34), Inches(2), Inches(0.25),
         ["TRIAD-BISR"], size=10, color=MUTED, font=MONO_F, space_after=Pt(0))
    text(slide, SW - MARGIN - Inches(1), SH - Inches(0.34), Inches(1), Inches(0.25),
         [str(len(prs.slides))], size=10, color=MUTED, font=MONO_F, align=PP_ALIGN.RIGHT,
         space_after=Pt(0))
    return slide


def notes(slide, s):
    slide.notes_slide.notes_text_frame.text = s


def bullets(slide, x, y, w, items, size=19, h=Inches(4.5)):
    """items: str | (str, style) where style in {'muted','accent','mono','small','ind'}"""
    paras = []
    for it in items:
        s, st = (it, "") if isinstance(it, str) else it
        d = {"size": size}
        if "muted" in st:
            d["color"] = MUTED
        if "accent" in st:
            d["color"] = ACCENT
            d["bold"] = True
        if "warn" in st:
            d["color"] = WARN
        if "mono" in st:
            d["font"] = MONO_F
            d["size"] = size - 1
        if "small" in st:
            d["size"] = size - 3
        paras.append([(s, d)])
    return text(slide, x, y, w, h, paras)


def table(slide, x, y, widths, header, rows, aligns=None, row_h=Inches(0.34),
          size=14, head_size=12, mono_cols=()):
    """Booktabs-style table: hairline rules only, muted bold header,
    numeric columns right-aligned. widths in inches."""
    total_w = sum(widths)
    aligns = aligns or [PP_ALIGN.LEFT] * len(widths)
    n = len(rows) + 1
    # rules: top, under header, bottom
    line(slide.shapes, x, y, Inches(total_w))
    line(slide.shapes, x, y + row_h, Inches(total_w))
    line(slide.shapes, x, y + row_h * n, Inches(total_w))
    for ri, row in enumerate([header, *rows]):
        cx = x
        is_head = ri == 0
        for ci, cell in enumerate(row):
            st = {
                "size": head_size if is_head else size,
                "color": MUTED if is_head else INK,
                "bold": is_head,
            }
            if ci in mono_cols and not is_head:
                st["font"] = MONO_F
                st["size"] = size - 1
            # warn/accent cell marking via tuple (text, color)
            if isinstance(cell, tuple):
                cell, cname = cell
                if cname == "accent":
                    st["color"] = ACCENT
                elif cname == "warn":
                    st["color"] = WARN
            text(slide, cx + Inches(0.04), y + row_h * ri + Inches(0.045),
                 Inches(widths[ci]) - Inches(0.08), row_h - Inches(0.06),
                 [[(cell, st)]], align=aligns[ci], space_after=Pt(0),
                 anchor=MSO_ANCHOR.TOP, wrap=False)
            cx += Inches(widths[ci])
    return y + row_h * n


def pic(slide, path, x, y, max_w, max_h):
    """Add picture fit inside the box, aspect preserved; returns the shape."""
    with Image.open(path) as im:
        ar = im.width / im.height
    w, h = max_w, int(max_w / ar)
    if h > max_h:
        h, w = max_h, int(max_h * ar)
    px = x + int((max_w - w) / 2)
    py = y + int((max_h - h) / 2)
    return slide.shapes.add_picture(str(path), px, py, w, h)


# ---- numbers: every figure comes from paper/gen/numbers.tex (written by paper/gen_tables.py) ----
NUMBERS_TEX = ROOT / "paper" / "gen" / "numbers.tex"
if not NUMBERS_TEX.is_file():
    raise SystemExit("build_slides: paper/gen/numbers.tex is missing; run python paper/gen_tables.py first")
_TEXT = NUMBERS_TEX.read_text(encoding="utf-8")
_NUMS = dict(re.findall(r"\\csname num@(.+?)\\endcsname\{(.*)\}\s*$", _TEXT, re.M))
HAS_BIST = r"\bisttimetrue" in _TEXT
HAS_WINDOW = r"\windowchecktrue" in _TEXT


def _untex(v: str) -> str:
    v = v.replace(r"\,", "\u2009").replace("--", "\u2013").replace(r"$>$", ">").replace(r"$-$", "\u2212")
    v = v.replace(r"\_", "_").replace(r"\allowbreak ", "").replace(r"\allowbreak", "")
    return re.sub(r"\\texttt\{([^}]*)\}", r"\1", v)


def N(key: str) -> str:
    """The value of one generated number; an unknown key stops the build."""
    if key not in _NUMS:
        raise SystemExit(f"build_slides: unknown number key {key!r} (not in paper/gen/numbers.tex)")
    return _untex(_NUMS[key])


MIXN = {"dl": "DATE'06, matrix", "dp": "DATE'06, physical", "da": "Öhler d1", "db": "Öhler d2",
        "dc": "Öhler d3", "mx": "own mix"}
AXIOMS = (ROOT / "results" / "lean" / "axioms.txt").read_text(encoding="utf-8")
MISSING_BIST = "missing input: results/verification/bist_time.csv"

ASSETS = Path(__file__).resolve().parent / "assets"
PROTO = ROOT / "results" / "protocol" / "protocol_oehler_d2_R2_S2_K8.png"
LAYOUT = ROOT / "results" / "asic" / (ROOT / "results" / "asic" / "CURRENT").read_text(encoding="utf-8").strip() / "layout.png"
BODY_TOP = Inches(1.45)
CONTENT_W = SW - 2 * MARGIN
R = PP_ALIGN.RIGHT
L = PP_ALIGN.LEFT

# ============================ 1: title ============================
s = new_slide(None, 1)
line(s.shapes, MARGIN, Inches(1.7), CONTENT_W)
text(s, MARGIN, Inches(1.9), CONTENT_W, Inches(0.8),
     [[("TRIAD-BISR", {"font": TITLE_F, "size": 30, "bold": True})]])
text(s, MARGIN, Inches(2.6), CONTENT_W, Inches(0.5),
     ["Self-test and self-repair for an embedded SRAM with a budgeted use of ECC"], size=21)
text(s, MARGIN, Inches(3.15), CONTENT_W, Inches(0.4),
     ["SkyWater sky130 · OpenRAM macro · open-source RTL to GDS"], size=16, color=MUTED)
text(s, MARGIN, Inches(4.2), CONTENT_W, Inches(1.4),
     [[("Vo Minh Hieu", {"size": 20, "bold": True})],
      "Vietnam–Korea University of Information and Communication Technology (VKU), The University of Danang",
      "Supervisor: Dr. Duong Ngoc Phap"], size=15, color=MUTED, space_after=Pt(4))
text(s, MARGIN, Inches(5.9), CONTENT_W, Inches(0.6),
     [[("github.com/hieuminhvo250221-del/triad-bisr", {"font": MONO_F, "size": 13})],
      [("hieuminhvo250221-del.github.io/triad-bisr", {"font": MONO_F, "size": 13})]])
notes(s, "The work is a self-test and self-repair wrapper for an embedded SRAM that treats spare words, "
      "spare columns and ECC as one allocation problem with a cap on ECC use. It is implemented around an "
      "unmodified OpenRAM macro in SkyWater 130 nm and taken from RTL to GDS with open-source tools. "
      "It is the author's graduation project at VKU.")

# ============================ 2: the problem ============================
s = new_slide("The problem", 2)
bullets(s, MARGIN, BODY_TOP, CONTENT_W, [
    "Embedded memories are repaired with spare rows and columns; many also carry SEC-DED ECC for soft errors.",
    "Letting ECC absorb a hard fault raises yield — but that word has no protection left.",
    ("How should spares and ECC be allocated together, on chip, with a cap on ECC use?", "accent"),
], size=21)
notes(s, "MBIST finds the faulty cells, BIRA chooses the spares, BISR applies the choice, and choosing rows "
      "and columns is already NP-complete. SEC-DED ECC can also hide a hard fault, but a word that spends "
      "its correction on a hard fault has none left for a soft error. The question is how to allocate "
      "spares and ECC jointly, on the chip itself, under a cap on how many words may rely on ECC.")

# ============================ 3: what is new and what is not ============================
s = new_slide("What is new and what is not", 3)
bullets(s, MARGIN, BODY_TOP, CONTENT_W, [
    ("Level 1 — new and proved", "accent"),
    "The bound R + S(R + K) + K on the fault store; exact minimisation of ECC-reliant words under a word "
    f"budget; exact joint allocation across address partitions. {N('lean.theorems')} theorems are mechanised in Lean 4.",
    ("Level 2 — engineering, measured", "accent"),
    "An open RTL-to-GDS implementation around a macro without spare cells; RTL regression against the model; "
    "comparison with autoMBIST on identical fault maps; reliability cost in FIT; test time and area. "
    "The same core serving three memories with pooled spare words and one ECC budget (simulated, placed and routed).",
    ("Level 3 — known ideas, used and not claimed", "accent"),
    "ECC for hard faults, a limit on that use, spare columns steered per partition, shared analysers, "
    "in-field repair.",
], size=17)
text(s, MARGIN, Inches(6.2), CONTENT_W, Inches(0.5),
     ["“New” means not found in the literature survey; Lv 2021 was read in full, most other papers as abstracts."],
     size=13, color=MUTED)
notes(s, "What is claimed as new is narrow and comes with proofs. Everything else is either engineering that "
      "is measured or the reproduction of techniques that are published. ECC for hard faults, a limit on "
      "its use and per-partition steering are prior art and are used here, not claimed.")

# ============================ 4: what exists ============================
s = new_slide("What exists, what is added", 4)
table(s, MARGIN, BODY_TOP + Inches(0.1), [3.6, 4.6, 3.9],
      ["Approach", "Prior work", "This work"],
      [
       ["ECC + spares analysis", "Lv 2021: optimal search on the tester, no budget; Han 2021", "budget K, bound, exact on chip"],
       ["On-chip ECC repair", "EBISR 2016, Sun 2011: ECC first", "joint allocation"],
       ["Partitioned column steering", "Rab, Bawa, Touba 2009: in the array, fuses", "soft table in the wrapper"],
       ["Wrapper repair of spare-less macros", "commercial tools, autoMBIST", "not claimed; used as setting and baseline"],
      ],
      row_h=Inches(0.62), size=15, head_size=13)
text(s, MARGIN, Inches(6.0), CONTENT_W, Inches(0.35),
     ["Lv 2021 read in full; its must-repair rule for words and branching on multi-fault words are not claimed."], size=13, color=MUTED)
notes(s, "Neither ECC repair nor spare allocation is new and we claim neither. Lv and Han analyse ECC plus "
      "spares on the tester; EBISR and Sun apply ECC first on chip; Rab, Bawa and Touba steer columns per "
      "partition inside the array with fuses, while we keep a soft table in the wrapper. Lv 2021 was read "
      "in full: it solves spare rows and columns with ECC by search on the tester, without a budget; its "
      "row must-repair rule and its branching on multi-fault codewords are prior art. Sun 2011 and "
      "several others were available as abstracts only.")

# ============================ 5: formulation ============================
s = new_slide("Formulation", 5)
bullets(s, MARGIN, BODY_TOP, CONTENT_W, [
    "Fault map: words × bit columns; (w, c) marks a faulty bit.",
    "Choose at most R words to replace and at most S columns to steer.",
    "Every other word may keep at most one faulty bit — SEC-DED absorbs it.",
    ("At most K words may keep exactly one — the ECC budget.", "accent"),
    "K = 0 is classical spare allocation.",
], size=20)
notes(s, "A repair is a set of at most R replaced words and at most S replaced columns such that every "
      "remaining word has at most one faulty bit — the single error SEC-DED can absorb — and at most K "
      "words rely on that correction. With K = 0 this is the classical constrained bipartite vertex cover.")

# ============================ 6: what can be proved ============================
s = new_slide("What can be proved", 6)
bullets(s, MARGIN, BODY_TOP, CONTENT_W, [
    "NP-complete for every fixed K.",
    "Must-repair rules: a column with more than R′ + K faulty words; a word with more than S′ + ε bits.",
    "Fault-store bound R + S(R + K) + K faulty words — attained.",
    "Exact by enumeration for fixed S: 466 column sets at W = 30, S = 2.",
    "Partitions decouple: a dynamic programme over partitions is exact.",
], size=19)
text(s, MARGIN, Inches(6.4), CONTENT_W, Inches(0.35),
     ["Checked against exhaustive search and mechanised in Lean 4 (backup slide)."], size=13, color=MUTED)
text(s, MARGIN, Inches(5.9), CONTENT_W, Inches(0.35),
     [f"{N('lean.theorems')} theorems mechanised in Lean 4, no sorry (backup slide)"], size=14)
notes(s, "The problem stays NP-complete for every fixed K, so ECC does not make allocation easy. Must-repair "
      "rules cut the instance, after which a repairable one holds at most R + S(R + K) + K faulty words, and "
      "the bound is attained. For fixed S enumeration is polynomial, and since partitions share neither "
      "words nor column choices, a dynamic programme over partitions is exact.")

# ============================ 7: Lean ============================
LEAN = [
    ("Theorem 1, the three reductions", "pad_reduction, pend_reduction, vc_reduction"),
    ("Lemma 1, must-repair", "col_must_repair, word_must_repair, word_must_repair_zero"),
    ("Theorem 2, reduction steps are sound", "IsRepair.delCol / of_delCol / delWord / of_delWord"),
    ("Theorem 2, bound and tightness", "kernel_bound, Tight.bound_attained"),
    ("Theorem 3, every repair contains a leaf", "branching, exists_leaf"),
    ("Theorem 4, exact enumeration", "repairable_iff_enum, min_ecc_eq_enum"),
    ("Proposition 1, partitions", "prepairable_iff"),
]
for _stmt, _names in LEAN:
    for _n in re.findall(r"[A-Za-z_]+(?:\.[A-Za-z_]+)*", _names.replace(" / ", ", ")):
        if _n in ("of_delCol", "delWord", "of_delWord"):
            continue
        if f"'Triad.{_n}'" not in AXIOMS:
            raise SystemExit(f"build_slides: Lean theorem {_n} is not in results/lean/axioms.txt")
s = new_slide("Mechanised in Lean 4", 7)
table(s, MARGIN, BODY_TOP, [5.0, 7.1], ["Statement", "Lean theorems (namespace Triad)"],
      [[a, b] for a, b in LEAN], row_h=Inches(0.5), size=14, head_size=13, mono_cols=(1,))
text(s, MARGIN, Inches(5.7), CONTENT_W, Inches(1.0),
     [f"{N('lean.theorems')} audited theorems, no sorry, only propext, Classical.choice and Quot.sound.",
      "Outside it: the 3^(R+S) leaf count, the greedy completion step, and complexity classes "
      "(the reductions are proved correct; NP-hardness of the source problems is from the literature). "
      "The Lean definitions are tied to the model and the RTL by tests only."],
     size=14, color=MUTED)
notes(s, "The statements of the theory section are mechanised in Lean 4 with Mathlib. The development has no "
      "sorry and the audited theorems use only the three standard axioms. What is outside the "
      "mechanisation is stated on the slide. The Lean definitions are linked to the Python model and the "
      "RTL only through tests, and the proofs have not been reviewed by a second person.")

# ============================ 8: architecture ============================
s = new_slide("Architecture", 8)
pic(s, ASSETS / "arch.png", MARGIN, BODY_TOP, CONTENT_W, Inches(4.6))
text(s, MARGIN, Inches(6.35), CONTENT_W, Inches(0.4),
     ["Self-test and self-repair wrapper around the macro; the macro is unmodified."], size=14, color=MUTED)
notes(s, "The memory is the OpenRAM macro sky130_sram_1kbyte_1rw1r_32x256_8, used unchanged: bits 0–29 hold "
      "a Hsiao (30,24) codeword and bits 30–31 are the two spare columns. The two spare words are "
      "flip-flop registers in the wrapper. A steering table per partition names which code bit each spare "
      "column replaces; steering table, spare words and the signature chain are registers of the datapath.")

# ============================ 9: three passes ============================
s = new_slide("Three passes and an audit", 9)
bullets(s, MARGIN, BODY_TOP, Inches(6.4), [
    ("Analyse", "accent"),
    "March C- per partition, six data backgrounds; build the fault bitmap; try column pairs; update the dynamic programme.",
    ("Allocate", "accent"),
    "Program the steering table and the spare-word registers; the single-fault words left to the ECC seed the audit store.",
    ("Audit", "accent"),
    "One raw March C- over the whole memory, one background; every failing read is classified with the read state - "
    "spare hit ignored, one faulty bit counted in the ECC-word store (at most 31 addresses), more fails the repair.",
    ("Verify", "accent"),
    "March C- on the whole memory through the repaired datapath; every corrected read joins the store. "
    "The repair passes only if the store holds at most K words.",
], size=18)
pic(s, ASSETS / "stepper.png", MARGIN + Inches(6.8), BODY_TOP, SW - MARGIN - (MARGIN + Inches(6.8)), Inches(5.4))
notes(s, "In the first pass March C- runs per partition on the raw 32 bits, the enumerator tries the column "
      "pairs among columns that have faults, and the dynamic programme is updated. The second pass "
      "revisits the partitions, programs the steering table and assigns spare words. Between the second and "
      "the third pass the audit runs March C- once more on the raw memory, over all words and with one "
      "background, because partitions are analysed one at a time and a fault coupling two partitions is in no "
      "bitmap: a word with one remaining faulty bit enters the ECC-word store, a word with more fails the "
      "repair. The third pass adds every word whose read the decoder corrected, and the repair passes only if "
      "the store then holds at most K words. The audit costs 11,559 um2 of cells and about 6,400 cycles of "
      "self-test. The picture shows the interactive walkthrough on the project site.")

# ============================ 10: why partitions ============================
s = new_slide("Why partitions", 10)
bullets(s, MARGIN, BODY_TOP, CONTENT_W, [
    "Each spare column replaces a different bit in each of 16 address partitions.",
    "The fault store is one partition's bitmap, so more partitions make the logic smaller.",
], size=19)
table(s, MARGIN, Inches(3.3), [3.2, 3.6],
      ["Partitions", "Wrapper cell area (µm²)"],
      [["4", N("area.sweep.p2")], ["8", N("area.sweep.p3")], [("16", "accent"), (N("area.sweep.p4"), "accent")]],
      aligns=[L, R], row_h=Inches(0.42), size=16, head_size=13, mono_cols=(1,))
text(s, MARGIN, Inches(5.2), CONTENT_W, Inches(0.8),
     [f"At 16 partitions: {N('area.ffs')} flip-flops, {N('area.cells')} cells; the macro occupies {N('macro.mm2')} mm². "
      "Regressions and layout use partitions of at most 64 words."],
     size=15, color=MUTED)
notes(s, "Steering lets each spare column stand in for a different code bit in each partition, and the fault "
      "store only has to cover one partition's bitmap, so the analyser shrinks as partitions increase. "
      "The sweep is shown for 4, 8 and 16 partitions, the supported range: the analyser counts the words "
      "of a partition in 7-bit counters in the layout RTL, which wrapped for 128-word partitions; the counters are now as wide as the partition needs.")

# ============================ several memories ============================
s = new_slide("Several memories behind one analyser", 0)
bullets(s, MARGIN, BODY_TOP, CONTENT_W, [
    "Virtual address space: 512 + 256 + 256 words become 1024 words, 64 windows of 16 words.",
    "The self-test and analysis core of the single-memory design is reused unchanged; each memory keeps its own "
    "ECC, steering table and user port.",
    "The spare words sit in one pool; each carries the virtual address of the word it replaces.",
    (f"RTL against the golden model: {N('mm.mass.maps')} random chips, 0 mismatches; {N('mm.directed')} directed cases; "
     f"{N('mm.mutants')} seeded bugs in the new modules, all detected.", "accent"),
    ("Prior art: shared analysers and shared spares; not claimed.", "muted"),
], size=19)
notes(s, "Memory m occupies a block of the virtual address space whose base is a multiple of its size, so the core "
      "sees one memory of 1024 words with 64 windows. The dynamic programme distributes the spare words and the ECC "
      "budget over all windows. Sharing an analyser and sharing spares are established techniques and are not claimed.")

# ============================ pooled against independent ============================
s = new_slide("Pooled against independent spare words", 0)
mmrows = []
for mk in ("db", "dl"):
    for k in (0, 8):
        cells = ([N(f"mm.{mk}.s222k0"), N(f"mm.{mk}.s422k0"), N(f"mm.{mk}.p6k0"), N(f"mm.{mk}.p8k0")] if k == 0
                 else [N(f"mm.{mk}.s222k8"), N(f"mm.{mk}.s422k8"), N(f"mm.{mk}.p6k8"), N(f"mm.{mk}.p8k8")])
        mmrows.append([MIXN[mk], str(k)] + cells)
table(s, MARGIN, BODY_TOP, [2.6, 0.6, 1.9, 1.9, 1.6, 1.6],
      ["Mix", "K", "independent 2+2+2", "independent 4+2+2", "pool 6", "pool 8"], mmrows,
      aligns=[L, R, R, R, R, R], row_h=Inches(0.5), size=15, head_size=12, mono_cols=(2, 3, 4, 5))
text(s, MARGIN, Inches(4.2), CONTENT_W, Inches(0.4),
     ["Defects per chip tolerated at 90 % repair; 512 + 256 + 256 words; with K = 8 the independent wrappers share the budget as 4 + 2 + 2."],
     size=11, color=MUTED)
bullets(s, MARGIN, Inches(4.75), CONTENT_W, [
    f"Area, standard cells after synthesis: pool R = 2 {N('mma.multi.512.256.256.r2')} µm², "
    f"{N('mma.pct222.r2')} % of three independent wrappers with two spare words ({N('mma.ind222')} µm²).",
    f"Pool of six: {N('mma.multi.512.256.256.r6')} µm², {N('mma.pct422.r6')} % of independent 4 + 2 + 2 ({N('mma.ind422')} µm²).",
], size=16)
text(s, MARGIN, Inches(6.3), CONTENT_W, Inches(0.5),
     ["Synthesis only, memories excluded; the line-defect gain depends on the column-mux ratio."], size=12, color=MUTED)
text(s, MARGIN, Inches(6.75), CONTENT_W, Inches(0.35),
     [f"Three-memory layout: placed and routed at {N('ml.clk.ns')} ns: setup/hold met in 9 corners; slew/fanout/cap violations remain."],
     size=12, color=MUTED)
notes(s, "Any repair by independent wrappers is also a repair by the pool, so pooling cannot be worse; the table shows by "
      "how much. A word-line defect takes out four words of the 512-word macro and two of a 256-word macro, which is "
      "why the gain is largest with line defects.")

# ============================ three-memory layout ============================
s = new_slide("Three-memory layout", 0)
LAYOUT_M = ROOT / "results" / "asic" / "p10_m5c" / "layout.png"
pic(s, LAYOUT_M, MARGIN, BODY_TOP, Inches(5.2), Inches(4.8))
tx = MARGIN + Inches(5.45)
def nz(v):
    return v if v == "0" else (v, "warn")


_mant = f"{N('ml.sg.ant.pins')} / {N('ml.sg.ant.nets')}"
table(s, tx, BODY_TOP + Inches(0.02), [4.2, 1.7],
      ["Check", "Result"],
      [
       ["Detailed-routing violations", nz(N("ml.sg.route"))],
       ["LVS errors", nz(N("ml.sg.lvs"))],
       ["Setup / hold slack, worst of 9 corners", f"{N('ml.ws.min')} / {N('ml.wh.min')} ns"],
       ["Macro write / read setup slack, worst", f"{N('ml.macro.ws.min')} / {N('ml.macro.rs.min')} ns"],
       ["DRC of final GDS (macros abstract)", nz(N("ml.sg.drc"))],
       ["Antenna violations (pins / nets)", _mant if _mant == "0 / 0" else (_mant, "warn")],
       ["Max slew, typical / slow corner (pins)", (f"{N('ml.slew.typ')} / {N('ml.slew.slow')}", "warn")],
       [f"Max fanout (limit {N('fanout.limit')})", (N("ml.fanout"), "warn")],
       ["Max capacitance, typical / slow corner", (f"{N('ml.cap.typ')} / {N('ml.cap.slow')}", "warn")],
      ],
      aligns=[L, R], row_h=Inches(0.37), size=13, head_size=12, mono_cols=(1,))
text(s, tx, Inches(5.45), SW - MARGIN - tx, Inches(1.2),
     [[("Not sign-off clean.", {"color": WARN, "bold": True, "size": 17})],
      f"Without the audit, setup failed by {N('ml.run1.viol')} / {N('ml.run2.viol')} ns at one corner at "
      f"{N('clk.ns')} ns in two runs; a third at {N('ml.clk.ns')} ns ({N('ml.clk.mhz')} MHz) met all nine corners. "
      "With the audit, placement on that die crashes the pinned placer; the die is 40 um wider. The reported "
      f"layout meets {N('ml.clk.ns')} ns with little margin - worst setup slack {N('ml.ws.min')} ns is the write "
      f"path of the 512-word macro, worst hold slack {N('ml.wh.min')} ns. {N('ml.gls')} of {N('ml.gls')} "
      "gate-level cases (no delays) match the model."],
     size=12, color=MUTED, space_after=Pt(4))
text(s, MARGIN, Inches(6.5), Inches(5.2), Inches(0.4),
     [f"Routed layout, {N('ml.die.w')} × {N('ml.die.h')} mm die · {N('ml.clk.ns')} ns clock · 512-word macro at the top."],
     size=12, color=MUTED)
notes(s, "The three-memory system went through the same LibreLane flow as the single-memory design. At the "
      f"{N('clk.ns')} ns clock setup failed at the slowest corner only, on the write path into the 512-word macro; "
      f"the third run at {N('ml.clk.ns')} ns meets setup and hold in all nine corners.")

# ============================ in-field repair ============================
s = new_slide("In-field repair: scrub, classify, promote", 0)
bullets(s, MARGIN, BODY_TOP, Inches(5.6), [
    "1. Read every word through port 1 of the macro: no user cycle is used.",
    "2. Correctable error: write back when the user is idle, read again. Gone: soft error. Still there: hard fault.",
    "3. Hard fault: move the word to a free spare word, else leave it to ECC and count it.",
    "4. After each pass compare the count with K; raise budget_alarm.",
    ("A user write to the word under inspection discards the result and the word is read again.", "muted"),
], size=15)
bullets(s, MARGIN + Inches(6.1), BODY_TOP, Inches(6.0), [
    f"Scrubbing off: same result and cycle count on {N('lf.tr.maps')} fault maps.",
    f"{N('lf.quiet')} quiet passes on {N('lf.chips')} chips agree with the model.",
    f"{N('lf.busy.reads')} reads under traffic ({N('lf.busy')} episodes): 0 wrong.",
    f"{N('lf.directed')} directed tests; {N('lf.mutants')} of {N('lf.mutants')} seeded bugs detected.",
    f"Area +{N('lf.area.add')} um2 (+{N('lf.area.pct')} %); a clean pass takes {N('lf.pass.cycles')} cycles.",
    f"{N('lf.ly.clk')} ns: setup/hold met in 9 corners; routing, LVS, antenna 0; slew/fanout/cap violations remain.",
], size=14)
text(s, MARGIN, Inches(6.5), CONTENT_W, Inches(0.4),
     ["Published techniques, integrated - not claimed as new"], size=13, color=MUTED)
notes(s, "Scrubbing, write-back and re-read to tell soft from hard errors, and moving a word that relies on the ECC "
      "to an unused spare are published techniques. The evidence is simulation with stuck-at faults and bit flips; "
      f"the layout meets setup and hold at {N('lf.ly.clk')} ns in all nine corners - the clock of the core, reached with a registered ECC-word store on a die 120 um taller - and is not sign-off clean.")

# ============================ lifetime ============================
s = new_slide("Lifetime: which policy removes the risk?", 0)
ltab = [[str(h)] + [N(f"lf.t.{h}.{i}") for i in range(6)] for h in (1, 2, 4, 8)]
table(s, MARGIN, BODY_TOP, [0.8, 1.5, 1.7, 1.9, 1.9, 1.9, 1.9],
      ["H", "ECC only", "Promotion", "BIST 30 d", "BIST 30 d + prom.", "BIST 1 y", "BIST 1 y + prom."], ltab,
      aligns=[R, R, R, R, R, R, R], row_h=Inches(0.45), size=15, head_size=11, mono_cols=(1, 2, 3, 4, 5, 6))
text(s, MARGIN, Inches(3.95), CONTENT_W, Inches(0.4),
     ["Dies per 100 000 with an uncorrectable word within ten years; fresh die, K = 8, two spare words."],
     size=11, color=MUTED)
bullets(s, MARGIN, Inches(4.45), CONTENT_W, [
    "Scrubbing alone: no effect on hard faults.",
    f"Promotion: large gain until the spare words run out ({N('lf.gain.h1')}-fold at H = 1, {N('lf.gain.h8')}-fold at H = 8).",
    "Power-on self-test: strongest; promotion bridges the gap when it is rare.",
], size=16)
text(s, MARGIN, Inches(6.5), CONTENT_W, Inches(0.4),
     ["Model with an assumed rate of new stuck cells (H); no ageing data for this macro"], size=13, color=MUTED)
notes(s, "The comparison is a model; H is the expected number of new stuck cells over ten years. A second stuck cell in "
      "a word that relies on the ECC is counted when it arrives. The self-test can use the 32 steering entries as well.")

# ============================ RISC-V core on the repaired memory ============================
s = new_slide("A RISC-V core on the repaired memory", 0)
SOC_SC = [("s1_clean", "S1 clean die", "program result = reference"),
          ("s2_repaired", "S2 steered columns, 2 spare words, 1 ECC word", "reference result through the ECC"),
          ("s3_rejected", "S3 the same die at K = 0", "rejected, program not started"),
          ("s4_infield", "S4 scrubber under the CPU, 24 runs", "all correct, events reported"),
          ("s5_uncorrectable", "S5 double error in one word", "reported with address, halt")]
table(s, MARGIN, BODY_TOP, [3.0, 2.6, 0.9], ["Scenario", "Outcome", "Cycles"],
      [[w, o, N(f"soc.sc.{n}.cycles")] for n, w, o in SOC_SC],
      aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.RIGHT], row_h=Inches(0.62), size=12, head_size=11, mono_cols=(2,))
s4 = (ROOT / "results" / "soc" / "s4_infield.log").read_text().splitlines()
i0 = next(i for i, ln in enumerate(s4) if ln.startswith("EV "))
tr = [ln for ln in s4[i0:] if ln.split()[0] in ("EV", "PASS", "SCRUB", "LOOP", "CPU")][:12]
bullets(s, MARGIN + Inches(7.0), BODY_TOP, Inches(5.2), [("S4 transcript", "muted")] + [(ln, "mono small") for ln in tr], size=15)
text(s, MARGIN, Inches(6.5), CONTENT_W, Inches(0.4),
     ["Demonstration in RTL simulation, behavioural memory; autoMBIST has shown PicoRV32 on self-repaired memory before"],
     size=12, color=MUTED)
notes(s, f"An unmodified PicoRV32 starts the self-test, loads a {N('soc.payload.bytes')}-byte program into the protected memory and "
      f"runs it from there. {N('soc.rand.dies')} random dies agree with the model ({N('soc.rand.pass')} accepted, "
      f"{N('soc.rand.fail')} rejected); {N('soc.mutants')} seeded bugs in the new files are detected.")

# ============================ 11: evaluation setup ============================
s = new_slide("Evaluation setup", 11)
bullets(s, MARGIN, BODY_TOP, CONTENT_W, [
    f"{N('trials')} identical fault maps per point; 1–30 defects; 256 × 30 array; S = 2, R = 2.",
    "Six defect mixes; four take their percentages from published papers:",
    ("Öhler d1–d3 (ETS 2007): rows and columns 10 % each, line faults 10/20/40 %, clusters 5/10/20 %", "ind mono"),
    ("DATE'06 (Tseng et al.): 40 % cells, 20 % row pairs, 20 % column pairs, 20 % 2×2 clusters — applied to the matrix and to the physical array", "ind mono"),
    ("own mix: 70 % cells, 14 % pairs, 6 % clusters, 5 % rows, 5 % columns", "ind mono"),
    "Line length and cluster shape are our assumptions; spares are fault-free.",
], size=17)
notes(s, "All allocators receive the same fault maps. Four of the six mixes take their percentages from the "
      "literature; line length and cluster shape are our assumptions, which is why results are reported per "
      "mix. The DATE'06 mix is applied twice: to the word-by-bit matrix, as in the paper, and to the "
      "physical array of the macro, where the column multiplexer puts a pair into two words.")

# ============================ 12: repair rate ============================
s = new_slide("Repair rate", 12)
rows = []
for mk in ("dl", "dp", "da", "db", "dc", "mx"):
    for k in (0, 8):
        rows.append([MIXN[mk], str(k)] + [N(f"n90.{mk}.R2.K{k}.{a}") for a in ("P16", "P4", "P1", "EF", "TD")])
table(s, MARGIN, BODY_TOP + Inches(0.05), [1.75, 0.45, 0.68, 0.68, 0.68, 0.68, 0.68],
      ["Mix", "K", "P16", "P4", "P1", "EF", "2-D"], rows,
      aligns=[L, R, R, R, R, R, R], row_h=Inches(0.33), size=12, head_size=11, mono_cols=(2, 3, 4, 5, 6))
text(s, MARGIN, BODY_TOP + Inches(0.05) + Inches(0.33) * 13 + Inches(0.1), Inches(6.3), Inches(0.6),
     ["Defects per memory tolerated at 90 % repair, R = 2, S = 2. P16, P4, P1: this work with 16, 4, 1 partitions. "
      f"EF: ECC first with buy-back. 2-D: exact repair without ECC. 95 % intervals within ±{N('ci.half')}."],
     size=10, color=MUTED)
pic(s, PROTO, MARGIN + Inches(6.4), BODY_TOP + Inches(0.05), SW - MARGIN - (MARGIN + Inches(6.4)), Inches(4.2))
text(s, MARGIN, Inches(6.45), CONTENT_W, Inches(0.7),
     [[(f"Without line defects (DATE'06 matrix): {N('n90.dl.R2.K0.TD')} → {N('n90.dl.R2.K8.P16')} defects at 90 % repair. "
        f"With a fifth of the defects on lines (Öhler d2): only {N('n90.db.R2.K0.TD')} → {N('n90.db.R2.K8.P16')}.",
        {"color": ACCENT, "bold": True, "size": 15})]])
notes(s, "Partitioned steering helps most when cells and clusters dominate, and little when line defects "
      "dominate, where the two spare words are the limit. An ECC budget raises tolerance further, and with "
      "K = 0 and one partition the allocator coincides with exact two-dimensional repair, as it must. "
      f"The greedy allocator of the same formulation repairs {N('nrr.dl.R4.K2.GR')} % of what the exact "
      "one repairs on the matrix reading of DATE'06 at R = 4, K = 2.")

# ============================ 13: autoMBIST ============================
s = new_slide("Against autoMBIST", 13)
am = []
for mk, ns in (("db", (2, 4, 6)), ("dl", (4, 6, 8))):
    for n in ns:
        am.append([MIXN[mk], str(n)] + [N(f"amb.{mk}.n{n}.c{c}") for c in range(1, 6)])
table(s, MARGIN, BODY_TOP + Inches(0.05), [2.0, 0.7, 1.5, 1.5, 1.5, 1.5, 1.7],
      ["Mix", "n", "1-pass", "2-pass", "exact", "K = 8", "P16, K = 8"], am,
      aligns=[L, R, R, R, R, R, R], row_h=Inches(0.42), size=15, head_size=13, mono_cols=(1, 2, 3, 4, 5, 6))
text(s, MARGIN, Inches(4.75), CONTENT_W, Inches(1.0),
     ["autoMBIST columns: on-chip 1-pass and 2-pass analysers, exact tester solver (its model, commit 032deb05, on our fault maps).",
      f"Repair rate (%) on identical fault maps, {N('trials')} maps per point, 2 spare words and 2 spare columns; "
      f"its exact solver and ours agreed on all {N('amb.maps')} maps."],
     size=12, color=MUTED)
text(s, MARGIN, Inches(6.15), CONTENT_W, Inches(0.8),
     [[("Its two-pass on-chip analyser is close to exact 2-D; the gap to TRIAD is ECC and partitions, "
        "which cost check bits and a steering table. No area comparison made.",
        {"color": ACCENT, "bold": True, "size": 16})]])
notes(s, "autoMBIST solves the two-dimensional problem exactly on the tester and ships a one-pass and a "
      "two-pass on-chip heuristic, documented as approximations. We ran its decision model unchanged on our "
      "fault maps. The two-pass heuristic is close to exact, so the gap is the gap between repair with and "
      "without ECC and partitions. No area comparison is made, since we did not build its hardware.")

# ============================ 14: reliability cost ============================
s = new_slide("Reliability cost", 14)
bullets(s, MARGIN, BODY_TOP, CONTENT_W, [
    "A word that spends ECC on a hard fault has none left for soft errors.",
    (f"Each ECC-reliant word adds {N('fitword.f1000.m0')} FIT of DUE (assumed 1000 FIT/Mbit, single-bit upsets).", "accent"),
    f"The budget caps the cost at {N('fitword.f1000.m0')} · K FIT (ceiling {N('fitceil.f1000.m0')} FIT at K = 8); "
    f"without ECC the memory would see {N('fit.noecc')} FIT of silent errors.",
], size=18)
table(s, MARGIN, Inches(3.9), [4.6, 2.6, 2.6],
      ["Allocator (Öhler d2, K = 8)", "mean ECC words, n = 4", "mean ECC words, n = 6"],
      [
       ["TRIAD, 16 partitions", N("ecc.db.n4.P16"), N("ecc.db.n6.P16")],
       ["TRIAD, 1 partition", N("ecc.db.n4.P1"), N("ecc.db.n6.P1")],
       ["ECC-first, no buy-back", N("ecc.db.n4.EN"), N("ecc.db.n6.EN")],
       ["TRIAD on the dies ECC-first repaired", N("eccpair.db.n4.EN"), N("eccpair.db.n6.EN")],
      ],
      aligns=[L, R, R], row_h=Inches(0.42), size=15, head_size=13, mono_cols=(1, 2))
notes(s, "Counting single-bit upsets at an assumed 1000 FIT per megabit and a one-year data lifetime, each "
      "ECC-reliant word adds a fixed rate of detected uncorrectable errors; the budget K is therefore a "
      "ceiling. Joint allocation also keeps far fewer words on ECC than ECC-first. These ECC-first "
      "baselines follow the published outline of EBISR and were not checked against the full paper.")

# ============================ 15: verification ============================
s = new_slide("Verification", 15)
table(s, MARGIN, BODY_TOP, [7.4, 3.5, 1.2],
      ["Gate", "Result", "Status"],
      [
       ["Python golden-model and theory tests", f"{N('ver.pytest')} passed", "pass"],
       ["Datapath unit tests (cocotb + Icarus)", f"{N('ver.datapath')} of {N('ver.datapath')}", "pass"],
       ["System tests vs golden model", f"{N('ver.system')} in each of {N('ver.system.cfgs')} configurations", "pass"],
       ["Mutation check: injected RTL bugs detected", f"{N('ver.mutants')} of {N('ver.mutants')}", "pass"],
       ["Verilator mass regression vs model, 6 configurations", f"{N('mass.maps')} maps, 0 mismatches", "pass"],
       ["Allocators vs integer-programming oracle", f"{N('oracle.instances')} instances, 0 disagreements", "pass"],
       ["Verilator lint -Wall", f"{N('ver.lint')} warnings", "pass"],
       ["Formal: SEC-DED, round trip, dynamic programme", "proved (induction; dp at 4 and 8 partitions)", "pass"],
       ["Formal: free-form traffic on the steering datapath", "bounded, depth 11", ("open", "warn")],
       ["Post-route gate-level simulation, no SDF", f"{N('ver.gls')} of {N('ver.gls')} cases match", ("open", "warn")],
      ],
      row_h=Inches(0.42), size=13, head_size=12, mono_cols=(2,))
text(s, MARGIN, Inches(6.2), CONTENT_W, Inches(0.7),
     [f"Coverage of the layout configuration: {N('mass.line.hit')} of {N('mass.line.total')} line and "
      f"{N('mass.toggle.hit')} of {N('mass.toggle.total')} toggle points. Partitions of at most 64 words in every regression."],
     size=12, color=MUTED)
notes(s, "The RTL is compared with a Python model that follows the hardware algorithm, itself checked against "
      "exhaustive search and against an independent integer-programming oracle; all seeded RTL bugs are "
      "detected. The SEC-DED code, the round trip and the dynamic programme are proved; the steering "
      "datapath is proved only to a bound of eleven cycles and the gate-level simulation carries no timing "
      "— those two are the open items.")

# ============================ 16: physical design ============================
s = new_slide("Physical design", 16)
pic(s, LAYOUT, MARGIN, BODY_TOP, Inches(6.5), Inches(4.8))
tx = MARGIN + Inches(6.75)


def nz(v):
    return v if v == "0" else (v, "warn")


_ant = f"{N('sg.ant.pins')} / {N('sg.ant.nets')}"
ant_cell = _ant if N("sg.ant.pins") == "0" and N("sg.ant.nets") == "0" else (_ant, "warn")
table(s, tx, BODY_TOP + Inches(0.02), [3.9, 1.9],
      ["Check", "Result"],
      [
       ["Detailed-routing violations", nz(N("sg.route"))],
       ["LVS errors", nz(N("sg.lvs"))],
       ["Setup / hold slack, worst of 9 corners", f"{N('ws.min')} / {N('wh.min')} ns"],
       ["DRC of final GDS (macro abstract)", nz(N("sg.drc"))],
       ["Antenna violations (pins / nets)", ant_cell],
       ["Max slew, typical / slow corner (pins)", (f"{N('slew.typ')} / {N('slew.slow')}", "warn")],
       [f"Max fanout (limit {N('fanout.limit')})", (N("fanout"), "warn")],
       ["Max capacitance, typical / slow corner", (f"{N('cap.typ')} / {N('cap.slow')}", "warn")],
      ],
      aligns=[L, R], row_h=Inches(0.42), size=13, head_size=12, mono_cols=(1,))
text(s, tx, Inches(5.5), SW - MARGIN - tx, Inches(1.0),
     [[("Not sign-off clean.", {"color": WARN, "bold": True, "size": 17})],
      f"At the slow corner {N('diode.n')} of the {N('slew.slow')} slew violations are pins of antenna diodes and "
      f"{N('diode.att')} more are the pins those diodes are attached to ({N('diode.share')} % together)."],
     size=12, color=MUTED, space_after=Pt(4))
text(s, MARGIN, Inches(6.5), Inches(6.5), Inches(0.4),
     [f"Routed layout, {N('die.w')} × {N('die.h')} mm die · LibreLane {N('ll.version')} · {N('clk.ns')} ns clock · macro left."],
     size=12, color=MUTED)
notes(s, f"The wrapper is routed with LibreLane {N('ll.version')} at a {N('clk.ns')} ns clock on a {N('die.mm2')} mm² die. "
      "Routing, LVS, timing in all nine corners and the DRC of the final GDS pass; antenna violations are "
      "zero. Maximum-slew, fanout and capacitance violations remain open. The macro is treated as verified "
      "IP in LVS and DRC. The smallest clock period that meets setup in every corner is "
      f"{N('period.min')} ns. Power is {N('power.mw')} mW at the typical corner (vectorless).")

# ============================ 17: timing per corner ============================
s = new_slide("Timing in every corner", 17)
trows = []
for pv, lab in (("ss", "ss, 100 °C, 1.60 V"), ("tt", "tt, 25 °C, 1.80 V"), ("ff", "ff, −40 °C, 1.95 V")):
    trows.append([lab] + [N(f"corner.{pv}.{k}") for k in ("setup", "hold", "ws", "rs", "wh")])
table(s, MARGIN, BODY_TOP, [3.3, 1.5, 1.5, 1.9, 1.9, 1.9],
      ["Process corner", "Setup", "Hold", "Macro write setup", "Macro read setup", "Macro write hold"], trows,
      aligns=[L, R, R, R, R, R], row_h=Inches(0.6), size=16, head_size=13, mono_cols=(1, 2, 3, 4, 5))
bullets(s, MARGIN, Inches(4.0), CONTENT_W, [
    "Worst slack in ns over the three parasitic extractions (min, nom, max); setup and hold are met in all nine corners.",
    f"Smallest clock period that meets setup in every corner: {N('period.min')} ns (target {N('clk.ns')} ns).",
    "The macro's timing model is analytical and exists for the typical corner only; it is used in every corner, "
    "so slack through the macro at the slow corner is optimistic.",
], size=15)
notes(s, "Each value is the worst over the three RC extractions. The write path into the macro is the "
      "tightest macro path at the slow corner; the half-cycle read path keeps at least "
      f"{N('macro.read.min')} ns. The macro liberty is the typical-corner model and is used in all corners.")

# ============================ 18: pipeline cost ============================
s = new_slide("Cost of the pipeline", 18)
if HAS_BIST:
    prow = [
        ["Layout clock period", f"{N('p1.clk.ns')} ns, macro not timed", f"{N('clk.ns')} ns, macro timed"],
        ["Worst setup slack, ns", N("p1.ws.min"), N("ws.min")],
        ["Cell area after synthesis, µm²", N("p1.area"), f"{N('area.total')} (+{N('area.pct')} %)"],
        ["Flip-flops", N("p1.ffs"), f"{N('area.ffs')} (+{N('ffs.pct')} %)"],
        ["Read latency, clock edges", "2", "3"],
        ["Self-repair of a faulty memory, cycles", N("pipe.old.rep"), f"{N('pipe.new.rep')} (+{N('pipe.rep.pct')} %)"],
        ["The same at the layout clock, ms", N("pipe.old.ms"), N("pipe.new.ms")],
    ]
    table(s, MARGIN, BODY_TOP, [5.0, 3.6, 3.5], ["16 partitions, 2 spare words", "First RTL (bfc05d1)", "Current RTL"], prow,
          aligns=[L, R, R], row_h=Inches(0.5), size=15, head_size=13, mono_cols=(1, 2))
    text(s, MARGIN, Inches(5.7), CONTENT_W, Inches(0.8),
         ["The allocator and the read path were pipelined to reach the 20 ns clock; the price is area, flip-flops, "
          "one more read edge and a longer self-repair."], size=14, color=MUTED)
else:
    text(s, MARGIN, BODY_TOP, CONTENT_W, Inches(1.0), [[(MISSING_BIST, {"color": WARN, "bold": True})]], size=20)
notes(s, "The first RTL, commit bfc05d1, was laid out at a slower clock without timing the macro. The current "
      "RTL has pipeline registers in the allocator and in the read path; the table gives the cost in area, "
      "flip-flops, read latency and self-repair time.")

# ============================ 19: test time ============================
s = new_slide("Test time", 19)
if HAS_BIST:
    trow = [[str(p), N(f"tt.clean.p{p}"), N(f"tt.rep.p{p}"), N(f"tt.unrep.p{p}"), N(f"tt.ms.p{p}")] for p in (4, 8, 16)]
    table(s, MARGIN, BODY_TOP, [1.6, 2.4, 2.8, 2.4, 2.8],
          ["P", "Fault-free", "Faulty, repairable", "Unrepairable", f"Repairable, ms at {N('clk.ns')} ns"], trow,
          aligns=[R, R, R, R, R], row_h=Inches(0.55), size=16, head_size=13, mono_cols=(1, 2, 3, 4))
    bullets(s, MARGIN, Inches(3.9), CONTENT_W, [
        "Clock periods from the one in which bist_start is sampled until bist_done is high (256 × 24, six backgrounds, R = 2).",
        "A fault-free memory skips the second pass; an unrepairable one stops after the analysis.",
    ], size=16)
else:
    text(s, MARGIN, BODY_TOP, CONTENT_W, Inches(1.0), [[(MISSING_BIST, {"color": WARN, "bold": True})]], size=20)
notes(s, "A fault-free memory goes from the analysis straight to the verification march because the second "
      "pass, which programs the steering table and the spare words, has nothing to do; a memory the budget "
      "cannot repair stops after the analysis.")

# ============================ 20: two options and a macro check ============================
s = new_slide("Two options and a macro check", 20)
table(s, MARGIN, BODY_TOP + Inches(0.1), [4.1, 2.5, 2.5],
      ["", "Options off (p10_c1)", "Options on (p12_c6)"],
      [
       ["Self-test cycles (fault-free / 11-fault die / longest)",
        f"{N('opt.bt.clean.base')} / {N('opt.bt.die.base')} / {N('opt.bt.max.base')}",
        f"{N('opt.bt.clean.opt')} / {N('opt.bt.die.opt')} / {N('opt.bt.max.opt')}"],
       ["Power after self-test, mW (idle / traffic)",
        f"{N('opt.pw.idle.base')} / {N('opt.pw.active.base')}",
        f"{N('opt.pw.idle.opt')} / {N('opt.pw.active.opt')}"],
       ["Read-path hold slack, ns (PDK model → simulated macro timing)",
        f"{N('sp.rh.pdk.base')} → {N('sp.rh.base')}", f"{N('sp.rh.pdk.opt')} → {N('sp.rh.opt')}"],
      ],
      aligns=[L, R, R], row_h=Inches(0.55), size=13, head_size=12, mono_cols=(1, 2))
_pw_png = ROOT / "thesis" / "fig" / "c5_power_vcd.png"
if _pw_png.is_file():
    pic(s, _pw_png, MARGIN + Inches(9.4), BODY_TOP + Inches(0.1), SW - MARGIN - (MARGIN + Inches(9.4)), Inches(3.4))
text(s, MARGIN, Inches(6.4), CONTENT_W, Inches(0.6),
     ["Options are off by default; both techniques are standard. Power from gate-level simulated activity. "
      "The layout with the options is not sign-off clean."],
     size=12, color=MUTED)
notes(s, "Two elaboration parameters, both off by default: skipping fault-free partitions shortens the "
      "self-test, and clock gating removes about three fifths of the power after the test (from simulated activity). The routed "
      "layout with the options meets setup and hold in all nine corners but keeps slew and fanout "
      "violations, so it is not sign-off clean. The simulated macro timing revealed a hold constraint "
      "the PDK model does not contain.")

# ============================ 21: limitations ============================
s = new_slide("Limitations", 21)
lim = [
    "There is no silicon.",
    "The memory is small (8 kbit); defect mixes and the soft-error rate are assumptions.",
    "Spares are fault-free in the Monte Carlo study (hardware handles faulty spare columns).",
    "Upsets that flip two bits of one word enter only as a sensitivity parameter; the soft-error rate is from the literature, not measured.",
    "ECC-first baselines were built from published descriptions.",
    "Not sign-off clean: slew, fanout and capacitance violations remain; macro timing is typical-corner only.",
    f"TRIAD-M: one word width, power-of-two address space, sequential BIST; its layout closes at {N('ml.clk.ns')} ns, not {N('clk.ns')} ns.",
]
if HAS_WINDOW:
    lim.append(f"In the RTL of the first layout run p4_ll8, 7-bit counters wrapped for 128-word partitions ({N('w128.bad')} of {N('w128.maps')} maps); "
               f"widened since (already wide in p5_m3, p6_l2 and the current p10_c1), {N('w128.fixed')} mismatches.")
lim.append("The proofs have not been reviewed by a second person.")
lim.append("In-field and lifetime results: simulation and a model with assumed rates; no re-steering of spare columns in the field.")
lim.append("RISC-V demonstration: RTL simulation with a behavioural memory, not placed and routed.")
FM = list(csv.DictReader(open(ROOT / "results" / "verification" / "rtl_fault_models.csv", encoding="utf-8")))
_oth = [int(r["over_budget"]) for r in FM if r["fault_class"].endswith("_other") and r["fault_class"].startswith("cf_") and r["K"] == "0"]
lim.append("The audit runs one raw March pass with one background: a fault that neither it nor the verification pass "
           "sensitises is not counted; there is no re-allocation after the audit.")
lim.append("The audit costs area and margin in the two larger systems: the TRIAD-M layout closes with 0.03 ns of "
           "worst setup slack at 21 ns on a die widened by 40 um (the original width crashes the pinned OpenROAD), and the "
           "TRIAD-L layout holds the 20 ns clock of the core only with a registered ECC-word store, on a die 120 um "
           "taller: combinationally the store cone misses setup at 20 ns by 0.33-0.70 ns.")
bullets(s, MARGIN, BODY_TOP, CONTENT_W, lim, size=13)
notes(s, "The results are simulations on assumed defect mixes, not silicon measurements, and the memory is only "
      "8 kbit. The layout is not sign-off clean. The allocator is verified for partitions of at most 64 words.")

# ============================ 22: conclusion ============================
s = new_slide("Conclusion", 22)
bullets(s, MARGIN, BODY_TOP, CONTENT_W, [
    "Built: an exact on-chip allocator for spare words, partition-steered spare columns and a budgeted ECC, wrapped around an unmodified OpenRAM macro, RTL to GDS in sky130.",
    f"Numbers: {N('n90.dl.R2.K0.TD')} → {N('n90.dl.R2.K8.P16')} defects at 90 % repair (DATE'06 matrix, K = 8, 16 partitions); "
    "the benefit depends on the defect mix — large for cells and clusters, small for lines.",
    "Extensions on the same core: three memories with pooled spare words; in-field scrubbing and promotion; a RISC-V core running from the repaired memory.",
    ("github.com/hieuminhvo250221-del/triad-bisr", "mono"),
    ("hieuminhvo250221-del.github.io/triad-bisr", "mono"),
    ("Code: MIT. Text, figures and data: CC BY 4.0.", "muted"),
], size=17)
notes(s, "Treating ECC as a budgeted repair resource and steering spare columns per partition lets a small "
      "on-chip allocator stay exact, and lets the designer cap the soft-error cost of repair. The benefit "
      "depends on the defect mix. The complete design, models, results and this deck's sources are in the "
      "repository and on the project site.")


# ============================ backup: why not simply add more spares or ECC ============================
s = new_slide("Why not simply add more spares or more ECC?", 0)
_n90 = list(csv.DictReader(open(ROOT / "results" / "explore" / "resource_n90.csv", encoding="utf-8")))
_cost = {(r["resource"], int(r["value"])): r for r in csv.DictReader(open(ROOT / "results" / "explore" / "resource_cost.csv", encoding="utf-8"))}
_rsw = {int(r["r"]): r for r in csv.DictReader(open(ROOT / "results" / "ppa" / "synth_r_sweep.csv", encoding="utf-8"))}
_trials = {r["trials"] for r in _n90}
assert len(_trials) == 1, _trials


def _n90v(mix, R_, S_, K_=8):
    hit = [x["n90"] for x in _n90 if x["mix"] == mix and x["P"] == "16" and x["R"] == str(R_) and x["S"] == str(S_) and x["K"] == str(K_)]
    assert len(hit) == 1, (mix, R_, S_)
    return ">30" if hit[0] == "inf" else f"{float(hit[0]):.2f}"


rows_a = []
for S_ in range(5):
    c = _cost["S", S_]
    rows_a.append([f"S = {S_}  (R = 2)", _n90v("oehler_d2", 2, S_), _n90v("date06_logic", 2, S_),
                   f"{int(c['column_sets']):,} column sets, {c['physical_bits']} bits" + ("" if c["fits_macro"] == "1" else "  (macro: 32)")])
for R_ in (0, 1, 2, 4, 8):
    rows_a.append([f"R = {R_}  (S = 2)", _n90v("oehler_d2", R_, 2), _n90v("date06_logic", R_, 2),
                   f"logic {int(_rsw[R_]['total_um2']):,} µm²" if R_ in _rsw else "–"])
table(s, MARGIN, BODY_TOP, [3.0, 2.0, 2.0, 4.9], ["Resource", "Öhler d2", "DATE'06", "Cost"], rows_a,
      aligns=[L, R, R, L], row_h=Inches(0.33), size=13, head_size=11)
text(s, MARGIN, Inches(5.85), CONTENT_W, Inches(0.3),
     [f"Defects tolerated at 90 % repair, 16 partitions, K = 8; {_trials.pop()} maps per point; rows with S ≠ 2 are model results, the hardware has S = 2 and the macro 32 bits."],
     size=11, color=MUTED)
text(s, MARGIN, Inches(6.25), CONTENT_W, Inches(0.4),
     ["With line defects only spare words still help; without them steered columns do, but S = 3 does not fit the macro."], size=14, color=ACCENT)
notes(s, "Each resource repairs one kind of fault, the gain saturates, and each has its own price. The columns are model results for S other than 2.")

# ============================ backup: faults beyond stuck-at ============================
s = new_slide("Faults beyond stuck-at", 0)
GROUPS = [("Stuck-at and transition", lambda c: c in ("stuck_at", "transition")),
          ("Coupling inside a word or a partition", lambda c: c.startswith("cf_") and not c.endswith("_other")),
          ("Coupling across partitions", lambda c: c.startswith("cf_") and c.endswith("_other")),
          ("Address decoder (alias)", lambda c: c.startswith("alias_"))]
rows_b, tot = [], 0
for name, f in GROUPS:
    rs = [r for r in FM if f(r["fault_class"])]
    tot += sum(int(r["dies"]) for r in rs)
    rows_b.append([name, f"{sum(int(r['dies']) for r in rs):,}", f"{sum(int(r['clean_pass']) + int(r['repaired']) for r in rs):,}",
                   f"{sum(int(r['rejected_1']) + int(r['rejected_2']) for r in rs):,}", f"{sum(int(r['escape']) for r in rs):,}",
                   f"{sum(int(r['over_budget']) for r in rs if r['K'] == '0'):,}"])
assert tot == sum(int(r["dies"]) for r in FM) and not sum(int(r["mismatches"]) for r in csv.DictReader(open(ROOT / "results" / "verification" / "rtl_fault_models.csv", encoding="utf-8")))
table(s, MARGIN, BODY_TOP, [3.9, 1.0, 2.2, 1.4, 2.0, 1.7], ["Fault class", "Dies", "Repaired or passed", "Rejected", "Wrong data after pass", "Over budget, K=0"],
      rows_b, aligns=[L, R, R, R, R, R], row_h=Inches(0.5), size=15, head_size=11)
text(s, MARGIN, Inches(4.5), CONTENT_W, Inches(0.4),
     [f"{tot:,} dies, RTL equal to the functional reference on all; no wrong data after a passing test."], size=15)
text(s, MARGIN, Inches(5.1), CONTENT_W, Inches(0.8),
     ["Before the audit, 102–175 of 300 dies with inter-partition coupling passed at K = 0 over the budget; "
      "with it they are rejected (231–296 of 300) or pass within the budget at K = 8 (226–297 with unplanned words). "
      "Escape, leak, over budget: 0 in every row."],
     size=14, color=ACCENT)
notes(s, "Experiment E4: transition, coupling and address-alias faults injected in the simulation memory, 300 dies per class and per K, RTL compared with the functional model of the same faults. Since phase 10 the budget audit counts every word that relies on the ECC; the inter-partition coupling gap is closed.")

ds = new_slide(None, 0)
text(ds, MARGIN, Inches(3.0), CONTENT_W, Inches(1.0), ["Backup"], font=TITLE_F, size=44, color=MUTED)
TITLES[ds.slide_id] = "Backup"

MAIN = ["title", "The problem", "What is new and what is not", "Formulation", "What can be proved", "Architecture",
        "Three passes and an audit", "Why partitions", "Repair rate", "Reliability cost", "Verification", "Physical design",
        "Pooled against independent spare words", "In-field repair: scrub, classify, promote",
        "Lifetime: which policy removes the risk?", "A RISC-V core on the repaired memory", "Limitations", "Conclusion"]
BACKUP = ["Backup", "What exists, what is added", "Mechanised in Lean 4", "Evaluation setup", "Against autoMBIST",
          "Timing in every corner", "Cost of the pipeline", "Test time", "Two options and a macro check", "Several memories behind one analyser",
          "Three-memory layout", "Why not simply add more spares or more ECC?", "Faults beyond stuck-at"]
ORDER = MAIN + BACKUP
by_title = {t: i for i, t in TITLES.items()}
if sorted(ORDER) != sorted(by_title) or len(by_title) != len(TITLES):
    raise SystemExit(f"build_slides: slide order does not match the slides: {sorted(set(by_title) ^ set(ORDER))}")
lst = prs.slides._sldIdLst
elems = {int(e.get("id")): e for e in lst}
for e in list(lst):
    lst.remove(e)
for t in ORDER:
    lst.append(elems[by_title[t]])
for n, sl in enumerate(prs.slides, 1):   # footer numbers follow the final order
    for sh in sl.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip().isdigit() and sh.left > SW // 2 and sh.top > SH - Inches(0.5):
            sh.text_frame.paragraphs[0].runs[0].text = str(n)

prs.save(OUT)
print(f"wrote {OUT}")
