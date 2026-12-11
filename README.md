# abiableskit.github.io

My portfolio site: **https://abiableskit.github.io**

Hand-written HTML, CSS and a little JavaScript (no framework, no build step) showcasing thirteen projects across data analysis, machine learning, BI, data engineering and web development. GitHub Pages serves it straight from the `main` branch.

To edit: change `index.html` (text and links) or `styles.css` (look), then commit and push. The site updates within a minute.

## Updating the Taskflow live demo
The demo at `/taskflow-kanban/` is a built copy of the [Taskflow](https://github.com/abiableskit/taskflow-kanban) app. After changing
Taskflow, run `./update-taskflow-demo.sh` from this folder: it tests and builds the app, copies the build here, and publishes it.

## Updating the interactive demos
The "Try the analysis" section (`demos.js`) reads `assets/demo-data.json`, which holds real outputs from the Lesedi Copper
model and warehouse and the customer-analysis A/B test. After those projects change, rebuild Lesedi
(`python -m pipeline.run all`) and run `python tools/export_demo_data.py` from this folder, then commit the new JSON.

## Botswana food imports page
`/botswana-food-imports/` is built on Statistics Botswana's published reports. In that folder:
`python build_data.py` downloads the reports, extracts Table 3 and checks it (writes `data/`);
`python analysis.py` runs the walk-forward test and writes `data.json`, which the page reads;
`python build_supply.py` joins FAOSTAT cereal production with UN Comtrade import tonnes (2021–2024), checks Comtrade
against Statistics Botswana and writes `supply.json`; `pytest` runs the checks.

## Project pages added December 2026
Five pages share `assets/minicharts.js` (hand-drawn SVG charts) and `assets/projects.css`. Each folder has a
`build_data.py` that writes the `data.json` the page reads, and a `test_build_data.py` (`pytest` in that folder).

| Page | Data | Rebuild |
|---|---|---|
| `/bw-sa-corridor/` | Real: UN Comtrade (incl. South Africa's HS6 exports with weights) + SAAFF border counts + Botswana Open Stats trade series | `python build_data.py` (reads `../botswana-open-stats/trade_monthly.csv`) |
| `/botswana-unemployment/` | Real: World Bank (ILO modelled) + Statistics Botswana | `python build_data.py --refresh` downloads the World Bank series again |
| `/fleet-dashboard/` | Simulated, seeded | `python build_data.py` |
| `/loan-book/` | Simulated, seeded | `python build_data.py` |
| `/route-optimiser/` | Simulated demand, estimated distances | `pip install -r requirements.txt`, then `python build_data.py` |

## Hosting

The main address is https://abia-bleskit.vercel.app (deploy with `npx vercel deploy --prod` from this folder;
`.vercelignore` keeps source files off the website, where they are linked on GitHub instead). Pushing to `main` also
updates https://abiableskit.github.io, which stays live so older links keep working.

## Copyright

© Abia Bleskit. All rights reserved; see `LICENSE`. The code is public so it can be read and checked, not reused.
