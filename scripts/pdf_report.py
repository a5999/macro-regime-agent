"""월간 리포트 PDF(증권사 리포트 형식). 본문은 V3를 통과한 outputs/report_<YYYY-MM>.md를 그대로 쓰고,
표지 지표표는 Fact Store 값으로 채운다(손으로 쓴 숫자 없음).
사용: python scripts/pdf_report.py --T 2026-11-30 → outputs/pdf/매크로국면리포트_<YYYY-MM>.pdf"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import koreanize_matplotlib
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)
from reportlab.lib.fonts import addMapping

from mra.config import PARAMS
from mra.factstore import FactStore

FONT_DIR = Path(koreanize_matplotlib.__file__).parent / "fonts"
pdfmetrics.registerFont(TTFont("Nanum", str(FONT_DIR / "NanumGothic.ttf")))
pdfmetrics.registerFont(TTFont("NanumB", str(FONT_DIR / "NanumGothicBold.ttf")))
pdfmetrics.registerFont(TTFont("NanumXB", str(FONT_DIR / "NanumGothicExtraBold.ttf")))
addMapping("Nanum", 0, 0, "Nanum")
addMapping("Nanum", 1, 0, "NanumB")
addMapping("Nanum", 0, 1, "Nanum")
addMapping("Nanum", 1, 1, "NanumB")

NAVY = colors.HexColor("#1f2a44")
BLUE = colors.HexColor("#257de0")
INK = colors.HexColor("#191919")
INK2 = colors.HexColor("#666666")
RULE = colors.HexColor("#d9d9d9")
TINT = colors.HexColor("#f2f5fa")
W, H = A4
M = 16 * mm

ST = {
    "body": ParagraphStyle("body", fontName="Nanum", fontSize=9.2, leading=13.8, textColor=INK, alignment=TA_LEFT,
                           spaceAfter=5),
    "bullet": ParagraphStyle("bullet", fontName="Nanum", fontSize=9.2, leading=13.8, textColor=INK, leftIndent=10,
                             bulletIndent=0, spaceAfter=3),
    "h2": ParagraphStyle("h2", fontName="NanumXB", fontSize=12.5, leading=17, textColor=NAVY, spaceBefore=10,
                         spaceAfter=6, keepWithNext=1),
    "h3": ParagraphStyle("h3", fontName="NanumB", fontSize=10, leading=14, textColor=INK, spaceBefore=6,
                         spaceAfter=3, keepWithNext=1),
    "cell": ParagraphStyle("cell", fontName="Nanum", fontSize=7.8, leading=10.5, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="NanumB", fontSize=7.8, leading=10.5, textColor=INK),
    "small": ParagraphStyle("small", fontName="Nanum", fontSize=7, leading=9.5, textColor=INK2),
    "boxk": ParagraphStyle("boxk", fontName="Nanum", fontSize=8, leading=11, textColor=INK2),
    "boxv": ParagraphStyle("boxv", fontName="NanumXB", fontSize=17, leading=21, textColor=NAVY),
}


def inline(t):
    t = t.replace("−", "-").replace("↑", "").replace("↓", "")   # 나눔고딕에 없는 글리프
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`(.+?)`", r"\1", t)
    return t


def md_table(lines, widths=None):
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines if not re.match(r"^\|\s*-", l)]
    data = [[Paragraph(inline(c), ST["cellb"] if i == 0 else ST["cell"]) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1, NAVY), ("LINEBELOW", (0, 0), (-1, 0), 0.5, NAVY),
                           ("LINEBELOW", (0, -1), (-1, -1), 1, NAVY), ("BACKGROUND", (0, 0), (-1, 0), TINT),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 3),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                           ("LINEBELOW", (0, 1), (-1, -2), 0.25, RULE)]))
    return t


def md_flow(text, width):
    out, lines, i = [], text.splitlines(), 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            ncol = block[0].count("|") - 1
            first = width * 0.34
            out.append(md_table(block, [first] + [(width - first) / (ncol - 1)] * (ncol - 1)))
            out.append(Spacer(1, 6))
            continue
        if l.startswith("### "):
            out.append(Paragraph(inline(l[4:]), ST["h3"]))
        elif l.startswith("- "):
            out.append(Paragraph(inline(l[2:]), ST["bullet"], bulletText="•"))
        elif re.match(r"^\d+\. ", l):
            n, rest = l.split(". ", 1)
            out.append(Paragraph(inline(rest), ST["bullet"], bulletText=n + "."))
        elif l.strip():
            out.append(Paragraph(inline(l), ST["body"]))
        i += 1
    return out


def sections(md):
    parts = re.split(r"^## ", md, flags=re.M)
    return {p.splitlines()[0].strip(): "\n".join(p.splitlines()[1:]).strip() for p in parts[1:]}


def img(path, width):
    from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(str(path)).getSize()
    return Image(str(path), width=width, height=width * ih / iw)


def build(T):
    tag = f"live.{T:%Y-%m}"
    md = Path(f"outputs/report_{T:%Y-%m}.md").read_text(encoding="utf-8")
    sec = sections(md)
    f = FactStore("data/factstore.sqlite").all_facts()
    row = next(r for r in csv.DictReader(open("ledger/live_calls.csv", encoding="utf-8")) if r["T"] == str(T.date()))
    charts = Path("outputs/charts") / f"{T:%Y-%m}"
    issue = (T.to_period("M") + 1)
    out = Path("outputs/pdf") / f"매크로국면리포트_{T:%Y-%m}.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    version = re.search(r"코드 버전 (\w+)", md).group(1)

    def cover(c, d):
        c.saveState()
        c.setFillColor(NAVY)
        c.rect(0, H - 46 * mm, W, 46 * mm, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#9fb3d9"))
        c.setFont("NanumB", 8.5)
        c.drawString(M, H - 13 * mm, "MACRO REGIME MONITOR  |  월간 국면 리포트")
        c.setFillColor(colors.white)
        c.setFont("NanumXB", 22)
        c.drawString(M, H - 26 * mm, f"{T:%Y년 %m월} 말 판단: {row['regime']} 국면")
        c.setFont("Nanum", 10)
        c.drawString(M, H - 35 * mm, f"{issue.year}년 {issue.month}월호  ·  한국은행 ECOS · 미국 FRED 공개 데이터  ·  코드 {version}")
        c.setFont("Nanum", 8.5)
        c.drawRightString(W - M, H - 35 * mm, "작성: 준오 · 매크로 국면 판단 에이전트")
        footer(c, d)
        c.restoreState()

    def footer(c, d):
        c.setStrokeColor(RULE)
        c.line(M, 14 * mm, W - M, 14 * mm)
        c.setFont("Nanum", 6.8)
        c.setFillColor(INK2)
        c.drawString(M, 10 * mm, "본 자료는 교육·연구 목적의 모의 판단이며 투자 권유가 아닙니다. 모든 수치는 자동 검증(V1~V3)을 거친 숫자 저장소 값입니다.")
        c.drawRightString(W - M, 10 * mm, f"{d.page}")

    def inner(c, d):
        c.saveState()
        c.setFillColor(NAVY)
        c.setFont("NanumB", 8)
        c.drawString(M, H - 11 * mm, f"매크로 국면 리포트  |  {T:%Y년 %m월} 말 판단")
        c.setStrokeColor(NAVY)
        c.setLineWidth(1.2)
        c.line(M, H - 13 * mm, W - M, H - 13 * mm)
        footer(c, d)
        c.restoreState()

    doc = BaseDocTemplate(str(out), pagesize=A4, title=f"매크로 국면 리포트 {T:%Y-%m}", author="준오",
                          leftMargin=M, rightMargin=M)
    fw = W - 2 * M
    doc.addPageTemplates([
        PageTemplate("cover", [Frame(M, 18 * mm, fw, H - 18 * mm - 52 * mm, id="c", leftPadding=0, rightPadding=0)],
                     onPage=cover),
        PageTemplate("inner", [Frame(M, 18 * mm, fw, H - 18 * mm - 18 * mm, id="i", leftPadding=0, rightPadding=0)],
                     onPage=inner)])

    # 표지: 왼쪽 결론 박스 + 개요, 오른쪽 주요 지표
    lw, rw = fw * 0.60, fw * 0.37
    box = Table([[Paragraph("국면", ST["boxk"]), Paragraph("확신도", ST["boxk"]), Paragraph("기울기(60/40 대비)", ST["boxk"])],
                 [Paragraph(row["regime"], ST["boxv"]), Paragraph(row["confidence"], ST["boxv"]),
                  Paragraph("주식 확대" if f[f"{tag}.w_eq"] > 60 else ("주식 축소" if f[f"{tag}.w_eq"] < 60 else "중립"), ST["boxv"])]],
                colWidths=[lw / 3] * 3)
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TINT), ("LINEABOVE", (0, 0), (-1, 0), 2, NAVY),
                             ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
                             ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
    left = [box, Spacer(1, 8), Paragraph("개요", ST["h2"])] + md_flow(sec["개요"], lw)
    pv = lambda k: f"{f[k]:.1f}%"
    kt = [["지표", "최신", "3개월 평균", "직전 3개월"],
          ["한국 수출 전년비", pv(f"{tag}.k_exp_yoy"), pv(f"{tag}.k_exp_yoy_3m"), pv(f"{tag}.k_exp_yoy_prev3m")],
          ["미국 산업생산 전년비", pv(f"{tag}.u_ip_yoy"), pv(f"{tag}.u_ip_yoy_3m"), pv(f"{tag}.u_ip_yoy_prev3m")],
          ["한국 물가 전년비", pv(f"{tag}.k_cpi_yoy"), pv(f"{tag}.k_cpi_yoy_3m"), pv(f"{tag}.k_cpi_yoy_prev3m")]]
    kt2 = [["금융여건", "현재", "경보선", ""],
           ["신용스프레드", f"{f[tag + '.credit']:.2f}%p", f"{f[tag + '.credit_p80']:.2f}%p", ""],
           ["원/달러 3개월", pv(f"{tag}.fx_3m"), f"+{f['rule.fx_jump'] * 100:.0f}%", ""]]
    kt3 = [["모의 배분", "주식", "채권", "현금"],
           ["규칙 계산값", pv(f"{tag}.w_eq"), pv(f"{tag}.w_bd"), pv(f"{tag}.w_cs")],
           ["기준(60/40)", "60.0%", "40.0%", "0.0%"]]
    hk = [["채점 구간 2016~2026", "규칙", "60/40", ""],
          ["샤프 지수", f"{f['holdout.strat_sharpe']:.2f}", f"{f['holdout.b6040_sharpe']:.2f}", ""],
          ["최대 낙폭", f"{f['holdout.strat_mdd'] * 100:.1f}%", f"{f['holdout.b6040_mdd'] * 100:.1f}%", ""]]
    cw = [rw * 0.37, rw * 0.21, rw * 0.21, rw * 0.21]

    def small_table(d):
        t = Table([[Paragraph(inline(str(x)), ST["cellb"] if i == 0 else ST["cell"]) for x in r] for i, r in enumerate(d)],
                  colWidths=cw)
        t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1, NAVY), ("BACKGROUND", (0, 0), (-1, 0), TINT),
                               ("LINEBELOW", (0, -1), (-1, -1), 0.6, NAVY), ("TOPPADDING", (0, 0), (-1, -1), 2),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 2), ("LEFTPADDING", (0, 0), (-1, -1), 3)]))
        return t

    right = [Paragraph("주요 지표", ST["h2"])]
    for d in (kt, kt2, kt3, hk):
        right += [small_table(d), Spacer(1, 7)]
    right.append(Paragraph("지표는 판단 시점에 공개돼 있던 값 기준. 미국 지표는 당시 발표값(ALFRED).", ST["small"]))
    top = Table([[left, right]], colWidths=[lw + fw * 0.03, rw])
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story = [top, Spacer(1, 8), img(charts / "c1_regime_history.png", fw),
             Paragraph("자료: 한국은행 ECOS, 미국 FRED. 2016~2026년 10월은 사전 등록 규칙으로 재현한 판단, 이후는 실시간 기록.", ST["small"]),
             NextPageTemplate("inner"), PageBreak()]

    names = list(sec)
    for name in names:
        if name == "개요":
            continue
        story.append(Paragraph(inline(name), ST["h2"]))
        if name.startswith("1."):
            story += md_flow(sec[name], fw)
            story += [KeepTogether([img(charts / "c2_indicators.png", fw),
                                    Paragraph("세 지표의 전년비 3개월 평균. 점은 이번 판단에 쓴 최신 값.", ST["small"])]),
                      Spacer(1, 6)]
        elif name.startswith("2."):
            story += md_flow(sec[name], fw)
            pair = Table([[img(charts / "c3_backtest.png", fw * 0.6), img(charts / "c4_regime_bars.png", fw * 0.38)]],
                         colWidths=[fw * 0.61, fw * 0.39])
            pair.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
            story += [KeepTogether([pair, Paragraph(
                f"왼쪽: 규칙·60/40·평균 비중 고정 포트폴리오의 누적 성과(배당 제외, 거래비용 {PARAMS['tcost'] * 100:.1f}% 반영). "
                "오른쪽: 각 국면으로 판단한 달의 다음 달 주식 수익률 - 채권 수익률 평균.", ST["small"])])]
        else:
            story += md_flow(sec[name], fw)
    doc.build(story)
    # V3-PDF: PDF 안의 단위 붙은 숫자는 모두 V3를 통과한 md 또는 Fact Store 표에서 온 것이어야 한다
    from pypdf import PdfReader
    pdf_text = "".join(pg.extract_text() for pg in PdfReader(str(out)).pages)
    num = re.compile(r"[-+]?\d+(?:\.\d+)?(?:%p|%)")
    allowed = set(num.findall(md.replace("−", "-")))
    for d in (kt, kt2, kt3, hk):
        for r in d:
            allowed |= set(num.findall(" ".join(map(str, r))))
    allowed.add(f"{PARAMS['tcost'] * 100:.1f}%")
    stray = sorted(set(num.findall(pdf_text)) - allowed)
    if stray:
        out.unlink()
        sys.exit(f"V3-PDF 실패: 출처 없는 숫자 {stray}")
    print("V3-PDF 통과: 출처 없는 숫자 0개")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--T", required=True)
    print("PDF:", build(pd.Timestamp(ap.parse_args().T)))
