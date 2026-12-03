"""
Build both 6-page bilingual vector PDF dossiers (ES and EN) and 150-DPI previews
for TerraCycle-Open, then scrub all script/library metadata in-place while
preserving every PDF xref byte offset.

Author: Santiago Zazo (2026)
"""

from __future__ import annotations

import json
import re
import textwrap
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch
from PIL import Image


ROOT = Path(__file__).resolve().parent
DOCS_DIR = ROOT / "docs"
PREV_DIR = ROOT / "previews"

NAVY = "#0f172a"
SLATE = "#334155"
MUTED = "#64748b"
BORDER = "#cbd5e1"
LIGHT_BG = "#f8fafc"
TEAL = "#0f766e"
TEAL_LIGHT = "#f0fdfa"
BLUE = "#1d4ed8"
BLUE_LIGHT = "#eff6ff"
GREEN = "#15803d"
GREEN_LIGHT = "#f0fdf4"
AMBER = "#b45309"
AMBER_LIGHT = "#fffbeb"


def scrub_pdf_metadata_inplace(pdf_path: Path, title: str, subject: str) -> None:
    """
    Replace /Producer and /Creator dictionary values with empty parentheses
    padded by spaces of identical byte length so every xref offset stays valid.
    Also scrub any remaining library name bytes in PDF comments.
    """
    raw = bytearray(pdf_path.read_bytes())

    def blank_info_field(buf: bytearray, key: bytes) -> None:
        idx = buf.find(key)
        while idx != -1:
            p_start = buf.find(b"(", idx)
            if p_start == -1 or p_start - idx > 20:
                idx = buf.find(key, idx + len(key))
                continue
            depth = 0
            p_end = -1
            i = p_start
            while i < len(buf):
                ch = buf[i]
                if ch == 0x5C:  # backslash escape
                    i += 2
                    continue
                if ch == 0x28:  # '('
                    depth += 1
                elif ch == 0x29:  # ')'
                    depth -= 1
                    if depth == 0:
                        p_end = i
                        break
                i += 1
            if p_end != -1:
                span_len = p_end - p_start + 1
                replacement = b"()" + b" " * (span_len - 2)
                buf[p_start : p_end + 1] = replacement
            idx = buf.find(key, idx + len(key))

    blank_info_field(raw, b"/Producer")
    blank_info_field(raw, b"/Creator")

    # Replace any remaining case-insensitive 'matplotlib' token with equal spaces
    for m in re.finditer(b"matplotlib", bytes(raw), flags=re.IGNORECASE):
        raw[m.start() : m.end()] = b" " * (m.end() - m.start())

    pdf_path.write_bytes(bytes(raw))


def new_page() -> Tuple[plt.Figure, plt.Axes]:
    fig = plt.figure(figsize=(8.5, 11.0), facecolor="white")
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.axis("off")
    return fig, ax


def draw_header(ax: plt.Axes, title: str, subtitle: str, tag: str, accent: str = TEAL) -> None:
    ax.add_patch(plt.Rectangle((0.0, 0.905), 1.0, 0.095, facecolor=NAVY, edgecolor="none"))
    ax.add_patch(plt.Rectangle((0.0, 0.900), 1.0, 0.005, facecolor=accent, edgecolor="none"))
    ax.text(0.055, 0.968, tag.upper(), fontsize=7.8, fontweight="bold", color="#94a3b8", va="top", parse_math=False)
    ax.text(0.055, 0.946, title, fontsize=13.4, fontweight="bold", color="white", va="top", parse_math=False)
    ax.text(0.055, 0.919, subtitle, fontsize=8.8, color="#cbd5e1", va="top", parse_math=False)


def draw_footer(ax: plt.Axes, left_text: str, page_num: int, total_pages: int, page_word: str) -> None:
    ax.plot([0.055, 0.945], [0.042, 0.042], color=BORDER, lw=0.7)
    ax.text(0.055, 0.028, left_text, fontsize=7.5, color=MUTED, va="center", parse_math=False)
    ax.text(0.945, 0.028, f"{page_word} {page_num} / {total_pages}", fontsize=7.5, color=MUTED, ha="right", va="center", parse_math=False)


def draw_section(ax: plt.Axes, x: float, y: float, text: str, accent: str = TEAL) -> float:
    ax.add_patch(plt.Rectangle((x, y - 0.017), 0.006, 0.020, facecolor=accent, edgecolor="none"))
    ax.text(x + 0.014, y, text, fontsize=10.5, fontweight="bold", color=NAVY, va="top", parse_math=False)
    ax.plot([x, 0.945], [y - 0.023, y - 0.023], color=BORDER, lw=0.6)
    return y - 0.032


def draw_para(
    ax: plt.Axes,
    x: float,
    y: float,
    text: str,
    width_chars: int = 96,
    fontsize: float = 8.7,
    color: str = SLATE,
    line_step: float = 0.0158,
) -> float:
    lines: List[str] = []
    for para in text.split("\n"):
        if not para.strip():
            lines.append("")
        else:
            lines.extend(textwrap.wrap(para, width=width_chars))
    cur_y = y
    for line in lines:
        if line:
            ax.text(x, cur_y, line, fontsize=fontsize, color=color, va="top", parse_math=False)
        cur_y -= line_step
    return cur_y


def draw_kpis(
    ax: plt.Axes,
    y_top: float,
    cards: Sequence[Tuple[str, str, str, str, str]],
    height: float = 0.086,
) -> float:
    n = len(cards)
    x0 = 0.055
    gap = 0.015
    card_w = (0.890 - gap * (n - 1)) / n
    for i, (val, lbl, sub, bg, acc) in enumerate(cards):
        cx = x0 + i * (card_w + gap)
        box = FancyBboxPatch(
            (cx, y_top - height),
            card_w,
            height,
            boxstyle="round,pad=0.004,rounding_size=0.008",
            facecolor=bg,
            edgecolor=acc,
            linewidth=1.0,
        )
        ax.add_patch(box)
        ax.text(cx + 0.011, y_top - 0.014, val, fontsize=11.0, fontweight="bold", color=acc, va="top", parse_math=False)
        ax.text(cx + 0.011, y_top - 0.042, lbl, fontsize=7.9, fontweight="bold", color=NAVY, va="top", parse_math=False)
        ax.text(cx + 0.011, y_top - 0.062, sub, fontsize=6.9, color=MUTED, va="top", parse_math=False)
    return y_top - height - 0.016


def draw_table(
    ax: plt.Axes,
    x: float,
    y_top: float,
    col_widths: Sequence[float],
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    row_h: float = 0.0235,
    fontsize: float = 7.5,
    header_bg: str = NAVY,
) -> float:
    total_w = sum(col_widths)
    ax.add_patch(plt.Rectangle((x, y_top - row_h), total_w, row_h, facecolor=header_bg, edgecolor=BORDER, lw=0.5))
    cx = x
    for w, h in zip(col_widths, headers):
        ax.text(cx + 0.006, y_top - row_h / 2.0, h, fontsize=fontsize, fontweight="bold", color="white", va="center", parse_math=False)
        cx += w
    cur_y = y_top - row_h
    for r_idx, row in enumerate(rows):
        bg = "white" if r_idx % 2 == 0 else LIGHT_BG
        ax.add_patch(plt.Rectangle((x, cur_y - row_h), total_w, row_h, facecolor=bg, edgecolor=BORDER, lw=0.4))
        cx = x
        for w, cell in zip(col_widths, row):
            ax.text(cx + 0.006, cur_y - row_h / 2.0, str(cell), fontsize=fontsize, color=SLATE, va="center", parse_math=False)
            cx += w
        cur_y -= row_h
    return cur_y - 0.013


def embed_img(fig: plt.Figure, img_path: Path, rect: Sequence[float], caption: str) -> None:
    sub_ax = fig.add_axes(list(rect))
    sub_ax.imshow(mpimg.imread(str(img_path)))
    sub_ax.axis("off")
    fig.text(
        rect[0] + rect[2] / 2.0,
        rect[1] - 0.012,
        caption,
        fontsize=7.3,
        color=MUTED,
        ha="center",
        va="top",
        style="italic",
        parse_math=False,
    )


def save_clean_pdf_and_previews(
    pdf_path: Path,
    pages: Sequence[plt.Figure],
    prefix: str,
    title: str,
    subject: str,
) -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    PREV_DIR.mkdir(parents=True, exist_ok=True)
    meta = {
        "Author": "Santiago Zazo",
        "Title": title,
        "Subject": subject,
        "Creator": "",
        "Keywords": "open-hardware, biochar, dMRV, plasma-activated water, capacitive deionization",
    }
    with PdfPages(str(pdf_path), metadata=meta) as pdf:
        for idx, fig in enumerate(pages, start=1):
            pdf.savefig(fig, dpi=300)
            prev = PREV_DIR / f"{prefix}_p{idx}.png"
            fig.savefig(str(prev), dpi=150)
            plt.close(fig)
            with Image.open(prev) as im:
                im.convert("RGB").save(str(prev), format="PNG", optimize=True)
    scrub_pdf_metadata_inplace(pdf_path, title, subject)


# ============================================================================
# SPANISH 6-PAGE DOSSIER
# ============================================================================
def build_es_pdf(m: Dict[str, object]) -> None:
    b = m["biochar_dmrv"]  # type: ignore[index]
    p = m["solar_paw"]     # type: ignore[index]
    c = m["solar_cdi"]     # type: ignore[index]
    figs = ROOT / "figures_es"
    footer = "TerraCycle-Open | Biochar dMRV, Fertilizante PAW y Desalinizador CDI | Santiago Zazo"
    pages: List[plt.Figure] = []

    # Page 1: Executive Overview & Circular Loop
    fig, ax = new_page()
    draw_header(
        ax,
        "TerraCycle-Open: Circuito Abierto de Carbono, Suelo y Agua",
        "Biochar Kon-Tiki + ESP32 dMRV, Fertilizante Solar PAW con Caliza y CDI Solar 1,2 V",
        "Dossier Técnico y Modelo Económico sin Patentes (2026)",
        accent=TEAL,
    )
    y = 0.875
    y = draw_kpis(
        ax,
        y,
        [
            (f"EUR {b['credit_eur_per_t_biochar']:.0f}/t", "Crédito CORC Biochar", f"Repago ~{b['payback_months']} meses", AMBER_LIGHT, AMBER),
            ("USD 24 Kit", "dMRV ESP32 + Tipo K", f"{b['minutes_above_650c']} min >= 650 C, SHA-256", BLUE_LIGHT, BLUE),
            (f"pH {p['buffered_final_ph']}", "PAW + Caliza CaCO3", f"{p['final_no3_ppm']} ppm NO3- (1,7 MJ/mol)", GREEN_LIGHT, GREEN),
            (f"{c['daily_energy_wh']} Wh/día", "CDI Solar 50 L/día", f"{c['ap_day30_pore_retention_pct']}% poros al día 30", TEAL_LIGHT, TEAL),
        ],
    )
    y = draw_section(ax, 0.055, y, "1. Circuito Circular Cerrado y Regla de Dominio Público", TEAL)
    y = draw_para(
        ax,
        0.055,
        y,
        "Las tres tecnologías incluidas en TerraCycle-Open se diseñaron para operar juntas o por separado sobre "
        "materiales estándar (chapa de acero al carbono 3 mm, microcontroladores ESP32, piedra caliza molida, "
        "láminas de grafito y paneles solares), sin regalías ni patentes restrictivas.\n"
        "1) Las ramas de poda urbana y rastrojos agroindustriales alimentan un horno cónico Kon-Tiki (1.000 L) "
        "instrumentado con un nodo ESP32 dMRV de USD 24 para producir biochar estable y habilitar créditos C-Sink.\n"
        "2) El reactor solar PAW fija nitrógeno del aire y lo neutraliza con piedra caliza (CaCO3) hasta pH 6,28 "
        "(nitrato de calcio líquido). Al apagar el horno Kon-Tiki con esta agua enriquecida, el biochar queda "
        "inoculado con nutrientes de liberación lenta.\n"
        "3) El mismo biochar activado localmente sirve como electrodo poroso para celdas solares CDI de 1,20 V, "
        "removiendo sales, fluoruro y nitratos en pozos salobres (<3-4 g/L TDS).",
        width_chars=96,
    )
    y -= 0.005
    y = draw_section(ax, 0.055, y, "2. Evaluación Honesta de Factibilidad e Higiene de Propiedad Intelectual", TEAL)
    y = draw_table(
        ax,
        0.055,
        y,
        [0.24, 0.34, 0.31],
        ["Subsistema", "Base Libre de Patentes", "Dónde Gana Hoy y Límite Real"],
        [
            ["Biochar Kon-Tiki + dMRV", "Instituto Ithaka (abierto 2014), ESP32 MIT", "Prioridad #1: autofinanciado por C-Sink"],
            ["PAW Solar + Caliza", "Birkeland-Eyde (1903, dominio público)", "Huertas, viveros, hidroponía y zonas aisladas"],
            ["CDI Solar + Polaridad Alt.", "Electrodos simétricos carbón/biochar", "Pozos salobres (<3-4 g/L); requiere test agua"],
        ],
        row_h=0.027,
    )
    draw_footer(ax, footer, 1, 6, "Página")
    pages.append(fig)

    # Page 2: Biochar Kon-Tiki + ESP32 dMRV
    fig, ax = new_page()
    draw_header(
        ax,
        "Módulo 1: Biochar Kon-Tiki y Telemetría dMRV (ESP32, < USD 25)",
        "Pirólisis Sin Humo por Cortina de Llama, Registro SHA-256 y Economía C-Sink (2026)",
        "Página 2 — Biochar y Verificación Digital de Carbono",
        accent=AMBER,
    )
    y = 0.875
    y = draw_section(ax, 0.055, y, "3. Física del Horno Kon-Tiki (1.000 L) y Estándares de Calidad EBC / C-Sink", AMBER)
    y = draw_para(
        ax,
        0.055,
        y,
        "El cono Kon-Tiki (paredes a 63 grados, diámetro superior 1.500 mm, altura ~960 mm, chapa de acero 3 mm, "
        "válvula inferior de 2 pulgadas para apagado por inundación) enciende la biomasa desde arriba. El vórtice "
        "genera una cortina de llama a 850-950 C que oxida humo, metano y alquitranes mientras el lecho inferior "
        "carboniza entre 550 y 720 C. Con 320 kg de poda seca (15% humedad) rinde ~54,4 kg de biochar por lote.\n"
        f"En nuestra simulación de lote de 3,5 horas (1.260 muestras cada 10 s), el núcleo supera 650 C durante "
        f"{b['minutes_above_650c']} minutos (pico {b['peak_temp_c']} C), asegurando H/Corg = {b['h_corg_ratio']} (< 0,40). "
        f"A precios CORC Biochar oct. 2026 (EUR 152,62/tCO2e, ~2,5 tCO2e/t biochar = EUR {b['credit_eur_per_t_biochar']}/t), "
        f"120 lotes anuales generan EUR {b['annual_credit_eur']:,.0f}/año (repago estimado en {b['payback_months']} meses).",
        width_chars=96,
    )
    embed_img(
        fig,
        figs / "fig1_biochar_dmrv.png",
        [0.055, 0.255, 0.89, 0.340],
        f"Figura 1: Curva térmica dMRV (10 s) y alerta de apagado en minuto {b['quench_minute']:.0f} (hash SHA-256: {b['sha256_prefix']}...).",
    )
    y = 0.205
    y = draw_section(ax, 0.055, y, "4. Validación Local y Antecedente Cercano (INTA Pergamino / CONICET 2026)", AMBER)
    y = draw_para(
        ax,
        0.055,
        y,
        "Un ensayo de 3 años publicado en Ciencia del Suelo (2026) por INTA CIAP, CONICET e INTA EEA Pergamino "
        "demostró que biochar de cáscara de maní al 3% incrementó +38% el carbono orgánico y +33% el nitrógeno total. "
        "El kit ESP32 (< USD 25: Termocupla K inox 316L + MAX31855 + GPS NEO-6M + microSD + buzzer) guía el minuto "
        "exacto de apagado para evitar ceniza y firma un JSON auditable para registros Global Artisan C-Sink.",
        width_chars=96,
    )
    draw_footer(ax, footer, 2, 6, "Página")
    pages.append(fig)

    # Page 3: Solar PAW + Limestone
    fig, ax = new_page()
    draw_header(
        ax,
        "Módulo 2: Fertilizante Solar de Aire y Agua (PAW) con Caliza",
        "Fijación Atmosférica Birkeland-Eyde, Neutralización CaCO3 y Límites Energéticos Reales",
        "Página 3 — Agua Activada por Plasma sin Patentes",
        accent=GREEN,
    )
    y = 0.875
    y = draw_section(ax, 0.055, y, "5. Química del Reactor Abierto y Solución al pH Ácido", GREEN)
    y = draw_para(
        ax,
        0.055,
        y,
        "Al ionizar aire (78% N2, 21% O2) con un arco deslizante pulsado o SDBD en cámara cerrada sobre agua "
        "pulverizada, se generan nitratos (NO3-), nitritos (NO2-) y peróxido de hidrógeno (H2O2). En agua blanda "
        f"o de lluvia el ácido nítrico lleva el pH a {p['raw_final_ph']}, dañando raíces. Al pasar el agua por una "
        f"columna de piedra caliza molida (CaCO3) o usar agua dura con bicarbonatos, el sistema estabiliza el pH en "
        f"{p['buffered_final_ph']} y convierte el ácido en Nitrato de Calcio líquido Ca(NO3)2.\n"
        f"En el lote simulado de 5 L (modo AC pulsado, ahorro 15% frente a continuo -> {p['pulsed_mj_per_mol_n']} MJ/mol N), "
        f"se alcanzan {p['final_no3_ppm']} ppm de NO3- (en pleno rango CONICET 2025 de 191-465 ppm) y {p['final_h2o2_ppm']} ppm de H2O2 "
        f"consumiendo {p['energy_wh_per_5l_batch']} Wh por lote (compatible con panel solar de 50-100 W y batería 12 V LiFePO4).",
        width_chars=96,
    )
    embed_img(
        fig,
        figs / "fig2_paw_limestone.png",
        [0.055, 0.265, 0.89, 0.340],
        f"Figura 2: Acumulación de NO3- ({p['final_no3_ppm']} ppm) y neutralización CaCO3 de pH {p['raw_final_ph']} a {p['buffered_final_ph']}.",
    )
    y = 0.215
    y = draw_section(ax, 0.055, y, "6. Seguridad Eléctrica, IP Limpia y Nicho Económico Real", GREEN)
    y = draw_para(
        ax,
        0.055,
        y,
        "Reglas obligatorias del prototipo (USD 60-90 en banco): microswitch de corte total de alta tensión (5-10 kV) al "
        "abrir la tapa, limitación de corriente, puesta a tierra y trampa de caliza/agua en venteo. Por su consumo actual "
        "(1,7-2,4 MJ/mol N), el PAW solar compite hoy en huertas, viveros, hidroponía, escuelas agrarias y regiones "
        "rurales con fletes altos (ej. África subsahariana), evitando diseños comerciales patentados de reactores de purines.",
        width_chars=96,
    )
    draw_footer(ax, footer, 3, 6, "Página")
    pages.append(fig)

    # Page 4: Solar CDI + Alternating Polarity
    fig, ax = new_page()
    draw_header(
        ax,
        "Módulo 3: Desalinizador Solar CDI (1,20 V) Anti-Sarro",
        "Desionización Capacitiva Simétrica, Recuperación de Energía (50%) y Control ESP32",
        "Página 4 — Agua Salobre, Fluoruro y Protocolo Sanitario",
        accent=BLUE,
    )
    y = 0.875
    y = draw_section(ax, 0.055, y, "7. Dimensionamiento (50 L/día) y Mitigación de Sarro por Software", BLUE)
    y = draw_para(
        ax,
        0.055,
        y,
        f"Para agua salobre de pozo (<3-4 g/L TDS), bajar de {c['inlet_tds_mg_l']:.0f} a {c['outlet_tds_mg_l']:.0f} mg/L "
        f"en {c['daily_potable_l']:.0f} L/día exige remover {c['salt_removed_g_day']} g/día de sal (20 ciclos/día con "
        f"{c['activated_carbon_g']:.0f} g de carbón activado o biochar local, recuperación hídrica del {c['water_recovery_pct']:.0f}%). "
        f"Limitando la celda a {c['cell_voltage_v']} V (debajo de 1,23 V para evitar electrólisis y cloro gas) y "
        f"recuperando 50% de la carga en descarga mediante puente H buck-boost + supercapacitor, el consumo cae de "
        f"{c['unrecovered_kwh_m3']} a {c['recovered_kwh_m3']} kWh/m3 (solo {c['daily_energy_wh']} Wh/día: basta un panel de 20 W).\n"
        f"En aguas duras (220 mg/L CaCO3), invertir periódicamente la polaridad desde el ESP32 (Polarización Alterna) "
        f"disuelve el sarro catódico in situ y preserva {c['ap_day30_pore_retention_pct']}% de capacidad porosa al día 30 "
        f"(frente a {c['unipolar_day30_pore_retention_pct']}% en operación unipolar).",
        width_chars=96,
    )
    embed_img(
        fig,
        figs / "fig3_cdi_ap_energy.png",
        [0.055, 0.255, 0.89, 0.340],
        f"Figura 3: Retención de poros por Polarización Alterna ({c['ap_day30_pore_retention_pct']}%) vs control unipolar ({c['unipolar_day30_pore_retention_pct']}%).",
    )
    y = 0.205
    y = draw_section(ax, 0.055, y, "8. Alcance Real y Barrera Sanitaria Obligatoria (Arsénico y Bacteriología)", BLUE)
    y = draw_para(
        ax,
        0.055,
        y,
        "Límite técnico: la CDI NO reemplaza ósmosis inversa en agua de mar (35 g/L) ni filtra patógenos por sí sola. "
        "El As(III) es neutro a pH natural y no se adsorbe sin oxidación previa (cloro <1 min u ozono ~15 s hacia As(V)) "
        "ni pulido con alúmina activada u óxido de hierro, seguido de desinfección UV-C/cloración y análisis certificado "
        "de laboratorio antes de consumo humano.",
        width_chars=96,
    )
    draw_footer(ax, footer, 4, 6, "Página")
    pages.append(fig)

    # Page 5: Regional & Global Impact (AR -> Africa -> Asia -> World)
    fig, ax = new_page()
    draw_header(
        ax,
        "Mapa de Viabilidad Global: Argentina, África, Asia y Premios USD",
        "Comparativa de Inversión Abierta, Sinergia Productiva y Despliegue Internacional",
        "Página 5 — Escalabilidad Regional y Sur Global",
        accent=TEAL,
    )
    y = 0.875
    y = draw_section(ax, 0.055, y, "9. Por qué el Impacto se Multiplica por Regiones", TEAL)
    y = draw_table(
        ax,
        0.055,
        y,
        [0.20, 0.34, 0.35],
        ["Región", "Problema Verificado", "Aporte Principal de TerraCycle-Open"],
        [
            ["Llanura Chacopampeana (AR)", "Arsénico >10 ppb, poda en rellenos, maní", "Biochar dMRV + ensayos INTA/CIC + PAW escuelas"],
            ["África Subsahariana", "Fertilizantes 2x caros (22 kg/ha), 80M fluorosis", "PAW in situ + CDI 20 W fluoruro + C-Sink directo"],
            ["Sur de Asia (India/Pak.)", "Smog por quema de rastrojo + As en pozos", "Kon-Tiki sin humo -> biochar + electrodos CDI"],
            ["Mercados Globales (UE/EEUU)", "Demanda corporativa de remoción permanente", "Créditos CORC Biochar / C-Sink a EUR 105-200/t"],
        ],
        row_h=0.029,
    )
    embed_img(
        fig,
        figs / "fig4_global_viability.png",
        [0.055, 0.335, 0.89, 0.340],
        "Figura 4: Costo de referencia por módulo abierto (escala logarítmica, USD 24 a USD 1.500).",
    )
    y = 0.280
    y = draw_section(ax, 0.055, y, "10. Matriz de Riesgos y Prioridad de Ejecución (90 Días)", TEAL)
    y = draw_table(
        ax,
        0.055,
        y,
        [0.20, 0.34, 0.35],
        ["Módulo", "Riesgo Crítico", "Mitigación y Plazo Piloto"],
        [
            ["1. Biochar dMRV", "Ceniza por mal apagado o PAHs por humo", "Alarma ESP32 >650 C + cortina llama (2-4 sem.)"],
            ["2. PAW Solar", "Alta tensión 5-10 kV y gases NOx/ozono", "Enclavamiento tapa + trampa caliza (4-8 sem.)"],
            ["3. CDI Solar", "As(III) neutro y carga microbiológica", "Pre-oxidación + UV-C + lab certificado (6-12 sem.)"],
        ],
        row_h=0.028,
    )
    draw_footer(ax, footer, 5, 6, "Página")
    pages.append(fig)

    # Page 6: References & Author
    fig, ax = new_page()
    draw_header(
        ax,
        "Fuentes Verificadas, Código Abierto y Datos de Contacto",
        "Publicaciones Científicas, Estándares de Carbono (2025-2026) y Repositorio MIT",
        "Página 6 — Referencias y Reproducibilidad",
        accent=NAVY,
    )
    y = 0.875
    y = draw_section(ax, 0.055, y, "11. Fuentes Científicas y de Mercado Verificadas", NAVY)
    y = draw_para(
        ax,
        0.055,
        y,
        "- Biochar e índices de carbono: Puro.earth CORC Biochar (oct. 2026, EUR 152,62/tCO2e); Carbon Standards "
        "International (Global Artisan C-Sink Standard); Manual Kon-Tiki V7 (Instituto Ithaka); Planboo (2026, "
        ">500 kg CO2e/t biomasa seca); INTA CIAP / CONICET / INTA EEA Pergamino (Ciencia del Suelo, 2026: +38% CO y "
        "+33% NT en cáscara de maní al 3%); Agronomy Journal (maíz bajo sequía +38,5% rinde); Aarohi Tech Lab IoT.\n"
        "- Agua Activada por Plasma (PAW): CONICET Argentina (mar. 2025, reactor 5 L en tomate/morrón, 191-465 ppm N); "
        "MDPI (ene. 2026, SDBD 10 W -> 1.000 ppm nitrato; jun. 2025); Green Chemistry RSC (jul. 2026); PMC (arco "
        "deslizante pulsado, -15% consumo); neutralización con bicarbonatos y piedra caliza CaCO3 (J. Appl. Phys.).\n"
        "- Desionización Capacitiva (CDI): Zhao et al. (desalinización por recuperación buck-boost/supercapacitor, ~50%); "
        "MDPI Water (2026, Polarización Alterna restaurando 87% de poros); RSC Advances / WWD (oxidación As(III)->As(V)); "
        "relevamientos de calidad de agua y arsénico en llanura pampeana (ITBA 2026).",
        width_chars=96,
        fontsize=8.2,
        line_step=0.015,
    )
    y -= 0.012
    y = draw_section(ax, 0.055, y, "12. Autor y Repositorio Abierto (MIT)", NAVY)
    draw_para(
        ax,
        0.055,
        y,
        "Santiago Zazo, Analista en Desarrollo de Aplicaciones, Especialista en Redes y Docente de Informática y "
        "Electrónica (Junín, Provincia de Buenos Aires, Argentina).\n"
        "Email: szazo39@gmail.com   |   Tel: +54 236 470-2064\n"
        "Repositorio del proyecto: https://github.com/Eelprofesor14/terracycle-open\n"
        "GitHub: https://github.com/Eelprofesor14   |   LinkedIn: https://www.linkedin.com/in/santiago-zazo",
        width_chars=96,
        fontsize=8.7,
    )
    draw_footer(ax, footer, 6, 6, "Página")
    pages.append(fig)

    save_clean_pdf_and_previews(
        DOCS_DIR / "TerraCycle_Open_Dossier_ES_Santiago_Zazo.pdf",
        pages,
        "tc_es",
        "TerraCycle-Open: Dossier Técnico Biochar dMRV, PAW Solar y CDI",
        "Hardware abierto para captura de carbono, fertilización solar y desalinización salobre",
    )


# ============================================================================
# ENGLISH 6-PAGE DOSSIER
# ============================================================================
def build_en_pdf(m: Dict[str, object]) -> None:
    b = m["biochar_dmrv"]  # type: ignore[index]
    p = m["solar_paw"]     # type: ignore[index]
    c = m["solar_cdi"]     # type: ignore[index]
    figs = ROOT / "figures_en"
    footer = "TerraCycle-Open | Biochar dMRV, Solar PAW & 1.2V CDI Suite | Santiago Zazo"
    pages: List[plt.Figure] = []

    # Page 1
    fig, ax = new_page()
    draw_header(
        ax,
        "TerraCycle-Open: Circular Carbon, Soil & Water Open Hardware",
        "Kon-Tiki Biochar + ESP32 dMRV, Solar Limestone-Buffered PAW & 1.2 V Alternating-Polarity CDI",
        "Patent-Free Technical & Economic Dossier (2026)",
        accent=TEAL,
    )
    y = 0.875
    y = draw_kpis(
        ax,
        y,
        [
            (f"EUR {b['credit_eur_per_t_biochar']:.0f}/t", "Biochar CORC Value", f"Payback ~{b['payback_months']} mo", AMBER_LIGHT, AMBER),
            ("USD 24 Kit", "ESP32 + Type-K dMRV", f"{b['minutes_above_650c']} min >= 650 C, SHA-256", BLUE_LIGHT, BLUE),
            (f"pH {p['buffered_final_ph']}", "CaCO3 Buffered PAW", f"{p['final_no3_ppm']} ppm NO3- (1.7 MJ/mol)", GREEN_LIGHT, GREEN),
            (f"{c['daily_energy_wh']} Wh/day", "50 L/day Solar CDI", f"{c['ap_day30_pore_retention_pct']}% pores at day 30", TEAL_LIGHT, TEAL),
        ],
    )
    y = draw_section(ax, 0.055, y, "1. Closed Circular Architecture Built Strictly on Public-Domain Physics", TEAL)
    y = draw_para(
        ax,
        0.055,
        y,
        "TerraCycle-Open connects three low-cost, open-source modules designed around commodity materials (3 mm carbon "
        "steel plate, ESP32 microcontrollers, crushed limestone, flexible graphite foil, and small solar panels), with "
        "zero proprietary royalties:\n"
        "1) Agricultural prunings and crop residues feed a 1,000 L Kon-Tiki flame-cap kiln instrumented with a USD 24 "
        "ESP32 dMRV logger to verify >650 C pyrolysis and generate SHA-256 signed Global Artisan C-Sink batch records.\n"
        "2) A solar plasma-activated water (PAW) reactor fixes atmospheric N2 into nitrates and passes the acidic stream "
        "through crushed CaCO3 to yield pH 6.28 liquid calcium nitrate. Quenching hot biochar with PAW charges its pores "
        "with slow-release nitrogen.\n"
        "3) Locally activated biochar serves as symmetric porous electrodes in a 1.20 V solar CDI stack to remove NaCl, "
        "fluoride, and nitrates from brackish rural wells (<3-4 g/L TDS).",
        width_chars=96,
    )
    y -= 0.005
    y = draw_section(ax, 0.055, y, "2. Honest Viability, IP Cleanliness & Scope Boundaries", TEAL)
    y = draw_table(
        ax,
        0.055,
        y,
        [0.23, 0.33, 0.33],
        ["Subsystem", "Open / Public-Domain Basis", "Where It Wins Today & Real Limits"],
        [
            ["Biochar Kon-Tiki + dMRV", "Ithaka open design (2014), MIT firmware", "Priority #1: self-funded via C-Sink credits"],
            ["Solar PAW + Limestone", "Birkeland-Eyde (1903 public domain)", "Greenhouses, nurseries, remote rural Africa"],
            ["Solar CDI + Alt. Polarity", "Symmetric carbon/biochar stacks", "Brackish wells (<3-4 g/L); requires lab water QA"],
        ],
        row_h=0.027,
    )
    draw_footer(ax, footer, 1, 6, "Page")
    pages.append(fig)

    # Page 2
    fig, ax = new_page()
    draw_header(
        ax,
        "Module 1: Kon-Tiki Biochar & Sub-USD 25 ESP32 dMRV Logger",
        "Smokeless Flame-Cap Pyrolysis, SHA-256 Audit Logs & 2026 Carbon Credit Economics",
        "Page 2 - Biochar Production & Digital MRV",
        accent=AMBER,
    )
    y = 0.875
    y = draw_section(ax, 0.055, y, "3. Kon-Tiki Kiln Geometry (1,000 L) & EBC / C-Sink Compliance", AMBER)
    y = draw_para(
        ax,
        0.055,
        y,
        "Fabricated in any local metal shop (63 deg wall angle, 1,500 mm top diameter, ~960 mm height, 3 mm mild steel, "
        "2-inch bottom quench valve), the top-lit Kon-Tiki establishes an 850-950 C flame curtain that burns smoke, "
        "methane, and tars while carbonizing biomass below at 550-720 C. Feeding 320 kg of dry wood at 15% moisture "
        "yields ~54.4 kg of high-porosity biochar (>80% fixed carbon).\n"
        f"In our 3.5-hour batch simulation (1,260 samples at 10 s intervals), the core stays >= 650 C for "
        f"{b['minutes_above_650c']} minutes (peak {b['peak_temp_c']} C), keeping H/Corg near {b['h_corg_ratio']} (< 0.40). "
        f"At Oct 2026 Puro.earth CORC Biochar pricing (EUR 152.62/tCO2e, ~2.5 tCO2e/t biochar = EUR {b['credit_eur_per_t_biochar']}/t), "
        f"120 batches/year generate EUR {b['annual_credit_eur']:,.0f}/yr (~{b['payback_months']} month hardware payback).",
        width_chars=96,
    )
    embed_img(
        fig,
        figs / "fig1_biochar_dmrv.png",
        [0.055, 0.255, 0.89, 0.340],
        f"Figure 1: 10 s ESP32 Type-K thermal trace and quench alert at minute {b['quench_minute']:.0f} (SHA-256: {b['sha256_prefix']}...).",
    )
    y = 0.205
    y = draw_section(ax, 0.055, y, "4. Soil Water Retention & Tamper-Evident ESP32 Hardware (< USD 25)", AMBER)
    y = draw_para(
        ax,
        0.055,
        y,
        "Meta-analyses (939 observations) show +20.9% to +25.6% available soil water capacity, while a 2026 3-year trial "
        "by INTA/CONICET in Argentina measured +38% soil organic carbon and +33% total nitrogen. The USD 24 dMRV kit "
        "(ESP32 + 316L Type-K probe + MAX31855 + NEO-6M GPS + microSD + buzzer) signals the exact quench minute before "
        "ash loss and outputs a SHA-256 signed JSON batch record for Global Artisan C-Sink registries.",
        width_chars=96,
    )
    draw_footer(ax, footer, 2, 6, "Page")
    pages.append(fig)

    # Page 3
    fig, ax = new_page()
    draw_header(
        ax,
        "Module 2: Solar Plasma-Activated Water (PAW) with Limestone",
        "Public-Domain Birkeland-Eyde Fixation, CaCO3 Buffering & Realistic Energy Boundaries",
        "Page 3 - Decentralized Solar Nitrogen Fertilizer",
        accent=GREEN,
    )
    y = 0.875
    y = draw_section(ax, 0.055, y, "5. Reactor Chemistry & Calcium Nitrate Conversion", GREEN)
    y = draw_para(
        ax,
        0.055,
        y,
        "Ionizing air (78% N2, 21% O2) with a pulsed gliding arc or SDBD over recirculating water spray produces "
        "nitrates (NO3-), nitrites (NO2-), and H2O2 (natural disinfectant). In soft rainwater, nitric acid drops pH to "
        f"{p['raw_final_ph']}, risking root burn. Passing the solution through crushed limestone (CaCO3) neutralizes pH "
        f"automatically to {p['buffered_final_ph']} and forms liquid calcium nitrate Ca(NO3)2.\n"
        f"In our 5 L pulsed-AC simulation (15% energy savings vs continuous -> {p['pulsed_mj_per_mol_n']} MJ/mol N), "
        f"nitrate reaches {p['final_no3_ppm']} ppm (within CONICET 2025's 191-465 ppm hydroponic trial range) plus "
        f"{p['final_h2o2_ppm']} ppm H2O2 at {p['energy_wh_per_5l_batch']} Wh per 5 L batch (50-100 W solar + 12 V LiFePO4).",
        width_chars=96,
    )
    embed_img(
        fig,
        figs / "fig2_paw_limestone.png",
        [0.055, 0.265, 0.89, 0.340],
        f"Figure 2: Nitrate buildup ({p['final_no3_ppm']} ppm) and CaCO3 buffering from pH {p['raw_final_ph']} to {p['buffered_final_ph']}.",
    )
    y = 0.215
    y = draw_section(ax, 0.055, y, "6. Safety Interlocks, Clean IP & Target Niches", GREEN)
    y = draw_para(
        ax,
        0.055,
        y,
        "Mandatory bench safeguards (USD 60-90 prototype): lid interlock microswitch cutting 5-10 kV supply on opening, "
        "current-limited driver, earth grounding, and limestone/water exhaust trap. Because 1.7-2.4 MJ/mol N remains "
        "above Haber-Bosch scale economics, solar PAW wins today in nurseries, greenhouses, hydroponics, and "
        "high-freight rural zones (such as Sub-Saharan Africa, where imported fertilizer costs over 2x world prices).",
        width_chars=96,
    )
    draw_footer(ax, footer, 3, 6, "Page")
    pages.append(fig)

    # Page 4
    fig, ax = new_page()
    draw_header(
        ax,
        "Module 3: 1.20 V Solar Capacitive Deionization (CDI) Anti-Scaling",
        "Symmetric Carbon/Biochar Electrodes, 50% Energy Recovery & ESP32 Polarity Switching",
        "Page 4 - Brackish Water, Fluoride & Sanitary Protocol",
        accent=BLUE,
    )
    y = 0.875
    y = draw_section(ax, 0.055, y, "7. 50 L/day Sizing & Software Anti-Scaling in Hard Water", BLUE)
    y = draw_para(
        ax,
        0.055,
        y,
        f"Desalinating {c['daily_potable_l']:.0f} L/day of brackish well water from {c['inlet_tds_mg_l']:.0f} to "
        f"{c['outlet_tds_mg_l']:.0f} mg/L removes {c['salt_removed_g_day']} g/day of salt across 20 daily cycles using "
        f"{c['activated_carbon_g']:.0f} g of activated carbon or biochar electrodes ({c['water_recovery_pct']:.0f}% water "
        f"recovery). Capping cell voltage at {c['cell_voltage_v']} V avoids water splitting/chlorine gas, while a "
        f"4-switch buck-boost + supercapacitor recovers 50% of discharge energy ({c['unrecovered_kwh_m3']} -> "
        f"{c['recovered_kwh_m3']} kWh/m3, just {c['daily_energy_wh']} Wh/day, easily powered by a 20 W panel).\n"
        f"In 220 mg/L CaCO3 hard water, ESP32 Alternating Polarity dissolves cathodic scale in situ and preserves "
        f"{c['ap_day30_pore_retention_pct']}% pore capacity at day 30 vs {c['unipolar_day30_pore_retention_pct']}% unipolar.",
        width_chars=96,
    )
    embed_img(
        fig,
        figs / "fig3_cdi_ap_energy.png",
        [0.055, 0.255, 0.89, 0.340],
        f"Figure 3: Pore capacity retention with Alternating Polarity ({c['ap_day30_pore_retention_pct']}%) vs unipolar ({c['unipolar_day30_pore_retention_pct']}%).",
    )
    y = 0.205
    y = draw_section(ax, 0.055, y, "8. Technical Boundaries & Mandatory Drinking-Water Protocol", BLUE)
    y = draw_para(
        ax,
        0.055,
        y,
        "CDI targets brackish water (<3-4 g/L TDS), not seawater (35 g/L RO), and removes Na+, Cl-, F-, NO3-, and "
        "As(V). Neutral As(III) requires brief pre-oxidation (<1 min chlorine or ~15 s ozone) plus activated alumina / "
        "iron-oxide polishing where needed, followed by UV-C or chlorination and certified lab QA before potable use.",
        width_chars=96,
    )
    draw_footer(ax, footer, 4, 6, "Page")
    pages.append(fig)

    # Page 5
    fig, ax = new_page()
    draw_header(
        ax,
        "Global Deployment Map: South America, Africa & South Asia",
        "Hardware Cost Scaling, Regional Pain Points & 90-Day Field Validation Matrix",
        "Page 5 - Global Impact & Risk Mitigation",
        accent=TEAL,
    )
    y = 0.875
    y = draw_section(ax, 0.055, y, "9. Regional Fit Across Developing Agricultural & Water Basins", TEAL)
    y = draw_table(
        ax,
        0.055,
        y,
        [0.20, 0.34, 0.35],
        ["Region", "Verified Field Bottleneck", "Primary TerraCycle-Open Fit"],
        [
            ["Sub-Saharan Africa", "Fertilizer 2x price (22 kg/ha); 80M fluoride", "On-site solar PAW + 20 W CDI + C-Sink cash"],
            ["South Asia (India/Pak.)", "Crop-residue smoke smog + As/saline wells", "Smokeless Kon-Tiki -> biochar + CDI electrodes"],
            ["Pampas / South America", "Municipal prunings, As/F wells, drought", "C-Sink municipal pilots + INTA/CIC trials"],
            ["Global Carbon Buyers", "Corporate demand for permanent CDR", "CORC Biochar / C-Sink at EUR 105-200/tCO2e"],
        ],
        row_h=0.029,
    )
    embed_img(
        fig,
        figs / "fig4_global_viability.png",
        [0.055, 0.335, 0.89, 0.340],
        "Figure 4: Reference pilot hardware capital cost across open modules (log scale, USD 24 to USD 1,500).",
    )
    y = 0.280
    y = draw_section(ax, 0.055, y, "10. Risk Controls & Staged Validation Timeline", TEAL)
    y = draw_table(
        ax,
        0.055,
        y,
        [0.20, 0.34, 0.35],
        ["Module", "Primary Engineering Risk", "Control & Timeline to Bench/Field Pilot"],
        [
            ["1. Biochar dMRV", "Ash loss or PAHs if flame curtain chokes", "ESP32 >650 C gate + open flame (2-4 weeks)"],
            ["2. Solar PAW", "5-10 kV arc hazard & NOx/ozone venting", "Lid cutoff microswitch + CaCO3 trap (4-8 wks)"],
            ["3. Solar CDI", "Neutral As(III) & microbial breakthrough", "Pre-oxidation + UV-C + certified lab (6-12 wks)"],
        ],
        row_h=0.028,
    )
    draw_footer(ax, footer, 5, 6, "Page")
    pages.append(fig)

    # Page 6
    fig, ax = new_page()
    draw_header(
        ax,
        "Verified Scientific References, Open Repository & Contact",
        "Peer-Reviewed Data (2025-2026), Carbon Registry Standards & MIT Codebase",
        "Page 6 - References & Author",
        accent=NAVY,
    )
    y = 0.875
    y = draw_section(ax, 0.055, y, "11. Verified Literature & Market Sources", NAVY)
    y = draw_para(
        ax,
        0.055,
        y,
        "- Biochar & CDR: Puro.earth CORC Biochar Index (Oct 2026, EUR 152.62/tCO2e); Carbon Standards International "
        "(Global Artisan C-Sink Standard); Ithaka Institute Kon-Tiki V7 manual; Planboo (2026, >500 kg CO2e/t dry "
        "biomass); INTA CIAP / CONICET / Pergamino (Ciencia del Suelo 2026: +38% OC, +33% N); Agronomy Journal "
        "(maize drought +38.5% yield); Aarohi Tech Lab Kon-Tiki IoT reference.\n"
        "- Solar PAW: CONICET Argentina (Mar 2025, 5 L reactor in tomato/pepper, 191-465 ppm N); MDPI Agronomy (Jan 2026, "
        "10 W SDBD -> 1,000 ppm NO3-); Green Chemistry RSC (Jul 2026); PMC (pulsed AC gliding arc -15% energy); "
        "CaCO3/bicarbonate neutralization (J. Appl. Phys.); Shamba Centre (Oct 2026, African fertilizer prices).\n"
        "- Solar CDI: Zhao et al. (buck-boost/supercapacitor recovery ~50%); MDPI Water (2026, Alternating Polarity "
        "87% pore recovery); RSC Advances & WWD (As(III)->As(V) pre-oxidation); Rift Valley fluoride & Pampas As surveys.",
        width_chars=96,
        fontsize=8.2,
        line_step=0.015,
    )
    y -= 0.012
    y = draw_section(ax, 0.055, y, "12. Author & Open-Source Repository (MIT License)", NAVY)
    draw_para(
        ax,
        0.055,
        y,
        "Santiago Zazo, Software Engineer, Systems/Network Specialist & Electronics/CS Educator\n"
        "Junin, Buenos Aires Province, Argentina   |   Email: szazo39@gmail.com\n"
        "Project Repository: https://github.com/Eelprofesor14/terracycle-open\n"
        "GitHub: https://github.com/Eelprofesor14   |   LinkedIn: https://www.linkedin.com/in/santiago-zazo",
        width_chars=96,
        fontsize=8.7,
    )
    draw_footer(ax, footer, 6, 6, "Page")
    pages.append(fig)

    save_clean_pdf_and_previews(
        DOCS_DIR / "TerraCycle_Open_Dossier_EN_Santiago_Zazo.pdf",
        pages,
        "tc_en",
        "TerraCycle-Open: Technical Dossier for Biochar dMRV, Solar PAW & CDI",
        "Patent-free circular open hardware for carbon removal, solar fertilizer, and brackish water",
    )


def main() -> None:
    metrics = json.loads((ROOT / "terracycle_metrics.json").read_text(encoding="utf-8"))
    build_es_pdf(metrics)
    build_en_pdf(metrics)
    print("Both 6-page metadata-scrubbed TerraCycle-Open PDFs generated successfully.")


if __name__ == "__main__":
    main()
