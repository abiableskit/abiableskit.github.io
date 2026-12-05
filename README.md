# abiableskit.github.io

My portfolio site: **https://abiableskit.github.io**

Hand-written HTML, CSS and a little JavaScript (no framework, no build step) showcasing eight projects across data analysis, machine learning, BI, data engineering and web development. GitHub Pages serves it straight from the `main` branch.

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

## Hosting

The main address is https://abia-bleskit.vercel.app (deploy with `npx vercel deploy --prod` from this folder;
`.vercelignore` keeps source files off the website, where they are linked on GitHub instead). Pushing to `main` also
updates https://abiableskit.github.io, which stays live so older links keep working.

## Copyright

© Abia Bleskit. All rights reserved; see `LICENSE`. The code is public so it can be read and checked, not reused.
