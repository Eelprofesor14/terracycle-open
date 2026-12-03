"""Automated engineering, metadata hygiene, and editorial text checks for TerraCycle-Open."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from PIL import Image

from terracycle_sim import TerraCycleConfig, simulate_biochar_dmrv, simulate_cdi_ap, simulate_paw_limestone


ROOT = Path(__file__).resolve().parent

FORBIDDEN_WORDS = [
    "moreover", "furthermore", "delve", "leverage", "harness", "seamless",
    "robust", "crucial", "pivotal", "paradigm", "holistic", "transformative",
    "cutting-edge", "tapestry", "landscape", "foster", "underscore", "testament",
    "game-changer", "realm", "elevate", "cabe destacar", "es menester",
    "en el vertiginoso mundo", "sin lugar a dudas", "holístico", "paradigmático",
    "disruptivo", "apalancar", "potenciar sinergias", "revolucionario", "vanguardista",
    "i hope this email finds you well", "espero que este correo te encuentre bien",
    "in conclusion,", "to summarize,", "en conclusión,", "en resumen,",
    "generated with", "ai-assisted", "llm-generated", "creado por ia", "asistido por ia",
]


def test_simulation_models() -> None:
    cfg = TerraCycleConfig()
    bio = simulate_biochar_dmrv(cfg, ROOT)
    paw = simulate_paw_limestone(cfg)
    cdi = simulate_cdi_ap(cfg)

    bm = bio["metrics"]
    assert bm["minutes_above_650c"] >= 110.0
    assert bm["h_corg_ratio"] < 0.40
    assert bm["payback_months"] < 12.0

    batch = json.loads((ROOT / "sample_csink_batch.json").read_text(encoding="utf-8"))
    sha = batch.pop("sha256")
    canonical = json.dumps(batch, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert hashlib.sha256(canonical).hexdigest() == sha

    pm = paw["metrics"]
    assert 191.0 <= pm["final_no3_ppm"] <= 465.0
    assert 6.0 <= pm["buffered_final_ph"] <= 6.5

    cm = cdi["metrics"]
    assert cm["cell_voltage_v"] <= 1.20
    assert cm["daily_energy_wh"] < 25.0
    assert cm["ap_day30_pore_retention_pct"] >= 85.0


def test_metadata_hygiene() -> None:
    for folder in ["figures_es", "figures_en"]:
        for p in (ROOT / folder).glob("*.png"):
            with Image.open(p) as img:
                info_str = str(img.info).lower()
                assert "matplotlib" not in info_str, f"Matplotlib metadata leaked in {p.name}"
                assert "software" not in info_str, f"Software metadata leaked in {p.name}"

    for pdf_name in ["TerraCycle_Open_Dossier_ES_Santiago_Zazo.pdf", "TerraCycle_Open_Dossier_EN_Santiago_Zazo.pdf"]:
        pdf_path = ROOT / "docs" / pdf_name
        assert pdf_path.exists(), f"Missing {pdf_path}"
        raw = pdf_path.read_bytes()
        assert b"matplotlib" not in raw.lower(), f"Matplotlib byte string found in {pdf_name}"
        assert b"reportlab" not in raw.lower(), f"ReportLab byte string found in {pdf_name}"
        assert b"/Author (Santiago Zazo)" in raw, f"Missing Santiago Zazo /Author in {pdf_name}"


def check_email_directory(email_dir: Path) -> None:
    files = sorted(email_dir.glob("*.txt"))
    assert files, f"No email files found in {email_dir}"
    for p in files:
        txt = p.read_text(encoding="utf-8")
        low = txt.lower()
        for bad in FORBIDDEN_WORDS:
            assert bad not in low, f"Forbidden phrase '{bad}' found in {p.name}"
        assert "\u2014" not in txt, f"Em-dash found in {p.name}"
        for ch in txt:
            assert ord(ch) <= 0x2FFF, f"Emoji/symbol U+{ord(ch):X} found in {p.name}"
    print(f"EMAIL HYGIENE PASSED ({len(files)} files checked)")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--check-emails":
        check_email_directory(Path(sys.argv[2]))
    else:
        test_simulation_models()
        test_metadata_hygiene()
        print("ALL TERRACYCLE TESTS AND METADATA CHECKS PASSED")
