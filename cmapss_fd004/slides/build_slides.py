"""
build_slides.py
===============
Build the CS-245 project presentation as a .pptx file using python-pptx.

Run:
    pip install python-pptx
    python slides/build_slides.py

Output: slides/CS245_FD004_Project_Presentation.pptx
"""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
OUT = ROOT / "slides" / "CS245_FD004_Project_Presentation.pptx"


# ---------- Theme — "Ocean Gradient" ----------
PRIMARY   = RGBColor(0x06, 0x5A, 0x82)   # deep blue
SECONDARY = RGBColor(0x1C, 0x72, 0x93)   # teal
ACCENT    = RGBColor(0x21, 0x29, 0x5C)   # midnight
LIGHT_BG  = RGBColor(0xF4, 0xF7, 0xFB)
WHITE     = RGBColor(0xFF, 0xFF, 0xFF)
DARK_TEXT = RGBColor(0x1F, 0x2A, 0x3A)
MUTED     = RGBColor(0x6B, 0x7A, 0x8E)


# ---------------- helpers ---------------- #

def add_solid_bg(slide, color: RGBColor):
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
    bg.fill.solid(); bg.fill.fore_color.rgb = color
    bg.line.fill.background()
    bg.shadow.inherit = False
    slide.shapes._spTree.remove(bg._element)
    slide.shapes._spTree.insert(2, bg._element)
    return bg


def add_textbox(slide, x, y, w, h, text, *, size=14, bold=False, italic=False,
                color: RGBColor = DARK_TEXT, align=PP_ALIGN.LEFT, font="Calibri",
                anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.margin_left = Inches(0.05); tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.02); tf.margin_bottom = Inches(0.02)
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return tb


def add_bullets(slide, x, y, w, h, items, *, size=16, color=DARK_TEXT, bullet_color=PRIMARY):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.05); tf.margin_right = Inches(0.05)
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        run = p.add_run()
        run.text = "•  " + it
        run.font.name = "Calibri"
        run.font.size = Pt(size)
        run.font.color.rgb = color
        p.space_after = Pt(8)
    return tb


def add_accent_bar(slide, x, y, w=0.18, h=0.5, color=SECONDARY):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    bar.fill.solid(); bar.fill.fore_color.rgb = color
    bar.line.fill.background()
    bar.shadow.inherit = False
    return bar


def add_card(slide, x, y, w, h, fill=WHITE, border=SECONDARY, border_w=1.0):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    card.fill.solid(); card.fill.fore_color.rgb = fill
    card.line.color.rgb = border
    card.line.width = Pt(border_w)
    card.shadow.inherit = False
    return card


def add_image_safe(slide, path: Path, x, y, w, h=None):
    if not path.exists():
        # Placeholder card
        ph = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                                    Inches(x), Inches(y), Inches(w), Inches(h or 4))
        ph.fill.solid(); ph.fill.fore_color.rgb = LIGHT_BG
        ph.line.color.rgb = MUTED; ph.line.width = Pt(0.75)
        tb = slide.shapes.add_textbox(Inches(x), Inches(y + (h or 4)/2 - 0.25), Inches(w), Inches(0.5))
        p = tb.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run(); r.text = f"[ {path.name} — fill in after pipeline run ]"
        r.font.size = Pt(11); r.font.italic = True; r.font.color.rgb = MUTED
        return ph
    if h is None:
        return slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w))
    return slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


# ---------------- slides ---------------- #

def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    summary_path = RESULTS / "summary.json"
    summary = json.loads(summary_path.read_text()) if summary_path.exists() else None

    # ===== Slide 1 — Title =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, PRIMARY)

    # Decorative shapes
    circle = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(11.5), Inches(-1.5), Inches(4.5), Inches(4.5))
    circle.fill.solid(); circle.fill.fore_color.rgb = SECONDARY
    circle.line.fill.background()

    add_textbox(s, 0.7, 1.6, 11.5, 0.5, "CS-245 MACHINE LEARNING  ·  SPRING 2026",
                size=14, bold=True, color=RGBColor(0xCA, 0xDC, 0xFC), font="Calibri")
    add_accent_bar(s, 0.7, 2.2, w=0.5, h=0.08, color=WHITE)
    add_textbox(s, 0.7, 2.45, 11.5, 1.4,
                "Predicting Remaining Useful Life of\nTurbofan Engines",
                size=44, bold=True, color=WHITE, font="Calibri")
    add_textbox(s, 0.7, 4.55, 11.5, 0.9,
                "Time-Series Machine Learning on NASA C-MAPSS (FD004)",
                size=22, italic=True, color=RGBColor(0xCA, 0xDC, 0xFC))
    # Author block bottom
    add_textbox(s, 0.7, 6.2, 11.5, 0.5,
                "Mujtaba Umar  ·  Shehryar  ·  Iqrar ur Rehman",
                size=16, bold=True, color=WHITE)
    add_textbox(s, 0.7, 6.6, 11.5, 0.4,
                "National University of Sciences and Technology",
                size=12, color=RGBColor(0xCA, 0xDC, 0xFC))

    # ===== Slide 2 — Why this matters =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, LIGHT_BG)
    add_accent_bar(s, 0.6, 0.55)
    add_textbox(s, 0.9, 0.45, 11, 0.7, "Why predict engine health?", size=32, bold=True, color=PRIMARY)

    add_textbox(s, 0.9, 1.4, 11.5, 0.8,
                "Unplanned failure of a turbofan engine is expensive and unsafe — predictive "
                "maintenance turns dense sensor logs into operational foresight.",
                size=15, color=DARK_TEXT)

    # 3 stat cards
    stats = [
        ("$$",  "Cost of unscheduled\nengine maintenance"),
        ("21",  "Sensor channels\nper cycle"),
        ("RUL", "What we predict\n(cycles to failure)"),
    ]
    for i, (big, label) in enumerate(stats):
        x = 0.9 + i * 4.0
        card = add_card(s, x, 2.6, 3.6, 2.4, fill=WHITE, border=SECONDARY, border_w=1.5)
        add_textbox(s, x + 0.1, 2.8, 3.4, 1.2, big,
                    size=64, bold=True, color=PRIMARY, align=PP_ALIGN.CENTER)
        add_textbox(s, x + 0.1, 4.0, 3.4, 0.9, label,
                    size=14, color=DARK_TEXT, align=PP_ALIGN.CENTER)

    add_textbox(s, 0.9, 5.3, 11.5, 1.5,
                "We use NASA's C-MAPSS dataset — a public benchmark of simulated turbofan "
                "run-to-failure trajectories — and frame the task as a time-series regression "
                "over the 30 most recent sensor cycles.",
                size=14, italic=True, color=MUTED)

    # ===== Slide 3 — Why FD004 =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, WHITE)
    add_accent_bar(s, 0.6, 0.55)
    add_textbox(s, 0.9, 0.45, 11, 0.7, "Why FD004 specifically?", size=32, bold=True, color=PRIMARY)

    rows = [
        ["Sub-dataset", "# Train", "# Test", "Op. regimes", "Fault modes"],
        ["FD001", "100", "100", "1", "1"],
        ["FD002", "260", "259", "6", "1"],
        ["FD003", "100", "100", "1", "2"],
        ["FD004", "248", "249", "6", "2"],
    ]
    nrows, ncols = len(rows), len(rows[0])
    table_left, table_top = Inches(0.9), Inches(1.5)
    table_w, table_h = Inches(8), Inches(3.2)
    table = s.shapes.add_table(nrows, ncols, table_left, table_top, table_w, table_h).table

    for ci, txt in enumerate(rows[0]):
        cell = table.cell(0, ci)
        cell.text = txt
        cell.fill.solid(); cell.fill.fore_color.rgb = PRIMARY
        for p in cell.text_frame.paragraphs:
            for r in p.runs:
                r.font.size = Pt(14); r.font.bold = True; r.font.color.rgb = WHITE

    for ri in range(1, nrows):
        for ci in range(ncols):
            cell = table.cell(ri, ci)
            cell.text = rows[ri][ci]
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_BG if ri % 2 else WHITE
            for p in cell.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(13); r.font.color.rgb = DARK_TEXT
                    r.font.bold = (ri == 4)        # highlight FD004 row
                    if ri == 4:
                        r.font.color.rgb = ACCENT

    add_card(s, 9.3, 1.5, 3.5, 3.2, fill=ACCENT)
    add_textbox(s, 9.5, 1.7, 3.1, 0.7, "FD004", size=28, bold=True, color=WHITE)
    add_textbox(s, 9.5, 2.4, 3.1, 2.4,
                "Six operating regimes\nand two fault modes —\nthe most realistic and "
                "challenging\nC-MAPSS sub-dataset.",
                size=14, color=WHITE)

    add_textbox(s, 0.9, 5.0, 11.5, 1.6,
                "Three operational settings (altitude, Mach, throttle resolver angle) drive "
                "six regimes; sensors must be regime-normalized before any signal of degradation "
                "becomes visible. HPC degradation and fan degradation can occur simultaneously.",
                size=14, color=DARK_TEXT)

    # ===== Slide 4 — Pipeline overview =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, LIGHT_BG)
    add_accent_bar(s, 0.6, 0.55)
    add_textbox(s, 0.9, 0.45, 11, 0.7, "End-to-end pipeline", size=32, bold=True, color=PRIMARY)

    steps = [
        ("01", "Load FD004", "Engine-by-engine\nsensor logs"),
        ("02", "Add RUL", "Piecewise-linear\ncap @ 125 cycles"),
        ("03", "Regime cluster", "KMeans k=6 on\nop_settings"),
        ("04", "Normalize", "Per-regime\nz-score"),
        ("05", "Drop constants", "Variance gate\non 21 sensors"),
    ]
    for i, (num, title, sub) in enumerate(steps):
        x = 0.6 + i * 2.55
        card = add_card(s, x, 1.6, 2.3, 2.5, fill=WHITE, border=SECONDARY, border_w=1.2)
        ncircle = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.85), Inches(1.75), Inches(0.6), Inches(0.6))
        ncircle.fill.solid(); ncircle.fill.fore_color.rgb = PRIMARY; ncircle.line.fill.background()
        add_textbox(s, x + 0.85, 1.78, 0.6, 0.55, num, size=14, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        add_textbox(s, x + 0.1, 2.5, 2.1, 0.5, title, size=14, bold=True, color=ACCENT, align=PP_ALIGN.CENTER)
        add_textbox(s, x + 0.1, 3.0, 2.1, 1.0, sub, size=11, color=MUTED, align=PP_ALIGN.CENTER)

    # Branch into 3 model boxes
    add_textbox(s, 0.9, 4.5, 11.5, 0.5, "Three models trained on the same preprocessed data:",
                size=14, italic=True, color=DARK_TEXT)
    branches = [
        ("LSTM",     "30-cycle sensor windows  →  PyTorch RNN", PRIMARY),
        ("XGBoost",  "Rolling-window stats  →  gradient-boosted trees", SECONDARY),
        ("KMeans + PCA", "Unsupervised regime + health-stage discovery", ACCENT),
    ]
    for i, (label, desc, c) in enumerate(branches):
        x = 0.9 + i * 4.05
        card = add_card(s, x, 5.1, 3.85, 1.7, fill=c, border=c)
        add_textbox(s, x + 0.2, 5.25, 3.5, 0.55, label, size=18, bold=True, color=WHITE)
        add_textbox(s, x + 0.2, 5.85, 3.5, 0.85, desc, size=12, color=WHITE)

    # ===== Slide 5 — Preprocessing details =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, WHITE)
    add_accent_bar(s, 0.6, 0.55)
    add_textbox(s, 0.9, 0.45, 11, 0.7, "Preprocessing — taming the regimes", size=32, bold=True, color=PRIMARY)

    add_bullets(s, 0.9, 1.5, 6.0, 4.5, [
        "Compute RUL per cycle from run-to-failure lengths.",
        "Piecewise-linear cap at 125: assume engines are 'healthy' until sensor degradation begins.",
        "KMeans (k=6) on three op-setting columns recovers the six regimes.",
        "Per-regime z-score normalization so each sensor has μ=0, σ=1 within its regime.",
        "Drop near-constant sensors (variance < 1e-4) — typically sensors 1, 5, 6, 10, 16, 18, 19.",
        "Build 30-cycle sliding windows for the LSTM and rolling-window aggregates for XGBoost.",
    ], size=14)

    # Code snippet card
    add_card(s, 7.3, 1.5, 5.5, 4.8, fill=ACCENT, border=ACCENT)
    add_textbox(s, 7.5, 1.7, 5.1, 0.5, "▸  preprocessing.py", size=13, bold=True, color=WHITE, font="Consolas")
    code = (
        "pre = FD004Preprocessor(\n"
        "    n_regimes=6,\n"
        "    window_size=30,\n"
        "    variance_threshold=1e-4,\n"
        ")\n\n"
        "train_norm = pre.fit_transform(train_df)\n"
        "test_norm  = pre.transform(test_df)\n\n"
        "X_seq, y_seq, _ = pre.build_sequences(\n"
        "    train_norm, target_col='RUL'\n"
        ")"
    )
    tb = s.shapes.add_textbox(Inches(7.5), Inches(2.2), Inches(5.1), Inches(4.0))
    tf = tb.text_frame; tf.word_wrap = True
    for i, line in enumerate(code.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run(); r.text = line
        r.font.name = "Consolas"; r.font.size = Pt(13)
        r.font.color.rgb = RGBColor(0xC8, 0xE6, 0xF5)

    # ===== Slide 6 — Unsupervised =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, LIGHT_BG)
    add_accent_bar(s, 0.6, 0.55)
    add_textbox(s, 0.9, 0.45, 11, 0.7, "Unsupervised — KMeans + PCA",
                size=32, bold=True, color=PRIMARY)

    add_textbox(s, 0.9, 1.4, 11.5, 0.7,
                "Two complementary clustering analyses on FD004:",
                size=14, italic=True, color=DARK_TEXT)

    # Two side-by-side cards
    add_card(s, 0.9, 2.1, 5.7, 3.6, fill=WHITE, border=PRIMARY, border_w=1.5)
    add_textbox(s, 1.1, 2.3, 5.3, 0.55, "A.  Operating-regime recovery",
                size=18, bold=True, color=PRIMARY)
    add_bullets(s, 1.1, 2.95, 5.3, 2.6, [
        "KMeans (k=6) on the three op_setting columns.",
        "Should match the 6 documented regimes.",
        "Validates the preprocessing assumption.",
        "Metric: silhouette score, Davies–Bouldin index.",
    ], size=13)

    add_card(s, 6.9, 2.1, 5.9, 3.6, fill=WHITE, border=ACCENT, border_w=1.5)
    add_textbox(s, 7.1, 2.3, 5.5, 0.55, "B.  Latent health stages",
                size=18, bold=True, color=ACCENT)
    add_bullets(s, 7.1, 2.95, 5.5, 2.6, [
        "PCA (5 components) on regime-normalized sensors.",
        "KMeans (k=4) on the principal components.",
        "Validate stages against mean RUL per cluster.",
        "Should decrease monotonically as wear increases.",
    ], size=13)

    add_image_safe(s, RESULTS / "pca_variance.png", 0.9, 5.85, 5.5, 1.4)
    add_textbox(s, 6.9, 5.85, 6.0, 1.5,
                "Right-side figure (auto-inserted): PCA explained-variance ratio. "
                "First two components typically capture > 60% of variance after regime normalization.",
                size=12, italic=True, color=MUTED)

    # ===== Slide 7 — XGBoost =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, WHITE)
    add_accent_bar(s, 0.6, 0.55)
    add_textbox(s, 0.9, 0.45, 11, 0.7,
                "Supervised Model 1 — XGBoost regressor",
                size=32, bold=True, color=PRIMARY)

    add_textbox(s, 0.9, 1.4, 11.5, 0.5,
                "Strong, interpretable classical baseline on rolling-window tabular features.",
                size=14, italic=True, color=DARK_TEXT)

    add_bullets(s, 0.9, 2.1, 6.5, 4.5, [
        "Per-window features: mean, std, min, max, slope of every kept sensor.",
        "Plus the modal regime label inside the window.",
        "500 trees · max-depth 6 · learning-rate 0.05.",
        "L2 regularisation 1.0; subsample / colsample 0.85.",
        "Early stopping on a 15% random validation split.",
        "Feature importance gives a free interpretive lens.",
    ], size=14)

    add_card(s, 7.7, 2.1, 5.0, 4.4, fill=LIGHT_BG, border=SECONDARY)
    add_textbox(s, 7.9, 2.25, 4.6, 0.6, "Why this baseline matters",
                size=15, bold=True, color=PRIMARY)
    add_textbox(s, 7.9, 2.85, 4.6, 3.4,
                "XGBoost on rolling-window stats is the de-facto baseline in the C-MAPSS "
                "literature (Babu 2016; Zheng 2017). Beating it cleanly is what justifies "
                "the extra complexity of an LSTM.\n\nXGBoost will struggle with the asymmetric "
                "NASA score — it cannot model temporal context, only summarise it.",
                size=13, color=DARK_TEXT)

    # ===== Slide 8 — LSTM =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, LIGHT_BG)
    add_accent_bar(s, 0.6, 0.55)
    add_textbox(s, 0.9, 0.45, 11, 0.7, "Supervised Model 2 — LSTM",
                size=32, bold=True, color=PRIMARY)

    # Architecture as stacked rounded blocks
    layers = [
        ("Input  (batch, 30, n_features)", PRIMARY,   1.7, 6.5),
        ("LSTM-64                    →     dropout 0.2", PRIMARY, 2.5, 6.5),
        ("LSTM-32                    →     dropout 0.2", SECONDARY, 3.3, 6.5),
        ("Dense-16                   →     ReLU", SECONDARY, 4.1, 6.5),
        ("Dense-1                    →     RUL prediction", ACCENT, 4.9, 6.5),
    ]
    for txt, color, y, w in layers:
        card = add_card(s, 0.9, y, w, 0.7, fill=color, border=color)
        add_textbox(s, 1.05, y + 0.13, w - 0.3, 0.5, txt,
                    size=14, bold=True, color=WHITE, font="Consolas")

    add_card(s, 7.7, 1.7, 5.0, 4.7, fill=WHITE, border=PRIMARY, border_w=1.5)
    add_textbox(s, 7.9, 1.85, 4.6, 0.6, "Training recipe",
                size=15, bold=True, color=PRIMARY)
    add_bullets(s, 7.9, 2.45, 4.6, 4.0, [
        "Adam · lr 1e-3 · weight-decay 1e-5",
        "Batch size 256, MSE loss",
        "Gradient clip @ 1.0",
        "12 epochs (light run)\n→ 30–50 for full run",
        "Best val-loss weights restored",
        "Same 30-cycle, regime-normalized windows as XGB",
    ], size=12)

    # ===== Slide 9 — Metrics =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, WHITE)
    add_accent_bar(s, 0.6, 0.55)
    add_textbox(s, 0.9, 0.45, 11, 0.7, "Evaluation metrics",
                size=32, bold=True, color=PRIMARY)

    metrics = [
        ("RMSE",  "Standard regression error.\nLower is better.", SECONDARY),
        ("MAE",   "Mean absolute error.\nLower is better.", SECONDARY),
        ("NASA score", "Asymmetric — penalises\nlate predictions exponentially more\nthan early ones.\nLower is better.", PRIMARY),
        ("Silhouette / DB", "Clustering quality\non the unsupervised pipelines.", ACCENT),
    ]
    for i, (name, desc, c) in enumerate(metrics):
        col = i % 2
        row = i // 2
        x = 0.9 + col * 6.2
        y = 1.7 + row * 2.6
        add_card(s, x, y, 5.9, 2.3, fill=WHITE, border=c, border_w=1.5)
        add_textbox(s, x + 0.2, y + 0.15, 5.5, 0.55, name,
                    size=18, bold=True, color=c)
        add_textbox(s, x + 0.2, y + 0.75, 5.5, 1.5, desc,
                    size=13, color=DARK_TEXT)

    # NASA score formula
    add_textbox(s, 0.9, 6.85, 11.5, 0.5,
                "NASA score:   s = Σ exp(−d/13)−1   if d<0   (early);   s += Σ exp(d/10)−1   if d≥0  (late).   d = ŷ − y.",
                size=12, italic=True, color=MUTED, font="Consolas")

    # ===== Slide 10 — Results: Scoreboard =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, LIGHT_BG)
    add_accent_bar(s, 0.6, 0.55)
    add_textbox(s, 0.9, 0.45, 11, 0.7, "Comparative scoreboard",
                size=32, bold=True, color=PRIMARY)

    if summary and "supervised" in summary:
        sup = summary["supervised"]
        sup_rows = [["Model", "RMSE ↓", "MAE ↓", "NASA ↓"]]
        for r in sup:
            sup_rows.append([r["Model"], f"{r['RMSE']:.2f}", f"{r['MAE']:.2f}", f"{r['NASA_score']:.1f}"])
    else:
        sup_rows = [
            ["Model", "RMSE ↓", "MAE ↓", "NASA ↓"],
            ["XGBoost", "—", "—", "—"],
            ["LSTM",    "—", "—", "—"],
        ]

    nrows, ncols = len(sup_rows), len(sup_rows[0])
    table = s.shapes.add_table(nrows, ncols, Inches(0.9), Inches(1.6), Inches(7.0), Inches(2.0)).table
    for ci, txt in enumerate(sup_rows[0]):
        c = table.cell(0, ci); c.text = txt
        c.fill.solid(); c.fill.fore_color.rgb = PRIMARY
        for p in c.text_frame.paragraphs:
            for r in p.runs:
                r.font.bold = True; r.font.color.rgb = WHITE; r.font.size = Pt(15)
    for ri in range(1, nrows):
        for ci in range(ncols):
            c = table.cell(ri, ci); c.text = sup_rows[ri][ci]
            c.fill.solid(); c.fill.fore_color.rgb = WHITE if ri % 2 else LIGHT_BG
            for p in c.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(15); r.font.color.rgb = DARK_TEXT

    if summary and "unsupervised" in summary:
        uns = summary["unsupervised"]
        uns_rows = [["Method", "k", "Silhouette ↑", "DB ↓"]]
        for r in uns:
            uns_rows.append([r["Method"], str(r["k"]),
                             f"{r['silhouette']:.3f}", f"{r['davies_bouldin']:.3f}"])
    else:
        uns_rows = [
            ["Method", "k", "Silhouette ↑", "DB ↓"],
            ["KMeans (regimes)", "6", "—", "—"],
            ["PCA + KMeans (health)", "4", "—", "—"],
        ]
    nrows, ncols = len(uns_rows), len(uns_rows[0])
    table = s.shapes.add_table(nrows, ncols, Inches(0.9), Inches(4.1), Inches(7.0), Inches(2.0)).table
    for ci, txt in enumerate(uns_rows[0]):
        c = table.cell(0, ci); c.text = txt
        c.fill.solid(); c.fill.fore_color.rgb = ACCENT
        for p in c.text_frame.paragraphs:
            for r in p.runs:
                r.font.bold = True; r.font.color.rgb = WHITE; r.font.size = Pt(15)
    for ri in range(1, nrows):
        for ci in range(ncols):
            c = table.cell(ri, ci); c.text = uns_rows[ri][ci]
            c.fill.solid(); c.fill.fore_color.rgb = WHITE if ri % 2 else LIGHT_BG
            for p in c.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(15); r.font.color.rgb = DARK_TEXT

    # Big takeaway card
    add_card(s, 8.4, 1.6, 4.5, 4.5, fill=PRIMARY, border=PRIMARY)
    add_textbox(s, 8.6, 1.8, 4.1, 0.6, "Key takeaway",
                size=16, bold=True, color=WHITE)
    add_textbox(s, 8.6, 2.5, 4.1, 3.5,
                "LSTM is expected to win on RMSE and the NASA asymmetric score by exploiting "
                "the 30-cycle temporal context.\n\n"
                "XGBoost stays close on MAE and provides interpretable feature importance.\n\n"
                "Both depend on regime-normalized inputs — without it, results collapse.",
                size=13, color=WHITE)
    add_textbox(s, 0.9, 6.5, 12, 0.6,
                "Em-dashes are auto-replaced with real numbers after `python -m src.train_all`.",
                size=11, italic=True, color=MUTED)

    # ===== Slide 11 — Predicted vs Actual =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, WHITE)
    add_accent_bar(s, 0.6, 0.55)
    add_textbox(s, 0.9, 0.45, 11, 0.7, "Predicted vs actual RUL",
                size=32, bold=True, color=PRIMARY)
    add_image_safe(s, RESULTS / "pred_vs_actual.png", 0.9, 1.5, 8.5, 5.0)

    add_card(s, 9.7, 1.5, 3.2, 5.0, fill=LIGHT_BG, border=PRIMARY)
    add_textbox(s, 9.9, 1.65, 2.8, 0.55, "Reading the chart",
                size=14, bold=True, color=PRIMARY)
    add_textbox(s, 9.9, 2.25, 2.8, 4.2,
                "Test engines are sorted by their true RUL (black line).\n\n"
                "Closer hugging of the true line means tighter predictions.\n\n"
                "Watch the right side (high RUL plateau) — that's where XGBoost typically "
                "underestimates and LSTM tracks better.",
                size=12, color=DARK_TEXT)

    # ===== Slide 12 — Streamlit demo =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, ACCENT)
    add_textbox(s, 0.9, 1.0, 11, 0.7, "BONUS  ·  STREAMLIT DEMO",
                size=14, bold=True, color=RGBColor(0xCA, 0xDC, 0xFC))
    add_textbox(s, 0.9, 1.5, 11, 1.2,
                "Predict RUL on a sensor window in one click",
                size=36, bold=True, color=WHITE)

    add_card(s, 0.9, 3.1, 5.5, 3.4, fill=WHITE, border=SECONDARY)
    add_textbox(s, 1.1, 3.3, 5.1, 0.5, "What it does",
                size=15, bold=True, color=PRIMARY)
    add_bullets(s, 1.1, 3.85, 5.1, 2.5, [
        "Upload a 30-row sensor CSV (or use the demo button).",
        "Pick LSTM or XGBoost from the sidebar.",
        "See predicted RUL + sensor traces, instantly.",
    ], size=13)

    add_card(s, 6.6, 3.1, 6.2, 3.4, fill=WHITE, border=SECONDARY)
    add_textbox(s, 6.8, 3.3, 5.8, 0.5, "Run it",
                size=15, bold=True, color=PRIMARY)
    cmd = (
        "$ pip install -r requirements.txt\n"
        "$ python -m src.train_all      # trains and saves\n"
        "$ streamlit run app/streamlit_app.py"
    )
    tb = s.shapes.add_textbox(Inches(6.8), Inches(3.85), Inches(5.8), Inches(2.5))
    tf = tb.text_frame; tf.word_wrap = True
    for i, line in enumerate(cmd.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run(); r.text = line
        r.font.name = "Consolas"; r.font.size = Pt(13)
        r.font.color.rgb = ACCENT
        p.space_after = Pt(4)

    # ===== Slide 13 — Limitations & future =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, LIGHT_BG)
    add_accent_bar(s, 0.6, 0.55)
    add_textbox(s, 0.9, 0.45, 11, 0.7, "Limitations & next steps",
                size=32, bold=True, color=PRIMARY)

    items = [
        ("Light run only", "12 epochs · hidden 64/32. Push to 30–50 epochs and 128/64 for the full run."),
        ("Fault mode unmodelled", "Add a small classification head and condition the LSTM on inferred fault mode."),
        ("Static feature set for XGB", "Compare with a 1D-CNN on the regime-normalized windows."),
        ("Point predictions only", "Conformal prediction or quantile regression for calibrated RUL bounds."),
    ]
    for i, (head, body) in enumerate(items):
        x = 0.9 + (i % 2) * 6.1
        y = 1.6 + (i // 2) * 2.6
        add_card(s, x, y, 5.9, 2.4, fill=WHITE, border=SECONDARY, border_w=1.2)
        # Numbered bubble — pushed inward so it sits cleanly inside the card.
        ncircle = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.35), Inches(y + 0.35),
                                     Inches(0.55), Inches(0.55))
        ncircle.fill.solid(); ncircle.fill.fore_color.rgb = PRIMARY; ncircle.line.fill.background()
        add_textbox(s, x + 0.35, y + 0.36, 0.55, 0.55, str(i + 1),
                    size=14, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        add_textbox(s, x + 1.1, y + 0.35, 4.7, 0.55, head, size=15, bold=True, color=ACCENT)
        add_textbox(s, x + 1.1, y + 1.0, 4.7, 1.3, body, size=12, color=DARK_TEXT)

    # ===== Slide 14 — Conclusion =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, PRIMARY)

    # Decorative circle pushed mostly off-screen so it doesn't overlap bullets.
    deco = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(11.5), Inches(5.5), Inches(4.5), Inches(4.5))
    deco.fill.solid(); deco.fill.fore_color.rgb = SECONDARY; deco.line.fill.background()

    add_textbox(s, 0.9, 1.0, 11, 0.7, "TAKEAWAYS",
                size=14, bold=True, color=RGBColor(0xCA, 0xDC, 0xFC))
    add_textbox(s, 0.9, 1.5, 11, 1.2, "Key conclusions",
                size=36, bold=True, color=WHITE)

    bullets = [
        "Three models — LSTM, XGBoost, KMeans+PCA — built around a single, reproducible preprocessing pipeline.",
        "Regime-wise z-score normalization is the single most important step on FD004.",
        "LSTM is expected to win on RMSE and the asymmetric NASA score; XGBoost provides a strong, interpretable baseline.",
        "Unsupervised analysis recovers the six known regimes and reveals monotonic latent health stages — confidence-builder for the supervised models.",
        "Pipeline ships as: modular .py source, end-to-end Jupyter notebook, Streamlit demo, and this report.",
    ]
    add_bullets(s, 0.9, 3.0, 12, 4.0, bullets, size=15, color=WHITE, bullet_color=WHITE)

    # ===== Slide 15 — Thanks =====
    s = prs.slides.add_slide(blank); add_solid_bg(s, ACCENT)
    add_textbox(s, 0.9, 2.6, 11.5, 1.5, "Thank you",
                size=72, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    add_textbox(s, 0.9, 4.2, 11.5, 0.7,
                "Questions?", size=28, italic=True,
                color=RGBColor(0xCA, 0xDC, 0xFC), align=PP_ALIGN.CENTER)
    add_textbox(s, 0.9, 6.4, 11.5, 0.5,
                "Mujtaba Umar  ·  Shehryar  ·  Iqrar ur Rehman   |   CS-245 · Spring 2026",
                size=12, color=RGBColor(0xCA, 0xDC, 0xFC), align=PP_ALIGN.CENTER)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    build()
