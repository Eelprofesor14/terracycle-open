# TerraCycle-Open

Open-hardware circular suite combining three patent-free technologies for rural municipalities, cooperatives, and agricultural schools:

1. **Kon-Tiki Biochar + ESP32 dMRV Logger (`< USD 25` node):** Flame-cap pyrolysis above 650 C with SHA-256 signed thermal batch logs for Global Artisan C-Sink / CORC verification.
2. **Solar Plasma-Activated Water (`PAW`) + Limestone Buffering (`USD 60-90` bench):** Public-domain Birkeland-Eyde atmospheric nitrogen fixation neutralized through crushed `CaCO3` into `pH 6.28` liquid calcium nitrate (`Ca(NO3)2`), ideal for greenhouses and biochar pore inoculation.
3. **Solar Capacitive Deionization (`CDI`) + Alternating Polarity (`USD 55-85` bench):** `1.20 V` brackish-water desalination (`< 3-4 g/L TDS`) with `50%` buck-boost/supercapacitor energy recovery (`9.0 Wh/day` for `50 L/day`) and ESP32 polarity inversion to prevent `CaCO3` scaling.

## Technical Dossiers (PDF)

- [Technical Dossier (English, 6 pages)](docs/TerraCycle_Open_Dossier_EN_Santiago_Zazo.pdf)
- [Dossier Tecnico (Espanol, 6 paginas)](docs/TerraCycle_Open_Dossier_ES_Santiago_Zazo.pdf)

## Simulation Figures

![Kon-Tiki Biochar dMRV Curve](figures_en/fig1_biochar_dmrv.png)

![Solar CDI Alternating Polarity Retention](figures_en/fig3_cdi_ap_energy.png)

## IP Cleanliness & Safety Scope

- All three subsystems rely strictly on public-domain physics and open designs (Ithaka Kon-Tiki 2014, Birkeland-Eyde 1903, symmetric activated-carbon/biochar CDI stacks). Proprietary commercial slurry-reactor geometries and patented ion-exchange membrane configurations are explicitly excluded.
- **PAW energy limit:** At `1.7 MJ/mol N` (pulsed AC), PAW is cost-effective today for nurseries, greenhouses, hydroponics, agrarian schools, and high-freight remote rural zones rather than broadacre row crops.
- **CDI sanitary gate:** Brackish wells with arsenic require As(III) pre-oxidation, activated alumina/iron-oxide polishing, UV-C/chlorination, and certified lab verification before human consumption.

## Reproduce Locally

```bash
pip install -r requirements.txt
python terracycle_sim.py
python build_terracycle_pdfs.py
python test_terracycle.py
```

## Author & License

Santiago Zazo (Junin, Buenos Aires, Argentina) | `szazo39@gmail.com` | [LinkedIn](https://www.linkedin.com/in/santiago-zazo)

Released under the [MIT License](LICENSE).
