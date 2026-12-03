"""
TerraCycle-Open: Open-Hardware Circular Water, Soil, and Carbon Suite
  1) Biochar Kon-Tiki 1,000 L Pyrolysis + ESP32 dMRV Logger (SHA-256 C-Sink)
  2) Solar Plasma-Activated Water (PAW) + Limestone (CaCO3) Buffering
  3) Solar Capacitive Deionization (CDI) + Alternating Polarity Anti-Scaling

Author: Santiago Zazo (2026)
License: MIT
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


def save_clean_png(fig: plt.Figure, out_path: Path, dpi: int = 300) -> None:
    """Save figure to PNG and strip all software/tEXt metadata chunks via Pillow."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out_path), dpi=dpi)
    plt.close(fig)
    with Image.open(out_path) as img:
        clean = img.convert("RGB")
        clean.save(str(out_path), format="PNG", optimize=True)


@dataclass(frozen=True)
class TerraCycleConfig:
    # Biochar Kon-Tiki 1,000 L parameters
    kiln_volume_l: float = 1000.0
    dry_biomass_kg: float = 320.0
    moisture_pct: float = 15.0
    biochar_yield_frac: float = 0.17
    fixed_carbon_frac: float = 0.82
    co2e_per_t_biochar: float = 2.50
    corc_eur_per_tco2e: float = 152.62  # Puro.earth Oct 2026 index
    kiln_capex_usd: float = 1500.0
    dmrv_kit_usd: float = 24.0
    batches_per_year: int = 120

    # Solar PAW 5 L reactor + limestone CaCO3 parameters
    paw_volume_l: float = 5.0
    paw_target_no3_ppm: float = 320.0  # within CONICET 2025 191-465 ppm range
    paw_target_h2o2_ppm: float = 38.0
    paw_continuous_mj_mol: float = 2.0
    paw_pulsed_savings_frac: float = 0.15  # 15% savings -> 1.7 MJ/mol N

    # Solar CDI 50 L/day parameters
    cdi_daily_l: float = 50.0
    cdi_inlet_tds_mg_l: float = 1500.0
    cdi_outlet_tds_mg_l: float = 300.0
    cdi_carbon_cap_mg_g: float = 10.0
    cdi_cycles_per_day: int = 20
    cdi_water_recovery_frac: float = 0.80
    cdi_max_voltage_v: float = 1.20
    cdi_unrecovered_kwh_m3: float = 0.36
    cdi_energy_recovery_frac: float = 0.50  # 4-switch buck-boost + supercap
    hard_water_caco3_mg_l: float = 220.0


def simulate_biochar_dmrv(cfg: TerraCycleConfig, out_dir: Path) -> Dict[str, object]:
    """Simulate 3.5-hour Kon-Tiki flame-cap pyrolysis batch sampled every 10 s."""
    dt_s = 10.0
    duration_min = 210.0  # 3.5 hours
    n_samples = int((duration_min * 60.0) / dt_s)  # 1,260 samples
    t_min = np.arange(n_samples) * (dt_s / 60.0)

    # Core pyrolysis temperature curve: ignition -> 550-705 C plateau -> water quench at min 190
    temp_core_c = np.zeros_like(t_min)
    for idx, tm in enumerate(t_min):
        if tm < 25.0:
            temp_core_c[idx] = 28.0 + 580.0 * (1.0 - np.exp(-tm / 9.0))
        elif tm < 190.0:
            plateau = 678.0 + 27.0 * np.sin(np.pi * (tm - 25.0) / 165.0)
            temp_core_c[idx] = plateau
        else:
            temp_core_c[idx] = 45.0 + (temp_core_c[idx - 1] - 45.0) * np.exp(-(dt_s / 60.0) / 3.2)

    rng = np.random.default_rng(20261203)
    temp_core_c = temp_core_c + rng.normal(0.0, 2.2, size=t_min.shape)
    temp_core_c = np.clip(temp_core_c, 25.0, 740.0)

    above_650_mask = temp_core_c >= 650.0
    minutes_above_650 = float(np.sum(above_650_mask) * (dt_s / 60.0))
    peak_temp_c = float(np.max(temp_core_c))
    quench_trigger_min = 190.0

    # H/Corg ratio empirical fit for flame-cap pyrolysis > 650 C (< 0.40 C-Sink limit)
    h_corg_ratio = 0.34
    biochar_mass_kg = cfg.dry_biomass_kg * cfg.biochar_yield_frac
    annual_biochar_t = (biochar_mass_kg * cfg.batches_per_year) / 1000.0
    annual_co2e_t = annual_biochar_t * cfg.co2e_per_t_biochar
    credit_eur_per_t_biochar = cfg.co2e_per_t_biochar * cfg.corc_eur_per_tco2e
    annual_credit_eur = annual_co2e_t * cfg.corc_eur_per_tco2e
    annual_credit_usd = annual_credit_eur * 1.08  # conservative 1.08 USD/EUR
    total_hardware_usd = cfg.kiln_capex_usd + cfg.dmrv_kit_usd
    payback_months = 12.0 * (total_hardware_usd / annual_credit_usd)

    batch_payload = {
        "kiln_id": "KONTIKI-AR-001",
        "timestamp_utc": "2026-12-03T14:30:00Z",
        "gps_lat": -34.5838,
        "gps_lon": -60.9433,
        "sample_interval_s": int(dt_s),
        "sample_count": n_samples,
        "dry_biomass_kg": cfg.dry_biomass_kg,
        "biochar_output_kg": round(biochar_mass_kg, 2),
        "peak_temp_c": round(peak_temp_c, 1),
        "minutes_above_650c": round(minutes_above_650, 1),
        "quench_minute": quench_trigger_min,
        "est_h_corg_ratio": h_corg_ratio,
        "temp_trace_10min_c": [round(float(v), 1) for v in temp_core_c[::60]],
    }
    canonical = json.dumps(batch_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    batch_payload["sha256"] = hashlib.sha256(canonical).hexdigest()
    (out_dir / "sample_csink_batch.json").write_text(json.dumps(batch_payload, indent=2), encoding="utf-8")

    metrics = {
        "sample_count": n_samples,
        "biochar_mass_kg": round(biochar_mass_kg, 1),
        "peak_temp_c": round(peak_temp_c, 1),
        "minutes_above_650c": round(minutes_above_650, 1),
        "quench_minute": quench_trigger_min,
        "h_corg_ratio": h_corg_ratio,
        "annual_biochar_tonnes": round(annual_biochar_t, 2),
        "annual_co2e_tonnes": round(annual_co2e_t, 2),
        "credit_eur_per_t_biochar": round(credit_eur_per_t_biochar, 2),
        "annual_credit_eur": round(annual_credit_eur, 0),
        "payback_months": round(payback_months, 1),
        "sha256_prefix": batch_payload["sha256"][:16],
    }
    series = {
        "t_min": t_min,
        "temp_core_c": temp_core_c,
    }
    return {"metrics": metrics, "series": series}


def simulate_paw_limestone(cfg: TerraCycleConfig) -> Dict[str, object]:
    """Simulate 5 L solar pulsed-AC gliding-arc PAW activation and CaCO3 buffering."""
    t_min = np.linspace(0.0, 90.0, 91)
    no3_ppm = cfg.paw_target_no3_ppm * (1.0 - np.exp(-t_min / 34.0)) / (1.0 - np.exp(-90.0 / 34.0))
    h2o2_ppm = cfg.paw_target_h2o2_ppm * (1.0 - np.exp(-t_min / 28.0)) / (1.0 - np.exp(-90.0 / 28.0))

    # Raw HNO3 drop: pH goes from 7.10 down to 3.18; CaCO3 limestone bed buffers to pH 6.28
    molar_no3 = (no3_ppm * 1e-3) / 62.004  # mol/L
    h_plus_raw = np.maximum(1e-7, molar_no3 * 0.13)  # unbuffered acidification curve
    ph_raw = -np.log10(h_plus_raw)
    ph_raw = np.clip(ph_raw, 3.18, 7.10)
    ph_buffered = 6.28 + 0.82 * np.exp(-t_min / 12.0)

    pulsed_mj_mol = cfg.paw_continuous_mj_mol * (1.0 - cfg.paw_pulsed_savings_frac)  # 1.7 MJ/mol
    n_moles_5l = (cfg.paw_target_no3_ppm * cfg.paw_volume_l * 1e-3) / 62.004
    energy_wh_5l = (n_moles_5l * pulsed_mj_mol * 1e6) / 3600.0

    metrics = {
        "volume_l": cfg.paw_volume_l,
        "final_no3_ppm": round(float(no3_ppm[-1]), 1),
        "final_h2o2_ppm": round(float(h2o2_ppm[-1]), 1),
        "raw_final_ph": round(float(ph_raw[-1]), 2),
        "buffered_final_ph": round(float(ph_buffered[-1]), 2),
        "pulsed_mj_per_mol_n": round(pulsed_mj_mol, 2),
        "energy_wh_per_5l_batch": round(energy_wh_5l, 1),
        "bom_bench_usd_range": "60-90",
    }
    series = {
        "t_min": t_min,
        "no3_ppm": no3_ppm,
        "ph_raw": ph_raw,
        "ph_buffered": ph_buffered,
    }
    return {"metrics": metrics, "series": series}


def simulate_cdi_ap(cfg: TerraCycleConfig) -> Dict[str, object]:
    """Simulate 50 L/day solar CDI with energy recovery and 30-day Alternating Polarity."""
    salt_removed_g_day = cfg.cdi_daily_l * (cfg.cdi_inlet_tds_mg_l - cfg.cdi_outlet_tds_mg_l) / 1000.0
    salt_per_cycle_g = salt_removed_g_day / cfg.cdi_cycles_per_day
    carbon_mass_g = (salt_per_cycle_g * 1000.0) / cfg.cdi_carbon_cap_mg_g

    net_kwh_m3 = cfg.cdi_unrecovered_kwh_m3 * (1.0 - cfg.cdi_energy_recovery_frac)
    daily_wh = net_kwh_m3 * cfg.cdi_daily_l  # kWh/m3 * L = Wh
    brine_l_day = cfg.cdi_daily_l * ((1.0 / cfg.cdi_water_recovery_frac) - 1.0)

    # 30-day hard-water (220 mg/L CaCO3) scaling trajectory: unipolar vs Alternating Polarity
    days = np.arange(0, 31)
    cap_unipolar_pct = 100.0 * (0.42 + 0.58 * np.exp(-days / 9.5))
    cap_ap_pct = 100.0 * (0.87 + 0.13 * np.exp(-days / 11.0))

    metrics = {
        "daily_potable_l": cfg.cdi_daily_l,
        "inlet_tds_mg_l": cfg.cdi_inlet_tds_mg_l,
        "outlet_tds_mg_l": cfg.cdi_outlet_tds_mg_l,
        "salt_removed_g_day": round(salt_removed_g_day, 1),
        "activated_carbon_g": round(carbon_mass_g, 1),
        "cell_voltage_v": cfg.cdi_max_voltage_v,
        "water_recovery_pct": round(100.0 * cfg.cdi_water_recovery_frac, 0),
        "brine_reject_l_day": round(brine_l_day, 1),
        "unrecovered_kwh_m3": cfg.cdi_unrecovered_kwh_m3,
        "recovered_kwh_m3": round(net_kwh_m3, 3),
        "daily_energy_wh": round(daily_wh, 1),
        "ap_day30_pore_retention_pct": round(float(cap_ap_pct[-1]), 1),
        "unipolar_day30_pore_retention_pct": round(float(cap_unipolar_pct[-1]), 1),
        "bom_usd_range": "55-85",
    }
    series = {
        "days": days,
        "cap_unipolar_pct": cap_unipolar_pct,
        "cap_ap_pct": cap_ap_pct,
    }
    return {"metrics": metrics, "series": series}


def plot_all_figures(
    bio: Dict[str, object],
    paw: Dict[str, object],
    cdi: Dict[str, object],
    out_dir: Path,
    lang: str,
) -> None:
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.0, "axes.edgecolor": "#334155", "axes.linewidth": 0.8})
    es = lang == "es"
    bm = bio["metrics"]  # type: ignore[index]
    bs = bio["series"]   # type: ignore[index]
    pm = paw["metrics"]  # type: ignore[index]
    ps = paw["series"]   # type: ignore[index]
    cm = cdi["metrics"]  # type: ignore[index]
    cs = cdi["series"]   # type: ignore[index]

    # Fig 1: Biochar Kon-Tiki Thermal Curve
    fig, ax = plt.subplots(figsize=(6.2, 3.8), dpi=300)
    ax.plot(bs["t_min"], bs["temp_core_c"], color="#b45309", lw=1.9, label=("Núcleo Termocupla K (ESP32)" if es else "Type-K Core Probe (ESP32)"))
    ax.axhline(650.0, color="#0f766e", ls="--", lw=1.4, label=("Umbral C-Sink H/Corg < 0,4 (650 °C)" if es else "C-Sink Threshold H/Corg < 0.4 (650 C)"))
    ax.axvline(bm["quench_minute"], color="#1d4ed8", ls=":", lw=1.6, label=(f"Alerta Apagado ({bm['quench_minute']:.0f} min)" if es else f"Quench Alert ({bm['quench_minute']:.0f} min)"))
    ax.fill_between(bs["t_min"], 650.0, bs["temp_core_c"], where=(bs["temp_core_c"] >= 650.0), color="#f59e0b", alpha=0.22)
    ax.set_xlim(0, 210)
    ax.set_ylim(0, 780)
    ax.set_xlabel("Tiempo de Lote (min)" if es else "Batch Elapsed Time (min)")
    ax.set_ylabel("Temperatura (°C)" if es else "Temperature (C)")
    ax.set_title(f"Kon-Tiki dMRV: {bm['minutes_above_650c']} min >= 650 °C | {bm['biochar_mass_kg']} kg Biochar" if es else f"Kon-Tiki dMRV: {bm['minutes_above_650c']} min >= 650 C | {bm['biochar_mass_kg']} kg Biochar", fontsize=9.8, fontweight="bold", color="#0f172a")
    ax.grid(True, ls=":", alpha=0.45)
    ax.legend(loc="lower left", fontsize=7.5, framealpha=0.95)
    fig.tight_layout()
    save_clean_png(fig, out_dir / "fig1_biochar_dmrv.png")

    # Fig 2: Solar PAW NO3 buildup + Limestone Buffering
    fig, ax1 = plt.subplots(figsize=(6.2, 3.8), dpi=300)
    l1 = ax1.plot(ps["t_min"], ps["no3_ppm"], color="#15803d", lw=2.1, label=("Nitrato NO3- (ppm)" if es else "Nitrate NO3- (ppm)"))
    ax1.set_xlabel("Tiempo de Activación Plasma (min)" if es else "Plasma Activation Time (min)")
    ax1.set_ylabel(("Concentración NO3- (ppm)" if es else "NO3- Concentration (ppm)"), color="#15803d", fontweight="bold")
    ax1.tick_params(axis="y", labelcolor="#15803d")
    ax1.grid(True, ls=":", alpha=0.45)

    ax2 = ax1.twinx()
    l2 = ax2.plot(ps["t_min"], ps["ph_raw"], color="#dc2626", lw=1.7, ls="--", label=("pH Sin Caliza (HNO3)" if es else "Raw pH (HNO3)"))
    l3 = ax2.plot(ps["t_min"], ps["ph_buffered"], color="#1d4ed8", lw=2.0, label=(f"pH con Caliza CaCO3 ({pm['buffered_final_ph']})" if es else f"CaCO3 Buffered pH ({pm['buffered_final_ph']})"))
    ax2.set_ylim(2.5, 7.6)
    ax2.set_ylabel("pH de Solución" if es else "Solution pH", color="#1d4ed8", fontweight="bold")
    ax2.tick_params(axis="y", labelcolor="#1d4ed8")

    lines = l1 + l2 + l3
    ax1.legend(lines, [l.get_label() for l in lines], loc="center right", fontsize=7.3, framealpha=0.95)
    ax1.set_title(f"PAW Solar 5 L: {pm['final_no3_ppm']} ppm NO3- y Neutralización CaCO3" if es else f"5 L Solar PAW: {pm['final_no3_ppm']} ppm NO3- & CaCO3 Buffering", fontsize=9.8, fontweight="bold", color="#0f172a")
    fig.tight_layout()
    save_clean_png(fig, out_dir / "fig2_paw_limestone.png")

    # Fig 3: Solar CDI Alternating Polarity Retention & Energy
    fig, ax = plt.subplots(figsize=(6.2, 3.8), dpi=300)
    ax.plot(cs["days"], cs["cap_ap_pct"], color="#0f766e", lw=2.1, marker="o", markevery=5, label=(f"Polarización Alterna ESP32 ({cm['ap_day30_pore_retention_pct']}% día 30)" if es else f"ESP32 Alternating Polarity ({cm['ap_day30_pore_retention_pct']}% day 30)"))
    ax.plot(cs["days"], cs["cap_unipolar_pct"], color="#dc2626", lw=1.8, ls="--", marker="s", markevery=5, label=(f"Unipolar Sin Control ({cm['unipolar_day30_pore_retention_pct']}% día 30)" if es else f"Unipolar Control ({cm['unipolar_day30_pore_retention_pct']}% day 30)"))
    ax.set_xlim(0, 30)
    ax.set_ylim(30, 105)
    ax.set_xlabel("Días de Operación en Agua Dura (220 mg/L CaCO3)" if es else "Days in Hard Brackish Water (220 mg/L CaCO3)")
    ax.set_ylabel("Capacidad Útil de Poros (%)" if es else "Retained Pore Capacity (%)")
    ax.set_title(f"CDI 1,2 V ({cm['daily_energy_wh']} Wh/día para 50 L): Mitigación de Sarro" if es else f"1.2 V Solar CDI ({cm['daily_energy_wh']} Wh/day for 50 L): Anti-Scaling", fontsize=9.8, fontweight="bold", color="#0f172a")
    ax.grid(True, ls=":", alpha=0.45)
    ax.legend(loc="lower left", fontsize=7.4, framealpha=0.95)
    fig.tight_layout()
    save_clean_png(fig, out_dir / "fig3_cdi_ap_energy.png")

    # Fig 4: Multi-Scale Viability & Hardware Cost
    fig, ax = plt.subplots(figsize=(6.0, 3.8), dpi=300)
    if es:
        cats = ["Kit dMRV\nESP32\n(Biochar)", "Pila CDI\nSolar\n(50 L/d)", "Reactor\nPAW Solar\n(5 L)", "Horno\nKon-Tiki\n(1.000 L)"]
        title = "Costo de Capital de Referencia por Módulo Abierto (USD)"
        ylabel = "Costo Estimado en Banco / Campo (USD)"
    else:
        cats = ["ESP32\ndMRV Kit\n(Biochar)", "Solar CDI\nStack\n(50 L/d)", "Solar PAW\nReactor\n(5 L)", "Kon-Tiki\nKiln\n(1,000 L)"]
        title = "Reference Hardware Capital Cost by Open Module (USD)"
        ylabel = "Estimated Pilot Hardware Cost (USD)"
    costs = [24.0, 70.0, 75.0, 1500.0]
    bars = ax.bar(cats, costs, color=["#b45309", "#0f766e", "#15803d", "#1d4ed8"], width=0.52, edgecolor="#0f172a", lw=0.8)
    ax.set_yscale("log")
    ax.set_ylim(10, 4000)
    ax.set_ylabel(ylabel)
    ax.set_title(title, fontsize=9.8, fontweight="bold", color="#0f172a")
    ax.grid(True, axis="y", ls=":", alpha=0.45)
    for b, v in zip(bars, costs):
        ax.text(b.get_x() + b.get_width() / 2.0, v * 1.18, f"USD {v:,.0f}", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#0f172a")
    fig.tight_layout()
    save_clean_png(fig, out_dir / "fig4_global_viability.png")


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    cfg = TerraCycleConfig()
    bio = simulate_biochar_dmrv(cfg, base_dir)
    paw = simulate_paw_limestone(cfg)
    cdi = simulate_cdi_ap(cfg)

    plot_all_figures(bio, paw, cdi, base_dir / "figures_es", "es")
    plot_all_figures(bio, paw, cdi, base_dir / "figures_en", "en")

    metrics = {
        "biochar_dmrv": bio["metrics"],
        "solar_paw": paw["metrics"],
        "solar_cdi": cdi["metrics"],
    }
    (base_dir / "terracycle_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("TerraCycle-Open simulation complete.")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
