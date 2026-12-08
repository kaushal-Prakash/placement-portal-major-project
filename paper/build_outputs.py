import html
import os
import re
import subprocess
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

PAPER_DIR = os.path.dirname(os.path.abspath(__file__))
TEX_PATH = os.path.join(PAPER_DIR, "main.tex")
BIB_PATH = os.path.join(PAPER_DIR, "references.bib")
HTML_PATH = os.path.join(PAPER_DIR, "paper_render.html")
PDF_PATH = os.path.join(PAPER_DIR, "Skill_Aware_Campus_Placement_Paper.pdf")
DOCX_PATH = os.path.join(PAPER_DIR, "Skill_Aware_Campus_Placement_Paper.docx")


def parse_bib(bib_text):
    entries = {}
    raw_entries = re.split(r"@\w+\s*\{", bib_text)[1:]
    for raw in raw_entries:
        key, rest = raw.split(",", 1)
        key = key.strip()
        fields = {}
        for m in re.finditer(r"(\w+)\s*=\s*\{((?:[^{}]|\{[^{}]*\})*)\}", rest):
            k = m.group(1).lower()
            v = re.sub(r"\s+", " ", m.group(2)).strip()
            v = v.replace("{", "").replace("}", "")
            fields[k] = v
        entries[key] = fields
    return entries


def format_authors(author_str):
    parts = [p.strip() for p in author_str.split(" and ")]
    formatted = []
    for p in parts:
        if p == "others":
            formatted.append("et al.")
        elif "," in p:
            last, first = [x.strip() for x in p.split(",", 1)]
            formatted.append(f"{first} {last}")
        else:
            formatted.append(p)
    if len(formatted) == 1:
        return formatted[0]
    if formatted[-1] == "et al.":
        return ", ".join(formatted[:-1]) + ", et al."
    return ", ".join(formatted[:-1]) + ", and " + formatted[-1]


def format_ieee_ref(idx, entry):
    authors = format_authors(entry.get("author", ""))
    title = entry.get("title", "")
    venue = entry.get("booktitle") or entry.get("journal") or entry.get("institution") or ""
    vol = entry.get("volume", "")
    num = entry.get("number", "")
    pages = entry.get("pages", "").replace("--", "–")
    year = entry.get("year", "")
    doi = entry.get("doi", "")
    note = entry.get("note", "")

    parts = [f"[{idx}] {authors}, \"{title.replace(chr(92)+'&', '&')},\""]
    if venue:
        parts.append(f"<em>{html.escape(venue)}</em>" if "booktitle" in entry or "journal" in entry else html.escape(venue))
    if vol:
        parts.append(f"vol. {vol}")
    if num:
        parts.append(f"no. {num}")
    if pages:
        parts.append(f"pp. {pages}")
    if year:
        parts.append(year)
    if note:
        parts.append(html.escape(note))
    if doi:
        parts.append(f"doi: {html.escape(doi)}")
    return ", ".join(parts).replace("--", "–") + "."


def extract_braced_arg(text, macro_name):
    idx = text.find(f"\\{macro_name}{{")
    if idx == -1:
        return ""
    start = idx + len(macro_name) + 2
    depth = 1
    pos = start
    while pos < len(text) and depth > 0:
        if text[pos] == "{":
            depth += 1
        elif text[pos] == "}":
            depth -= 1
        pos += 1
    return text[start:pos - 1].strip()


def replace_braced_macro(text, macro_name, transform_fn):
    out = []
    i = 0
    needle = f"\\{macro_name}{{"
    while i < len(text):
        idx = text.find(needle, i)
        if idx == -1:
            out.append(text[i:])
            break
        out.append(text[i:idx])
        start = idx + len(needle)
        depth = 1
        pos = start
        while pos < len(text) and depth > 0:
            if text[pos] == "{":
                depth += 1
            elif text[pos] == "}":
                depth -= 1
            pos += 1
        inner = text[start:pos - 1]
        out.append(transform_fn(inner))
        i = pos
    return "".join(out)


def clean_inline_tex(text, cite_map, mode="html"):
    # Replace citations with clean space before bracket
    def repl_cite(m):
        keys = [k.strip() for k in m.group(1).split(",")]
        nums = []
        for k in keys:
            if k not in cite_map:
                cite_map[k] = len(cite_map) + 1
            nums.append(str(cite_map[k]))
        return " [" + ", ".join(nums) + "]"

    text = re.sub(r"\s*~?\\cite\{([^}]+)\}", repl_cite, text)
    text = text.replace("~", " ")

    # References to Tables / Figs / Eq
    ref_map = {
        "fig:arch": "1",
        "fig:matching": "2",
        "fig:cal_rag": "3",
        "fig:imbalance": "4",
        "tab:matching": "I",
        "tab:calibration": "II",
        "tab:rag": "III",
        "tab:scheduler": "IV",
        "tab:ml_cv": "V",
        "eq:onnx": "1",
        "eq:cal": "2",
    }
    text = re.sub(r"\\ref\{([^}]+)\}", lambda m: ref_map.get(m.group(1), "?"), text)
    text = text.replace("\\%", "%").replace("\\&", "&").replace("\\#", "#").replace("\\times", "×").replace("--", "–")

    if mode == "html":
        text = replace_braced_macro(text, "texttt", lambda s: f"<code>{s}</code>")
        text = replace_braced_macro(text, "textbf", lambda s: f"<strong>{s}</strong>")
        text = replace_braced_macro(text, "emph", lambda s: f"<em>{s}</em>")

        def math_to_html(m):
            expr = m.group(1)
            expr = expr.replace("\\{", "{").replace("\\}", "}")
            expr = expr.replace("L_2", "<i>L</i><sub>2</sub>")
            expr = expr.replace("\\hat{e}_R", "<i>&ecirc;</i><sub>R</sub>")
            expr = expr.replace("\\hat{e}_J", "<i>&ecirc;</i><sub>J</sub>")
            expr = expr.replace("\\text{CTC}_{\\text{new}}", "CTC<sub>new</sub>")
            expr = expr.replace("\\text{CTC}_{\\text{current}}", "CTC<sub>current</sub>")
            expr = expr.replace("\\text{CTC}_{\\text{placed}}", "CTC<sub>placed</sub>")
            expr = expr.replace("\\text{rel}", "rel")
            expr = expr.replace("s_{\\text{existing}}", "<i>s</i><sub>existing</sub>")
            expr = expr.replace("e_{\\text{existing}}", "<i>e</i><sub>existing</sub>")
            expr = expr.replace("s_{\\text{cand}}", "<i>s</i><sub>cand</sub>")
            expr = expr.replace("e_{\\text{cand}}", "<i>e</i><sub>cand</sub>")
            expr = expr.replace("\\Delta_{\\text{break}}", "&Delta;<sub>break</sub>")
            expr = expr.replace("\\sigma_{\\text{TF}}", "&sigma;<sub>TF</sub>")
            expr = re.sub(r"\\sqrt\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", r"&radic;\1", expr)
            expr = expr.replace("\\sqrt", "&radic;")
            expr = expr.replace("\\min", "min").replace("\\max", "max")
            expr = expr.replace("\\alpha", "&alpha;").replace("\\beta", "&beta;")
            expr = expr.replace("\\sigma", "&sigma;").replace("\\mu", "&mu;")
            expr = expr.replace("\\rho", "&rho;").replace("\\kappa", "&kappa;")
            expr = expr.replace("\\ge", "&ge;").replace("\\le", "&le;")
            expr = expr.replace("\\pm", "&plusmn;").replace("\\times", "&times;")
            expr = expr.replace("\\land", "&and;")
            expr = expr.replace("{=}", "=").replace("{,}", ",")
            expr = re.sub(r"\\big", "", expr)
            expr = expr.replace("{", "").replace("}", "")
            return f"<span class='math'>{expr}</span>"

        text = re.sub(r"\$([^$]+)\$", math_to_html, text)
    else:
        text = replace_braced_macro(text, "texttt", lambda s: s)
        text = replace_braced_macro(text, "textbf", lambda s: s)
        text = replace_braced_macro(text, "emph", lambda s: s)
        text = re.sub(r"\$([^$]+)\$", lambda m: m.group(1)
                      .replace("\\{", "{").replace("\\}", "}")
                      .replace("\\hat{e}_R", "ê_R").replace("\\hat{e}_J", "ê_J")
                      .replace("\\text{CTC}_{\\text{new}}", "CTC_new")
                      .replace("\\text{CTC}_{\\text{current}}", "CTC_current")
                      .replace("\\text{CTC}_{\\text{placed}}", "CTC_placed")
                      .replace("\\text{rel}", "rel")
                      .replace("s_{\\text{existing}}", "s_existing")
                      .replace("e_{\\text{existing}}", "e_existing")
                      .replace("s_{\\text{cand}}", "s_cand")
                      .replace("e_{\\text{cand}}", "e_cand")
                      .replace("\\Delta_{\\text{break}}", "Δ_break")
                      .replace("\\sigma_{\\text{TF}}", "σ_TF")
                      .replace("\\sqrt{", "√")
                      .replace("\\sqrt", "√")
                      .replace("\\min", "min").replace("\\max", "max")
                      .replace("\\alpha", "α").replace("\\beta", "β")
                      .replace("\\sigma", "σ").replace("\\mu", "μ")
                      .replace("\\rho", "ρ").replace("\\kappa", "κ")
                      .replace("\\ge", "≥").replace("\\le", "≤")
                      .replace("\\pm", "±").replace("\\times", "×")
                      .replace("\\land", "∧").replace("{=}", "=").replace("{,}", ",")
                      .replace("{", "").replace("}", ""), text)

    return text


def parse_tables_and_figures(body_tex, cite_map):
    """Extract ordered blocks (sections, subsections, paragraphs, lists, tables, figures, equations)."""
    blocks = []
    pattern = re.compile(
        r"(\\section\{[^}]+\}|\\subsection\{[^}]+\}|"
        r"\\begin\{enumerate\}.*?\\end\{enumerate\}|"
        r"\\begin\{table\}.*?\\end\{table\}|"
        r"\\begin\{figure\}.*?\\end\{figure\}|"
        r"\\begin\{equation\}.*?\\end\{equation\})",
        flags=re.S,
    )
    pos = 0
    for m in pattern.finditer(body_tex):
        gap = body_tex[pos:m.start()].strip()
        if gap:
            for para in re.split(r"\n\s*\n", gap):
                p = " ".join(para.strip().splitlines())
                if p:
                    blocks.append(("para", p))
        token = m.group(0)
        if token.startswith("\\section{"):
            blocks.append(("section", token[len("\\section{"):-1]))
        elif token.startswith("\\subsection{"):
            blocks.append(("subsection", token[len("\\subsection{"):-1]))
        elif token.startswith("\\begin{enumerate}"):
            items = re.findall(r"\\item\s+(.*?)(?=\\item|\\end\{enumerate\})", token, flags=re.S)
            blocks.append(("enumerate", [" ".join(it.strip().splitlines()) for it in items]))
        elif token.startswith("\\begin{table}"):
            cap = extract_braced_arg(token, "caption")
            lbl = extract_braced_arg(token, "label")
            tab = re.search(r"\\begin\{tabular\}\{[^}]+\}(.*?)\\end\{tabular\}", token, flags=re.S).group(1)
            rows = []
            for line in tab.splitlines():
                line = line.strip()
                if not line or line in ("\\toprule", "\\midrule", "\\bottomrule"):
                    continue
                if line.endswith("\\\\"):
                    line = line[:-2].strip()
                cells = [c.strip() for c in line.split("&")]
                rows.append(cells)
            blocks.append(("table", {"caption": cap, "label": lbl, "rows": rows}))
        elif token.startswith("\\begin{figure}"):
            cap = extract_braced_arg(token, "caption")
            img = extract_braced_arg(token, "includegraphics[width=\\linewidth]") or re.search(r"\\includegraphics\[[^\]]*\]\{([^}]+)\}", token).group(1)
            lbl = extract_braced_arg(token, "label")
            blocks.append(("figure", {"caption": cap, "img": img, "label": lbl}))
        elif token.startswith("\\begin{equation}"):
            eq_lbl = extract_braced_arg(token, "label")
            eq_body = re.sub(r"\\begin\{equation\}|\\end\{equation\}|\\label\{[^}]+\}", "", token).strip()
            blocks.append(("equation", {"body": eq_body, "label": eq_lbl}))
        pos = m.end()

    tail = body_tex[pos:].strip()
    if tail:
        for para in re.split(r"\n\s*\n", tail):
            p = " ".join(para.strip().splitlines())
            if p:
                blocks.append(("para", p))
    return blocks


def roman(n):
    vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out


def build_html_and_pdf(title, authors, affil, abstract, keywords, blocks, bib_entries, cite_map):
    sec_num = 0
    sub_num = 0
    tab_num = 0
    fig_num = 0
    eq_num = 0

    body_html_parts = []
    for btype, val in blocks:
        if btype == "section":
            sec_num += 1
            sub_num = 0
            body_html_parts.append(f"<h2>{roman(sec_num)}. {html.escape(val).upper()}</h2>")
        elif btype == "subsection":
            sub_num += 1
            letter = chr(64 + sub_num)
            body_html_parts.append(f"<h3>{letter}. {html.escape(val)}</h3>")
        elif btype == "para":
            body_html_parts.append(f"<p>{clean_inline_tex(val, cite_map, 'html')}</p>")
        elif btype == "enumerate":
            lis = "".join(f"<li>{clean_inline_tex(it, cite_map, 'html')}</li>" for it in val)
            body_html_parts.append(f"<ol>{lis}</ol>")
        elif btype == "equation":
            eq_num += 1
            if val["label"] == "eq:onnx":
                eq_disp = "<i>S</i><sub>ONNX</sub>(<i>R</i>, <i>J</i>) = clip(100 &middot; (<i>&ecirc;</i><sub>R</sub> &middot; <i>&ecirc;</i><sub>J</sub>), 0, 100)"
            else:
                eq_disp = "<i>S</i><sub>cal</sub>(<i>R</i>, <i>J</i>) = clip(&alpha; + &beta;&radic;&sigma;(<i>R</i>, <i>J</i>), 0, 100)"
            body_html_parts.append(
                f"<div class='eq-row'><span class='eq-body'>{eq_disp}</span><span class='eq-num'>({eq_num})</span></div>"
            )
        elif btype == "figure":
            fig_num += 1
            img_abs = os.path.join(PAPER_DIR, val["img"])
            cap_html = clean_inline_tex(val["caption"], cite_map, "html")
            body_html_parts.append(
                f"<figure><img src='file://{img_abs}' alt='Fig {fig_num}'/>"
                f"<figcaption>Fig. {fig_num}. {cap_html}</figcaption></figure>"
            )
        elif btype == "table":
            tab_num += 1
            cap_html = clean_inline_tex(val["caption"], cite_map, "html")
            hdr = val["rows"][0]
            data_rows = val["rows"][1:]
            th_html = "".join(f"<th>{clean_inline_tex(c, cite_map, 'html')}</th>" for c in hdr)
            tr_html = ""
            for row in data_rows:
                tds = "".join(f"<td>{clean_inline_tex(c, cite_map, 'html')}</td>" for c in row)
                tr_html += f"<tr>{tds}</tr>"
            body_html_parts.append(
                f"<div class='table-block'>"
                f"<div class='table-cap'>TABLE {roman(tab_num)}<br/><span>{cap_html}</span></div>"
                f"<table><thead><tr>{th_html}</tr></thead><tbody>{tr_html}</tbody></table>"
                f"</div>"
            )

    # References in citation order
    ordered_keys = sorted(cite_map.items(), key=lambda kv: kv[1])
    refs_html = "".join(
        f"<p class='ref-item'>{format_ieee_ref(num, bib_entries[k])}</p>"
        for k, num in ordered_keys if k in bib_entries
    )

    abs_html = clean_inline_tex(abstract, cite_map, "html")
    kw_html = html.escape(keywords)

    doc_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<style>
  @page {{
    size: letter;
    margin: 0.68in 0.62in 0.72in 0.62in;
  }}
  body {{
    font-family: "Liberation Serif", "Times New Roman", Georgia, serif;
    font-size: 9.4pt;
    line-height: 1.24;
    color: #111;
    margin: 0;
  }}
  .header-block {{
    text-align: center;
    margin-bottom: 10pt;
  }}
  h1.title {{
    font-size: 16.5pt;
    font-weight: normal;
    line-height: 1.18;
    margin: 0 0 8pt 0;
  }}
  .authors {{
    font-size: 10.2pt;
    margin-bottom: 2pt;
  }}
  .affil {{
    font-size: 9pt;
    font-style: italic;
    color: #222;
    margin-bottom: 10pt;
  }}
  .two-col {{
    column-count: 2;
    column-gap: 0.24in;
    text-align: justify;
  }}
  .abstract {{
    font-size: 8.8pt;
    line-height: 1.22;
    margin-bottom: 6pt;
    text-align: justify;
  }}
  .keywords {{
    font-size: 8.6pt;
    line-height: 1.2;
    margin-bottom: 8pt;
    text-align: justify;
  }}
  h2 {{
    font-size: 9.6pt;
    font-weight: bold;
    text-align: center;
    letter-spacing: 0.3px;
    margin: 10pt 0 4pt 0;
    break-after: avoid;
  }}
  h3 {{
    font-size: 9.3pt;
    font-weight: normal;
    font-style: italic;
    margin: 7pt 0 3pt 0;
    break-after: avoid;
  }}
  p {{
    margin: 0 0 5pt 0;
    text-indent: 1em;
  }}
  p.ref-item {{
    text-indent: -1.4em;
    padding-left: 1.4em;
    font-size: 8.0pt;
    line-height: 1.18;
    margin-bottom: 3.2pt;
    text-align: justify;
  }}
  ol {{
    margin: 3pt 0 6pt 0;
    padding-left: 1.4em;
  }}
  li {{
    margin-bottom: 2.5pt;
  }}
  code {{
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 8.2pt;
  }}
  .eq-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin: 5pt 0;
    break-inside: avoid;
  }}
  .eq-body {{
    flex: 1;
    text-align: center;
    font-size: 9.2pt;
  }}
  .eq-num {{
    font-size: 9.0pt;
  }}
  figure {{
    margin: 7pt 0 8pt 0;
    text-align: center;
    break-inside: avoid;
  }}
  figure img {{
    width: 100%;
    height: auto;
    display: block;
    margin: 0 auto 3pt auto;
  }}
  figcaption {{
    font-size: 8.0pt;
    line-height: 1.18;
    text-align: justify;
  }}
  .table-block {{
    margin: 7pt 0 8pt 0;
    break-inside: avoid;
  }}
  .table-cap {{
    text-align: center;
    font-size: 8.0pt;
    line-height: 1.16;
    margin-bottom: 3pt;
  }}
  .table-cap span {{
    font-size: 7.9pt;
    font-variant: small-caps;
  }}
  .table-cap span .math {{
    font-variant: normal;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 7.5pt;
    line-height: 1.15;
  }}
  th {{
    border-top: 1.1pt solid #000;
    border-bottom: 0.7pt solid #000;
    padding: 2.2pt 2pt;
    text-align: center;
    font-weight: bold;
  }}
  th:first-child, td:first-child {{
    text-align: left;
  }}
  td {{
    padding: 2.0pt 2pt;
    text-align: center;
  }}
  tbody tr:last-child td {{
    border-bottom: 1.1pt solid #000;
  }}
</style>
</head>
<body>
  <div class="header-block">
    <h1 class="title">{html.escape(title)}</h1>
    <div class="authors">{html.escape(authors)}</div>
    <div class="affil">{affil}</div>
  </div>
  <div class="two-col">
    <div class="abstract"><strong><em>Abstract</em>—</strong>{abs_html}</div>
    <div class="keywords"><strong><em>Index Terms</em>—</strong>{kw_html}</div>
    {"".join(body_html_parts)}
    <h2>REFERENCES</h2>
    {refs_html}
  </div>
</body>
</html>
"""
    with open(HTML_PATH, "w", encoding="utf-8") as f:
        f.write(doc_html)

    subprocess.run([
        "/usr/bin/chromium",
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        f"--print-to-pdf={PDF_PATH}",
        "--no-pdf-header-footer",
        f"file://{HTML_PATH}",
    ], check=True)


def build_docx(title, authors, affil_lines, abstract, keywords, blocks, bib_entries, cite_map):
    doc = docx.Document()
    for section in doc.sections:
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(10.5)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_title.add_run(title)
    r.bold = True
    r.font.size = Pt(15)

    p_auth = doc.add_paragraph()
    p_auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_auth.add_run(authors)
    r.font.size = Pt(11)

    p_aff = doc.add_paragraph()
    p_aff.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_aff.add_run("\n".join(affil_lines))
    r.italic = True
    r.font.size = Pt(9.5)

    p_abs = doc.add_paragraph()
    r1 = p_abs.add_run("Abstract—")
    r1.bold = True
    r1.italic = True
    p_abs.add_run(clean_inline_tex(abstract, cite_map, "docx"))

    p_kw = doc.add_paragraph()
    r1 = p_kw.add_run("Index Terms—")
    r1.bold = True
    r1.italic = True
    p_kw.add_run(keywords)

    sec_num = 0
    sub_num = 0
    tab_num = 0
    fig_num = 0
    eq_num = 0

    for btype, val in blocks:
        if btype == "section":
            sec_num += 1
            sub_num = 0
            p = doc.add_heading(f"{roman(sec_num)}. {val.upper()}", level=1)
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            for run in p.runs:
                run.font.name = "Times New Roman"
                run.font.size = Pt(11.5)
                run.font.bold = True
                run.font.color.rgb = RGBColor(0, 0, 0)
        elif btype == "subsection":
            sub_num += 1
            p = doc.add_heading(f"{chr(64 + sub_num)}. {val}", level=2)
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(2)
            for run in p.runs:
                run.font.name = "Times New Roman"
                run.font.size = Pt(10.5)
                run.font.bold = True
                run.font.italic = True
                run.font.color.rgb = RGBColor(0, 0, 0)
        elif btype == "para":
            p = doc.add_paragraph(clean_inline_tex(val, cite_map, "docx"))
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif btype == "enumerate":
            for idx, it in enumerate(val, start=1):
                p = doc.add_paragraph(f"{idx}) {clean_inline_tex(it, cite_map, 'docx')}")
                p.paragraph_format.left_indent = Inches(0.25)
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif btype == "equation":
            eq_num += 1
            eq_text = (
                "S_ONNX(R, J) = clip(100 · (ê_R · ê_J), 0, 100)"
                if val["label"] == "eq:onnx"
                else "S_cal(R, J) = clip(α + β √σ(R, J), 0, 100)"
            )
            p = doc.add_paragraph(f"{eq_text}    ({eq_num})")
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif btype == "figure":
            fig_num += 1
            img_abs = os.path.join(PAPER_DIR, val["img"])
            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.add_run().add_picture(img_abs, width=Inches(6.4))
            p_cap = doc.add_paragraph(f"Fig. {fig_num}. {clean_inline_tex(val['caption'], cite_map, 'docx')}")
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in p_cap.runs:
                run.font.size = Pt(9)
                run.italic = True
        elif btype == "table":
            tab_num += 1
            p_cap = doc.add_paragraph(f"TABLE {roman(tab_num)}: {clean_inline_tex(val['caption'], cite_map, 'docx')}")
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in p_cap.runs:
                run.bold = True
                run.font.size = Pt(9.5)
            rows = val["rows"]
            tbl = doc.add_table(rows=len(rows), cols=len(rows[0]))
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            tbl.style = "Table Grid"
            for r_i, row in enumerate(rows):
                for c_i, cell_txt in enumerate(row):
                    cell = tbl.cell(r_i, c_i)
                    cell.text = clean_inline_tex(cell_txt, cite_map, "docx")
                    for p in cell.paragraphs:
                        p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_i == 0 else WD_ALIGN_PARAGRAPH.CENTER
                        for run in p.runs:
                            run.font.size = Pt(8.5)
                            if r_i == 0:
                                run.bold = True

    p_ref_hdr = doc.add_paragraph()
    p_ref_hdr.paragraph_format.space_before = Pt(10)
    r = p_ref_hdr.add_run("REFERENCES")
    r.bold = True
    r.font.size = Pt(11)

    ordered_keys = sorted(cite_map.items(), key=lambda kv: kv[1])
    for k, num in ordered_keys:
        if k not in bib_entries:
            continue
        entry = bib_entries[k]
        authors_f = format_authors(entry.get("author", ""))
        title_f = entry.get("title", "")
        venue = entry.get("booktitle") or entry.get("journal") or entry.get("institution") or ""
        parts = [f"[{num}] {authors_f}, \"{title_f.replace(chr(92)+'&', '&')},\""]
        if venue:
            parts.append(venue)
        if entry.get("volume"):
            parts.append(f"vol. {entry['volume']}")
        if entry.get("number"):
            parts.append(f"no. {entry['number']}")
        if entry.get("pages"):
            parts.append("pp. " + entry["pages"].replace("--", "–"))
        if entry.get("year"):
            parts.append(entry["year"])
        if entry.get("note"):
            parts.append(entry["note"])
        if entry.get("doi"):
            parts.append("doi: " + entry["doi"])
        p = doc.add_paragraph(", ".join(parts) + ".")
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.first_line_indent = Inches(-0.25)
        for run in p.runs:
            run.font.size = Pt(9)

    doc.save(DOCX_PATH)


def main():
    with open(TEX_PATH, "r", encoding="utf-8") as f:
        tex = f.read()
    with open(BIB_PATH, "r", encoding="utf-8") as f:
        bib_entries = parse_bib(f.read())

    title = re.search(r"\\title\{(.*?)\}", tex, flags=re.S).group(1).strip()
    authors = re.search(r"\\IEEEauthorblockN\{(.*?)\}", tex, flags=re.S).group(1).strip()
    affil_raw = re.search(r"\\IEEEauthorblockA\{(.*?)\}", tex, flags=re.S).group(1).strip()
    affil_lines = [x.strip() for x in affil_raw.split("\\\\")]
    affil_html = "<br/>".join(html.escape(x) for x in affil_lines)

    abstract = " ".join(re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, flags=re.S).group(1).strip().splitlines())
    keywords = " ".join(re.search(r"\\begin\{IEEEkeywords\}(.*?)\\end\{IEEEkeywords\}", tex, flags=re.S).group(1).strip().splitlines())

    body_start = tex.index("\\end{IEEEkeywords}") + len("\\end{IEEEkeywords}")
    body_end = tex.index("\\bibliographystyle")
    body_tex = tex[body_start:body_end]

    cite_map = {}
    blocks = parse_tables_and_figures(body_tex, cite_map)

    # First pass over blocks with shared cite_map so citation numbers match everywhere
    build_html_and_pdf(title, authors, affil_html, abstract, keywords, blocks, bib_entries, cite_map)
    build_docx(title, authors, affil_lines, abstract, keywords, blocks, bib_entries, cite_map)
    print("Compiled PDF:", PDF_PATH)
    print("Compiled DOCX:", DOCX_PATH)
    print("Total cited references:", len(cite_map))


if __name__ == "__main__":
    main()
