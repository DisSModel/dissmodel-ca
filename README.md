# dissmodel-ca

[![PyPI](https://img.shields.io/pypi/v/dissmodel-ca)](https://pypi.org/project/dissmodel-ca/)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23241653.svg)](https://doi.org/10.5281/zenodo.23241653)

**Cellular Automata (CA) extension for `dissmodel`.**

This library provides a collection of cellular automata models implemented using the `dissmodel` engine. It showcases the power of the framework's dual-substrate architecture, offering both vector (GeoDataFrame) and raster (NumPy) versions of classic and research models.

## 🌟 Features

- **Classic & Research Models:** Game of Life, Forest Fire (Probabilistic), Anneal, Snow, and more.
- **Dual Substrate:** Seamlessly switch between vector precision and raster performance.
- **Interactive Dashboards:** Built-in Streamlit apps for real-time parameter exploration.
- **Jupyter Notebooks:** 15+ educational notebooks with step-by-step scientific explanations.

## ⚙️ Installation

```bash
pip install dissmodel-ca
```

or, for the development version, `pip install git+https://github.com/DisSModel/dissmodel-ca`; from a clone, `pip install .` (`pip install ".[examples]"` for the Streamlit apps, `pip install ".[dev]"` for the tests).

## 🚀 Usage

### 1. Simple Script (Quick Start)
For a quick run with default parameters and visual output:

```bash
python examples/cli/ca_game_of_life.py
```

### 2. Interactive Streamlit App
Explore all models via a reactive web interface:

```bash
streamlit run examples/streamlit/ca_all.py
```

### 3. Jupyter Notebooks (Didactic)
The best way to learn about each model is through our educational notebooks in Portuguese:

```bash
jupyter lab examples/notebooks/ca_game_of_life.ipynb
```

---

## 📂 Repository Structure

- **`src/dissmodel_ca/models/`**: Core CA implementations (the "Science" layer).
- **`examples/notebooks/`**: 15+ didactic notebooks (Intro, Concepts, Rules, Execution).
- **`examples/cli/`**: Simplified, self-contained scripts for quick testing.
- **`examples/streamlit/`**: Reactive UI components and apps.

---

## 🛠️ Included Models

| Model | Substrate | Description |
|:---|:---|:---|
| `GameOfLife` | Vector / Raster | Classic Conway's simulation; `initialize_terrame_pattern(name)` starts from one of the 13 patterns of TerraME's `ca` (`TERRAME_LIFE_PATTERNS`), centered as in `Life.lua`. |
| `FireModel` | Vector / Raster | Forest fire spread with probabilistic regrowth. |
| `Snow` | Vector | Snowfall accumulation and gravity dynamics. |
| `Growth` | Vector | Stochastic radial growth. |
| `Anneal` | Vector | Binary system relaxation via majority-vote rule. |
| `Excitable` | Vector | Excitable medium waves (spiral/ring patterns). |
| `Parasit` | Vector | Host-parasit spatial dynamics. |
| `Interspecific` | Vector | Grass species competition model. |
| `BandedVegetation` | Raster | Rain, runoff down a slope and plant survival (TerraME `ca`). |
| `DaisyWorld` | Raster | Daisies that heat or cool the soil (the cellular Daisyworld of TerraME `ca`). |
| `Influenza` | Raster + agents | Infection of a tissue, cell division and immune agents (TerraME `ca`). |

---

## ✅ Verification against TerraME

The models were checked against TerraME 2.0.1 running the `ca` package
([`terrame-goldens`](https://github.com/LambdaGeo/terrame-goldens) v0.1.0 ([10.5281/zenodo.23592970](https://doi.org/10.5281/zenodo.23592970))):

- **Deterministic rules** (`GameOfLife` vector and raster, `Parity`,
  `Excitable`, `Wolfram` 30/90/110, `FireModel` vector and raster, `Anneal`,
  `Oscillator`, `Parasit`): started from TerraME's state, they match it
  **cell by cell at every step** (up to 500 steps).
- **Stochastic models** (`FireModel` initial state, `SolidDiffusion`,
  `Growth`, `Snow`, `InterspecificCompetition`): compared with 50 TerraME
  runs by distribution.

The models and patterns added in 0.3.0 were compared with [`terrame-goldens`](https://github.com/LambdaGeo/terrame-goldens) v0.2.0 ([10.5281/zenodo.25017783](https://doi.org/10.5281/zenodo.25017783)),
which has a golden for every model of `ca`
(`exploratory/` of [`terrame-extensions-benchmark`](https://github.com/LambdaGeo/terrame-extensions-benchmark)):
the eleven other Life patterns match TerraME cell by cell at every step,
and so does `BandedVegetation` over its 20 steps (a test, against
`tests/goldens/v0.2.0/`); `DaisyWorld` and `Influenza` agree with TerraME
by distribution.

`tests/test_goldens.py` runs these comparisons (`pytest -m golden`, about a
minute; `DISSMODEL_GOLDEN_FULL=1` for every step and the slow ensembles).

## Citation

If you use dissmodel-ca, please cite it with the metadata in
[`CITATION.cff`](CITATION.cff) (GitHub shows it under "Cite this
repository"). The DOI [10.5281/zenodo.23241653](https://doi.org/10.5281/zenodo.23241653) covers every version and
resolves to the latest one; each release also has a DOI of its own on
Zenodo.

## License

GPL-3.0-or-later; see [`LICENSE`](LICENSE). The models are ports of
TerraME's `ca` package, which is distributed under GPL-3.0, so this
package carries the same license. Versions up to 0.2.0 were released
under MIT.
