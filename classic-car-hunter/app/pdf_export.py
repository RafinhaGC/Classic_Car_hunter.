"""Pure-Python PDF (v1.4) and CSV export generator for Classic Car Hunter."""

from __future__ import annotations

import csv
from datetime import datetime
import io
import textwrap
from typing import Any

# Page geometry: A4 Portrait (595 x 842 pt)
PAGE_W = 595
PAGE_H = 842
MARGIN_L = 36
MARGIN_R = 36
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R

# Explicit Latin-1 / WinAnsi safe fallback map for characters outside cp1252 or problematic in basic Type1 Helvetica
_CHAR_MAP = {
    "—": "-",
    "–": "-",
    "•": "*",
    "→": "->",
    "↗": "->",
    "🇺🇸": "[US]",
    "🇧🇷": "[BR]",
    "🔨": "[LEILAO]",
    "🌎": "",
    "📍": "",
    "⭐": "*",
    "☆": "",
    "🎯": "",
    "🔥": "",
    "💰": "",
    "💵": "",
    "🚢": "",
    "🏎️": "",
    "🏁": "",
    "🚗": "",
    "🔍": "",
    "🔎": "",
    "📝": "",
    "🚀": "",
    "🛡️": "",
    "👑": "",
    "“": '"',
    "”": '"',
    "‘": "'",
    "’": "'",
    "\u00a0": " ",
}


def _pdf_safe_bytes(text: Any) -> bytes:
    """Convert arbitrary Unicode text into WinAnsi (cp1252) escaped PDF string bytes."""
    s = str(text or "")
    for k, v in _CHAR_MAP.items():
        s = s.replace(k, v)
    out = bytearray()
    for ch in s:
        try:
            b = ch.encode("cp1252")
        except UnicodeEncodeError:
            b = b" "
        for byte_val in b:
            if byte_val in (40, 41, 92):  # (, ), \
                out.extend(b"\\" + bytes([byte_val]))
            elif 32 <= byte_val <= 255:
                out.append(byte_val)
            else:
                out.append(32)
    return bytes(out)


def _pdf_uri_bytes(url: str) -> bytes:
    """Encode URI strictly as ASCII safe for PDF /URI action."""
    clean = str(url or "").strip().replace("\\", "%5C").replace("(", "%28").replace(")", "%29")
    return clean.encode("ascii", errors="ignore")


class _PdfPageCanvas:
    def __init__(self) -> None:
        self.ops: list[bytes] = []
        self.links: list[tuple[float, float, float, float, str]] = []

    def rect_fill(self, x: float, y: float, w: float, h: float, r: float, g: float, b: float) -> None:
        self.ops.append(f"{r:.3f} {g:.3f} {b:.3f} rg {x:.1f} {y:.1f} {w:.1f} {h:.1f} re f\n".encode("ascii"))

    def rect_stroke(self, x: float, y: float, w: float, h: float, r: float, g: float, b: float, lw: float = 0.6) -> None:
        self.ops.append(
            f"{lw:.2f} w {r:.3f} {g:.3f} {b:.3f} RG {x:.1f} {y:.1f} {w:.1f} {h:.1f} re S\n".encode("ascii")
        )

    def line(self, x1: float, y1: float, x2: float, y2: float, r: float, g: float, b: float, lw: float = 0.6) -> None:
        self.ops.append(
            f"{lw:.2f} w {r:.3f} {g:.3f} {b:.3f} RG {x1:.1f} {y1:.1f} m {x2:.1f} {y2:.1f} l S\n".encode("ascii")
        )

    def text(
        self,
        x: float,
        y: float,
        txt: Any,
        size: float = 9.5,
        bold: bool = False,
        rgb: tuple[float, float, float] = (0.1, 0.14, 0.22),
    ) -> None:
        font = "F2" if bold else "F1"
        r, g, b = rgb
        payload = _pdf_safe_bytes(txt)
        self.ops.append(
            b"BT /"
            + font.encode("ascii")
            + f" {size:.1f} Tf {r:.3f} {g:.3f} {b:.3f} rg 1 0 0 1 {x:.1f} {y:.1f} Tm (".encode("ascii")
            + payload
            + b") Tj ET\n"
        )

    def add_link(self, x: float, y: float, w: float, h: float, url: str) -> None:
        if url and str(url).lower().startswith(("http://", "https://")):
            self.links.append((x, y, x + w, y + h, str(url).strip()))


def _build_pdf_bytes(pages: list[_PdfPageCanvas]) -> bytes:
    """Assemble valid PDF 1.4 document with Helvetica WinAnsi fonts and clickable URI link annotations."""
    objects: list[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    # 1: Catalog (placeholder updated at end), 2: Pages (placeholder), 3: F1 Helvetica, 4: F2 Helvetica-Bold
    catalog_id = add_obj(b"")
    pages_id = add_obj(b"")
    f1_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    f2_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")

    page_ids: list[int] = []
    for p in pages:
        stream_data = b"".join(p.ops)
        content_obj = (
            f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
            + stream_data
            + b"\nendstream"
        )
        content_id = add_obj(content_obj)

        annot_ids: list[int] = []
        for x1, y1, x2, y2, uri in p.links:
            uri_bytes = _pdf_uri_bytes(uri)
            annot_body = (
                f"<< /Type /Annot /Subtype /Link /Rect [{x1:.1f} {y1:.1f} {x2:.1f} {y2:.1f}] "
                f"/Border [0 0 0] /A << /S /URI /URI (".encode("ascii")
                + uri_bytes
                + b") >> >>"
            )
            annot_ids.append(add_obj(annot_body))

        annots_entry = (
            " /Annots [" + " ".join(f"{aid} 0 R" for aid in annot_ids) + "]"
            if annot_ids
            else ""
        )
        page_body = (
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] "
            f"/Resources << /Font << /F1 {f1_id} 0 R /F2 {f2_id} 0 R >> >> "
            f"/Contents {content_id} 0 R{annots_entry} >>"
        ).encode("ascii")
        page_ids.append(add_obj(page_body))

    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids_str}] /Count {len(page_ids)} >>".encode("ascii")
    objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("ascii")

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for idx, obj_body in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("ascii"))
        out.extend(obj_body)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def generate_listings_pdf(
    watchlist: dict[str, Any],
    listings: list[dict[str, Any]],
    filters_summary: str = "",
) -> bytes:
    """Generate a clean A4 PDF report with clickable listing URLs for offline/client evaluation."""
    pages: list[_PdfPageCanvas] = []
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")

    def start_page(is_first: bool = False) -> tuple[_PdfPageCanvas, float]:
        pg = _PdfPageCanvas()
        pages.append(pg)
        if is_first:
            # Ford Blue Header Banner
            pg.rect_fill(0, PAGE_H - 96, PAGE_W, 96, 0.0, 0.204, 0.471)
            pg.rect_fill(0, PAGE_H - 99, PAGE_W, 3, 0.769, 0.800, 0.851)
            pg.text(MARGIN_L, PAGE_H - 32, "CLASSIC CAR HUNTER  |  RELATORIO DE VEICULOS (EUA)", 14.5, True, (1, 1, 1))

            wl_title = watchlist.get("name") or f"{watchlist.get('make', '')} {watchlist.get('model_primary', '')}".strip()
            yr_min = watchlist.get("year_min", "")
            yr_max = watchlist.get("year_max", "")
            yr_lbl = f"{yr_min}" if yr_min == yr_max else f"{yr_min}-{yr_max}"
            scope_lbl = "Nationwide (Todos os 50 Estados EUA)" if (watchlist.get("search_scope") or "nationwide") != "regional" else f"Regional ({watchlist.get('target_city', 'Deerfield Beach')}, {watchlist.get('target_state', 'FL')})"
            pg.text(MARGIN_L, PAGE_H - 54, f"Pesquisa: {wl_title[:78]}  |  Ano: {yr_lbl}", 10, True, (0.85, 0.92, 1.0))
            pg.text(MARGIN_L, PAGE_H - 72, f"Abrangencia: {scope_lbl}  |  Total listado: {len(listings)} veiculo(s)  |  Gerado em: {now_str}", 8.5, False, (0.85, 0.92, 1.0))
            if filters_summary:
                pg.text(MARGIN_L, PAGE_H - 87, f"Filtros ativos: {filters_summary[:95]}", 8, False, (0.78, 0.86, 0.96))
            return pg, PAGE_H - 118
        else:
            pg.rect_fill(0, PAGE_H - 40, PAGE_W, 40, 0.0, 0.204, 0.471)
            pg.text(MARGIN_L, PAGE_H - 25, "CLASSIC CAR HUNTER  |  LISTA DE VEICULOS (CONTINUACAO)", 10, True, (1, 1, 1))
            return pg, PAGE_H - 58

    pg, cur_y = start_page(is_first=True)

    if not listings:
        pg.rect_fill(MARGIN_L, cur_y - 46, CONTENT_W, 46, 0.96, 0.97, 0.99)
        pg.rect_stroke(MARGIN_L, cur_y - 46, CONTENT_W, 46, 0.80, 0.85, 0.92)
        pg.text(MARGIN_L + 14, cur_y - 28, "Nenhum veiculo encontrado para os filtros aplicados nesta pesquisa.", 10.5, True, (0.2, 0.25, 0.35))
    else:
        for idx, it in enumerate(listings, start=1):
            title_lines = textwrap.wrap(str(it.get("title") or "Veiculo sem titulo"), width=74)[:2]
            notes_raw = str(it.get("notes") or "").strip()
            notes_lines = textwrap.wrap(f"Obs.: {notes_raw}", width=86)[:2] if notes_raw else []
            url_str = str(it.get("url") or "").strip()
            card_h = 84 + (len(title_lines) - 1) * 12 + len(notes_lines) * 11

            if cur_y - card_h < 46:
                pg, cur_y = start_page(is_first=False)

            card_bottom = cur_y - card_h
            # Alternating subtle background
            if idx % 2 == 1:
                pg.rect_fill(MARGIN_L, card_bottom, CONTENT_W, card_h, 0.975, 0.982, 0.995)
            else:
                pg.rect_fill(MARGIN_L, card_bottom, CONTENT_W, card_h, 1.0, 1.0, 1.0)
            pg.rect_stroke(MARGIN_L, card_bottom, CONTENT_W, card_h, 0.82, 0.86, 0.92, lw=0.6)

            # Left accent bar
            pg.rect_fill(MARGIN_L, card_bottom, 4, card_h, 0.12, 0.39, 0.84)

            y_txt = cur_y - 16
            src = str(it.get("source") or "").upper()
            score = int(it.get("match_score") or 0)
            fav_tag = " [FAVORITO]" if it.get("is_favorite") else ""
            pg.text(MARGIN_L + 12, y_txt, f"#{idx}  [{src}]  Score {score}/100{fav_tag}", 8.5, True, (0.07, 0.32, 0.70))

            price_disp = str(it.get("price_display") or "Sob consulta")
            pg.text(PAGE_W - MARGIN_R - 140, y_txt, price_disp[:24], 10, True, (0.04, 0.45, 0.27))
            y_txt -= 14

            for tl in title_lines:
                pg.text(MARGIN_L + 12, y_txt, tl, 10, True, (0.06, 0.10, 0.18))
                y_txt -= 12

            loc = str(it.get("location") or "EUA")
            dist = it.get("distance_miles")
            dist_str = f" ({int(round(dist))} mi do porto base)" if dist is not None else ""
            yr_str = str(it.get("year") or "-")
            imp = it.get("import_estimate") or {}
            imp_str = f"  |  BR est.: {imp.get('total_landed_display')}" if imp.get("total_landed_display") else ""
            pg.text(MARGIN_L + 12, y_txt, f"Ano: {yr_str}  |  Local: {loc}{dist_str}{imp_str}"[:96], 8.5, False, (0.28, 0.34, 0.45))
            y_txt -= 12

            for nl in notes_lines:
                pg.text(MARGIN_L + 12, y_txt, nl, 8.2, False, (0.35, 0.25, 0.05))
                y_txt -= 11

            if url_str:
                disp_url = url_str if len(url_str) <= 90 else url_str[:87] + "..."
                pg.text(MARGIN_L + 12, card_bottom + 9, f"Abrir anuncio original: {disp_url}", 8.0, True, (0.07, 0.32, 0.70))
                pg.add_link(MARGIN_L + 10, card_bottom + 5, CONTENT_W - 20, 14, url_str)

            cur_y = card_bottom - 8

    # Footers on all pages
    total_pages = len(pages)
    for i, p in enumerate(pages, start=1):
        p.line(MARGIN_L, 30, PAGE_W - MARGIN_R, 30, 0.82, 0.86, 0.92, 0.5)
        p.text(MARGIN_L, 18, f"Classic Car Hunter  *  Gerado em {now_str}  *  Links originais clicaveis", 7.5, False, (0.45, 0.52, 0.62))
        p.text(PAGE_W - MARGIN_R - 70, 18, f"Pagina {i} de {total_pages}", 7.5, True, (0.35, 0.42, 0.52))

    return _build_pdf_bytes(pages)


def generate_listings_csv(listings: list[dict[str, Any]]) -> bytes:
    """Generate UTF-8 BOM CSV spreadsheet from filtered vehicle listings."""
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_MINIMAL)
    writer.writerow([
        "Titulo",
        "Ano",
        "Marca",
        "Modelo",
        "Portal",
        "Preco_USD",
        "Preco_Exibido",
        "Localizacao",
        "Estado",
        "Distancia_Milhas",
        "Estimativa_BR",
        "Score",
        "Favorito",
        "Observacoes",
        "Link_Original",
    ])
    for it in listings:
        imp = it.get("import_estimate") or {}
        writer.writerow([
            it.get("title") or "",
            it.get("year") or "",
            it.get("make") or "",
            it.get("model") or "",
            it.get("source") or "",
            it.get("price_usd") if it.get("price_usd") is not None else "",
            it.get("price_display") or "",
            it.get("location") or "",
            it.get("state") or "",
            round(float(it["distance_miles"]), 1) if it.get("distance_miles") is not None else "",
            imp.get("total_landed_display") or "",
            it.get("match_score") or 0,
            "Sim" if it.get("is_favorite") else "Nao",
            it.get("notes") or "",
            it.get("url") or "",
        ])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")
