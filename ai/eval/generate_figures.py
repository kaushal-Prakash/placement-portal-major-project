import json
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

EVAL_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.abspath(os.path.join(EVAL_DIR, "..", "..", "..", "paper", "figures"))
os.makedirs(OUT_DIR, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Serif",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.2,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 300,
})


def load_json(name):
    with open(os.path.join(EVAL_DIR, name), "r", encoding="utf-8") as f:
        return json.load(f)


def make_fig1_architecture():
    fig, ax = plt.subplots(figsize=(7.6, 3.85))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 56)
    ax.axis("off")

    def box(x, y, w, h, title, body, fc, ec, title_fc):
        rect = patches.FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.35,rounding_size=1.2",
            facecolor=fc, edgecolor=ec, linewidth=1.3
        )
        ax.add_patch(rect)
        hdr = patches.FancyBboxPatch(
            (x, y + h - 4.6), w, 4.6,
            boxstyle="round,pad=0.35,rounding_size=1.2",
            facecolor=title_fc, edgecolor=ec, linewidth=1.1
        )
        ax.add_patch(hdr)
        ax.text(x + w / 2, y + h - 2.3, title, ha="center", va="center",
                fontsize=9.2, fontweight="bold", color="#111827")
        ax.text(x + w / 2, y + (h - 4.6) / 2, body, ha="center", va="center",
                fontsize=8.0, color="#1f2937", linespacing=1.38)

    # Tier 1: Presentation Client
    box(
        4, 41.5, 92, 12.0,
        "Tier 1: Presentation Client (Role-Separated Web Interface)",
        "Student Portal: Job Feed, Match Diagnostics, SSE Career Copilot & Web Speech Mock Interviewer\n"
        "Coordinator Console: Drive Creation, Bulk Roster Import/Export, Conflict Scheduler & Risk Dashboard",
        "#f8fafc", "#475569", "#e2e8f0"
    )

    # Tier 2: Transactional API Gateway
    box(
        4, 21.0, 92, 14.5,
        "Tier 2: Transactional Gateway & Policy Engine (Timeout-Guarded Orchestrator)",
        "JWT RBAC Auth  |  6-Gate Eligibility Evaluator (CGPA, Backlogs, Branch/Batch, 1.5x Dream Upgrade)\n"
        "Offer Cascade & Conflict-Free Interview Scheduler  |  Entity-Scoped Alumni Retriever  |  Email Dispatch\n"
        "2,000 ms Abort Timeout + Graceful Degradation (Chronological Feed / Local Fallback Scoring & Templates)",
        "#f0fdf4", "#15803d", "#dcfce7"
    )

    # Tier 3a: Persistence Layer
    box(
        4, 2.0, 43, 13.0,
        "Document Persistence Store",
        "Profiles, Recruiters, Drives, Applications,\n"
        "Interview Slots, Alumni Feedback Logs &\n"
        "Curated College Knowledge Archive",
        "#fffbeb", "#b45309", "#fef3c7"
    )

    # Tier 3b: Dedicated AI Microservice
    box(
        53, 2.0, 43, 13.0,
        "Tier 3: Dedicated AI Inference Service",
        "PDF Extraction  |  Quantized ONNX MiniLM-L6-v2\n"
        "Calibrated TF-IDF Fallback  |  46-Skill Extractor\n"
        "Configurable LLM SSE  |  Serialized GBDT Risk Engine",
        "#eff6ff", "#1d4ed8", "#dbeafe"
    )

    arrow_kw = dict(arrowstyle="<|-|>", lw=1.3, color="#334155", mutation_scale=11)
    ax.annotate("", xy=(50, 41.2), xytext=(50, 35.8), arrowprops=arrow_kw)
    ax.text(51.4, 38.5, "REST / Multipart / SSE Stream", fontsize=7.8, color="#334155", va="center")

    ax.annotate("", xy=(25.5, 20.7), xytext=(25.5, 15.3), arrowprops=arrow_kw)
    ax.text(27.0, 18.0, "Indexed Queries", fontsize=7.8, color="#334155", va="center")

    ax.annotate("", xy=(74.5, 20.7), xytext=(74.5, 15.3), arrowprops=arrow_kw)
    ax.text(76.0, 18.0, "HTTP / SSE (2s Guard)", fontsize=7.8, color="#334155", va="center")

    plt.tight_layout(pad=0.3)
    plt.savefig(os.path.join(OUT_DIR, "fig1_architecture.png"), dpi=300)
    plt.savefig(os.path.join(OUT_DIR, "fig1_architecture.svg"))
    plt.close()


def make_fig2_resume_matching():
    data = load_json("results_resume_matcher.json")
    r = data["ranking"]
    adv = data["adversarial_keyword_stuffing"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.6, 3.2))

    # Panel (a): Ranking Metrics
    methods = [
        ("Keyword\nCatalog", r["keyword_catalog"]),
        ("Unigram\nTF", r["unigram_tf_raw"]),
        ("Sublinear\nTF-IDF", r["tfidf_sublinear_lojo"]),
        ("ONNX\nMiniLM", r["onnx_minilm_l6_v2"]),
    ]
    labels = [m[0] for m in methods]
    x = np.arange(len(labels))
    w = 0.21

    ndcg5 = [m[1]["ndcg5_mean"] for m in methods]
    ndcg10 = [m[1]["ndcg10_mean"] for m in methods]
    mrr = [m[1]["mrr_mean"] for m in methods]
    spear = [m[1]["spearman_mean"] for m in methods]

    b1 = ax1.bar(x - 1.5 * w, ndcg5, w, label="NDCG@5", color="#1d4ed8")
    b2 = ax1.bar(x - 0.5 * w, ndcg10, w, label="NDCG@10", color="#0ea5e9")
    b3 = ax1.bar(x + 0.5 * w, mrr, w, label="MRR", color="#15803d")
    b4 = ax1.bar(x + 1.5 * w, spear, w, label="Spearman ρ", color="#d97706")

    for bars in (b1, b2, b3, b4):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.015, f"{h:.2f}",
                     ha="center", va="bottom", fontsize=6.5, rotation=90)

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 1.24)
    ax1.set_ylabel("Ranking Score (0–1)")
    ax1.set_title("(a) Ranking Quality Across 50×6 Benchmark", pad=8)
    ax1.legend(loc="upper left", ncol=2, frameon=True, framealpha=0.95, fontsize=7.6)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)

    # Panel (b): Adversarial & Synonym Diagnostic
    cats = [
        ("Direct Fit\n(Rel = 3)", "direct_rel3"),
        ("Synonym\nExpert (Rel ≥ 2)", "synonym_paraphrase"),
        ("Keyword-\nStuffed (Rel = 1)", "keyword_stuffed"),
    ]
    cx = np.arange(len(cats))
    cw = 0.2
    m_keys = [
        ("Keyword", "keyword", "#94a3b8"),
        ("Unigram TF", "tf_raw", "#f59e0b"),
        ("TF-IDF", "tfidf", "#0ea5e9"),
        ("ONNX MiniLM", "onnx", "#1d4ed8"),
    ]
    for idx, (lbl, key, col) in enumerate(m_keys):
        vals = [adv[c[1]][key] for c in cats]
        bars = ax2.bar(cx + (idx - 1.5) * cw, vals, cw, label=lbl, color=col)
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 1.3, f"{h:.1f}",
                     ha="center", va="bottom", fontsize=6.6, rotation=90)

    ax2.set_xticks(cx)
    ax2.set_xticklabels([c[0] for c in cats])
    ax2.set_ylim(0, 108)
    ax2.set_ylabel("Mean Raw Score (0–100)")
    ax2.set_title("(b) Paraphrase Recall & Stuffing Sensitivity", pad=8)
    ax2.legend(loc="upper center", ncol=2, frameon=True, framealpha=0.95, fontsize=7.6)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)

    plt.tight_layout(pad=0.6)
    plt.savefig(os.path.join(OUT_DIR, "fig2_resume_matching.png"), dpi=300, bbox_inches="tight")
    plt.savefig(os.path.join(OUT_DIR, "fig2_resume_matching.svg"), bbox_inches="tight")
    plt.close()


def make_fig3_calibration_rag():
    match_data = load_json("results_resume_matcher.json")
    rag_data = load_json("results_rag_retriever.json")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.8, 3.3))

    # Panel (a): Scale Alignment vs ONNX
    cal = match_data["calibration_vs_onnx"]
    cal_items = [
        ("Raw TF", cal["unigram_tf_raw"]),
        ("Legacy\n110√σ", cal["unigram_tf_legacy_110sqrt"]),
        ("LOJO-Cal\nTF", cal["tf_sqrt_lojo_calibrated"]),
        ("LOJO-Cal\nTF-IDF", cal["tfidf_sqrt_lojo_calibrated"]),
    ]
    cx = np.arange(len(cal_items))
    maes = [m[1]["mae_vs_onnx"] for m in cal_items]
    kappas = [m[1]["kappa_at_45"] for m in cal_items]

    ax1_r = ax1.twinx()
    ax1_r.spines["top"].set_visible(False)
    b_mae = ax1.bar(cx - 0.18, maes, 0.34, label="MAE vs. ONNX", color="#dc2626", alpha=0.85)
    b_kap = ax1_r.bar(cx + 0.18, kappas, 0.34, label="Cohen's κ (T=45)", color="#1d4ed8", alpha=0.85)

    for bar in b_mae:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.3, f"{h:.2f}", ha="center", va="bottom", fontsize=7.4)
    for bar in b_kap:
        h = bar.get_height()
        ax1_r.text(bar.get_x() + bar.get_width() / 2, h + 0.015, f"{h:.2f}", ha="center", va="bottom", fontsize=7.4)

    ax1.set_xticks(cx)
    ax1.set_xticklabels([m[0] for m in cal_items])
    ax1.set_ylim(0, 21.5)
    ax1_r.set_ylim(0, 0.82)
    ax1.set_ylabel("Mean Absolute Error (pts)")
    ax1_r.set_ylabel("Threshold Agreement (κ)")
    ax1.set_title("(a) Cross-Mode Fallback Calibration", pad=8)
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax1_r.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper right", frameon=True, framealpha=0.95, fontsize=7.6)
    ax1.grid(axis="y", linestyle="--", alpha=0.3)

    # Panel (b): RAG Retrieval Hit@1 Explicit vs Implicit
    rag_items = [
        ("Entity+\nRegex", rag_data["entity_regex_mongo"]),
        ("Sublinear\nTF-IDF", rag_data["tfidf_cosine"]),
        ("Dense\nMiniLM", rag_data["minilm_dense"]),
        ("Hybrid\nEntity+ML", rag_data["hybrid_entity_minilm"]),
    ]
    rx = np.arange(len(rag_items))
    exp_h1 = [m[1]["explicit"]["hit1_pct"] for m in rag_items]
    imp_h1 = [m[1]["implicit"]["hit1_pct"] for m in rag_items]
    mrr_all = [m[1]["overall"]["mrr"] * 100.0 for m in rag_items]

    rw = 0.25
    rb1 = ax2.bar(rx - rw, exp_h1, rw, label="Explicit Hit@1", color="#15803d")
    rb2 = ax2.bar(rx, imp_h1, rw, label="Implicit Hit@1", color="#d97706")
    rb3 = ax2.bar(rx + rw, mrr_all, rw, label="Overall MRR×100", color="#1d4ed8")

    for bars in (rb1, rb2, rb3):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 1.5, f"{h:.0f}",
                     ha="center", va="bottom", fontsize=7.0, rotation=90)

    ax2.set_xticks(rx)
    ax2.set_xticklabels([m[0] for m in rag_items])
    ax2.set_ylim(0, 134)
    ax2.set_ylabel("Retrieval Score (%)")
    ax2.set_title("(b) Alumni RAG: Explicit vs. Implicit", pad=8)
    ax2.legend(loc="upper center", ncol=3, frameon=True, framealpha=0.95, fontsize=7.0)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)

    plt.tight_layout(pad=0.6)
    plt.savefig(os.path.join(OUT_DIR, "fig3_calibration_rag.png"), dpi=300, bbox_inches="tight")
    plt.savefig(os.path.join(OUT_DIR, "fig3_calibration_rag.svg"), bbox_inches="tight")
    plt.close()


def make_fig4_imbalance_cv():
    ml_data = load_json("results_placement_ml.json")["models"]

    items = [
        ("LogReg\nDefault", ml_data["logreg_default"]),
        ("LogReg\nBalanced", ml_data["logreg_balanced"]),
        ("RF\nDefault", ml_data["rf_default"]),
        ("GBDT\nDefault", ml_data["gbdt_default_t050"]),
        ("GBDT\nWeighted", ml_data["gbdt_weighted_loss"]),
        ("GBDT\nSMOTE", ml_data["gbdt_smote"]),
        ("GBDT\nTuned-F1", ml_data["gbdt_tuned_f1"]),
        ("GBDT\nYouden-J", ml_data["gbdt_tuned_youden"]),
    ]

    fig, ax = plt.subplots(figsize=(7.8, 3.35))
    x = np.arange(len(items))
    w = 0.25

    acc_m = [it[1]["accuracy_pct"][0] for it in items]
    acc_ci = [it[1]["accuracy_pct"][1] for it in items]
    rec_m = [it[1]["recall_pct"][0] for it in items]
    rec_ci = [it[1]["recall_pct"][1] for it in items]
    f1_m = [it[1]["f1_pct"][0] for it in items]
    f1_ci = [it[1]["f1_pct"][1] for it in items]

    b1 = ax.bar(x - w, acc_m, w, yerr=acc_ci, capsize=2.5, label="Accuracy (%)", color="#64748b", error_kw={"lw": 0.9})
    b2 = ax.bar(x, rec_m, w, yerr=rec_ci, capsize=2.5, label="Recall (Placed %)", color="#1d4ed8", error_kw={"lw": 0.9})
    b3 = ax.bar(x + w, f1_m, w, yerr=f1_ci, capsize=2.5, label="F1-Score (Placed %)", color="#15803d", error_kw={"lw": 0.9})

    ax.axhline(89.13, color="#dc2626", linestyle="--", linewidth=1.1, label="Zero-Rule Baseline (89.13%)")

    for bars, cis in ((b1, acc_ci), (b2, rec_ci), (b3, f1_ci)):
        for bar, ci in zip(bars, cis):
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + ci + 1.4, f"{h:.1f}",
                    ha="center", va="bottom", fontsize=6.7, rotation=90)

    ax.set_xticks(x)
    ax.set_xticklabels([it[0] for it in items])
    ax.set_ylim(0, 114)
    ax.set_ylabel("5-Fold Stratified CV Score (%)")
    ax.set_title("Synthetic Cohort (N=1,500, 10.87% Positive): Accuracy vs. Recall & F1 (Mean ± 95% CI)", pad=24)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.00), ncol=4, frameon=True, framealpha=0.95, fontsize=7.6)
    ax.grid(axis="y", linestyle="--", alpha=0.35)

    plt.tight_layout(pad=0.5)
    plt.savefig(os.path.join(OUT_DIR, "fig4_imbalance_cv.png"), dpi=300, bbox_inches="tight")
    plt.savefig(os.path.join(OUT_DIR, "fig4_imbalance_cv.svg"), bbox_inches="tight")
    plt.close()


if __name__ == "__main__":
    make_fig1_architecture()
    make_fig2_resume_matching()
    make_fig3_calibration_rag()
    make_fig4_imbalance_cv()
    print("Generated all figures in:", OUT_DIR)
