# Paris Through Stations

A pre-feasibility case, written as an interactive document, for one project: replacing the four Paris terminals used by high-speed
trains by three deep through stations (Paris Nord-Est under Gare du Nord and Gare de l'Est, Gare de Lyon, Montparnasse) on a triangle
of TGV tunnels ("the plan", 15 October 2026, version 4.1). Regional express trains run through Paris in the TGV tunnels, on the
2-minute paths between the TGVs of the 12-minute beat (condition: signalling for trains about 1.5 minutes apart). RER G
(formerly suburban lines P and N) has its own tunnel from the east through Nord-Est and a stop at Châtelet-Les Halles to Montparnasse
and the Atlantic side; RER F (formerly H, K and L) runs under Nord-Est to a new deep through station under Saint-Lazare. Line R stays
on a small surface terminal at Gare de Lyon. 44.5 km of twin-track tunnel and 42 platform tracks in all. The tunnels come up on the existing tracks at the ring road (on the
eastern line at Rosa Parks). No train reverses in Paris. The concept, the central figures and the model keys are in
`docs/TRIANGLE_BRIEF.md`.

The document is one self-contained HTML page built from independent sections. Each section can be worked on alone:
its text, its interactive parts, its data and its sources live in one folder.

## Read it

Open `index.html` (French) or `en.html` (English), at the root of the repository, in a browser. The site is also published with GitHub Pages from the root of master. Nothing else is needed (the two web fonts load from Google Fonts; without a connection
the page falls back to system fonts).

## Rebuild it

```
python3 build.py                 # assembles src/ into ../index.html (French) and ../en.html (English)
```

Python 3 only, no packages. The build fills in the numbers of the text from the model results, numbers the sources, checks that
every internal link has a target, and warns about long dashes.

To work on one section and look at it (see CONTRIBUTING.md for the conventions):

```
python3 build.py --only financing --out dist/dev-financing.html
node tools/shot.js --file dist/dev-financing.html --hash financing --full --out /tmp/financing.png     # needs Playwright
```

## Change a number

Numbers are never typed into the text. They come from the model:

```
python3 model/nordest.py         # access, traffic, cost                 -> model/outputs/nordest.json
python3 model/finance.py         # the two accounts, return, taxes       -> model/outputs/finance.json
python3 model/french.py          # the French appraisal, every benefit     -> model/outputs/french.json (about 25 seconds)
python3 model/export.py          # data the site reads                   -> src/data/model.json, finance.json, french.json, points.json
python3 model/timetable.py       # the hour of trains (about 20 minutes)  -> src/sections/timetable/data.json
python3 model/table_timetable.py # the TGV hour shown, and the TER hour checked against it -> src/sections/timetable/data.json
python3 model/headway.py         # the least time between two trains in the tunnels (about a minute) -> src/sections/headway/data.json
node tools/check_headway_sim.js  # the simulator of that annex gives the same least times as the model
python3 model/throat.py          # the junctions of the stations: crossings, lengths of blocks and of points (about two minutes) -> src/data/throat.json
node tools/check_model.js        # the browser model must give the same numbers as the Python one
node tools/check_algorithms.js   # every 'See the algorithm used' script runs on its own with python3
python3 build.py
```

Change an assumption in `model/nordest.py`, `model/finance.py` or `model/french.py` (every assumption is a named constant with a comment), run the
commands in that order, and every chapter follows. `docs/TRIANGLE_BRIEF.md` lists the keys the templates and scripts can read.

## What is where

| Path | What it is |
|---|---|
| `src/sections/manifest.json` | Order, titles and headings of the sections |
| `src/sections/<id>/` | One folder per section: `section.html`, and optionally `section.js`, `section.css`, `data.json`, `sources.json` |
| `src/css/`, `src/js/` | Shared styles and code: page shell, components, charts, the model in the browser |
| `src/data/` | Model results and shared data; `sources.json` is the shared source list, `paris_geo.json` the outline of Paris |
| `model/` | The Python model and its inputs |
| `tools/` | Screenshot and check scripts |
| `src/algorithms/` | The algorithm behind each figure: explanations, code shown, runnable scripts (see CONTRIBUTING.md) |
| `../index.html`, `../en.html` | The built pages, the study itself, in French and English (`dist/` holds trial builds and is not kept) |
| `CONTRIBUTING.md` | How to write a section: components, helpers, rules, agreed anchors |
| `docs/TRIANGLE_BRIEF.md` | The project as modelled: concept, central figures, model keys, writing rules, open study points |

### Sections

| id | Chapter | Interactive parts |
|---|---|---|
| `summary` | Summary | Two accounts at a glance |
| `why` | The problem | One platform in one hour; Lille to Lyon today and through |
| `project` | The project | Map of the network with layers; the numbers; the four parks |
| `stations` | The stations | Plan and cross-sections of the three TGV stations and Saint-Lazare; follow a passenger to the platform |
| `works` | Works and stages | Building methods; year-by-year timeline |
| `service` | Trains and platforms | One hour of trains; which trains pair; the direct link; platform calculator |
| `access` | Reaching the station | Map of 1,000 points, two measures, by direction |
| `timetable` | The timetable | An evenly spaced hour at the three stations: the stations' clocks above an animated map of the trains, high-speed only or every train, against a pulse timed for changes |
| `crossing` | Crossing Paris | Pair selector; regional lines |
| `cost` | Cost | Price explorer; test against built projects |
| `traffic` | Traffic | Evidence from other cities; the estimate |
| `financing` | Financing | The two accounts; the passenger charge; calculator |
| `economy` | Economic return | Benefits, taxes, comparison with other projects |
| `risks` | Risks and next steps | One assumption at a time; study points with filters |
| `zurich`, `elizabeth`, `pulse` | Annexes A to C | Zürich main station, the Elizabeth line, the Swiss timetable |
| `method`, `sources` | Annexes D and E | Method and assumptions; numbered sources |
| `library` | Library of numbers (∑), at the very end | Every variable with its value, unit, meaning, source or calculation, and where the text uses it; the formulas with live results; every constant of the model |

### The model

| File | Role |
|---|---|
| `model/model.py` | Builds the access times of 1,000 points in Paris and 1,265 communes from the regional network data (needs `shapely` and the network file; its results are already in `model/inputs/`, so it only needs re-running if the network or the grid changes) |
| `model/estimate.py` | Shared constants (values of time, traffic by station, elasticities). Earlier material in it that this document no longer uses is not read by the site |
| `model/nordest.py` | The plan: access with a choice of boarding station (Saint-Lazare times derived from the other terminals), passengers crossing Paris, regional trains, service plan (pairings, the direct link, platform rule), bottom-up cost with 15% risk, yearly cost, sensitivity tests, stages |
| `model/finance.py` | Operations and capital accounts, the passenger charge and its effect on traffic, Navigo, taxes, rate of return |
| `model/french.py` | The official French appraisal (DGITM rules: growth, 4.5% rate, horizon 2140, cost of public funds, producers' balances) of the complete list of benefits: time, the railway's own gains, comfort and the regular timetable, job access measured on the census with a land-use ramp, the parks by their visits, the cross-France journeys (bypass travellers, air, fares, carbon), the works' carbon; the year-by-year timeline and budget, the sensitivity cases, and the study's simple reading of the same list |
| `model/airports.py` | From a regional express train to Roissy, Orly and the TGVs, today and with the plan: reads the Île-de-France timetable (IDFM GTFS, not kept in the repository) into `model/inputs/airports.json`, then writes `src/data/airports.json` |
| `model/export.py` | Writes the JSON files of `src/data/` and the two measures of the access map |
| `model/timetable.py` | The hour of high-speed trains: searches the minutes of every train at full capacity, under stated rules, for an evenly spaced hour and for one timed for changes (the comparison) |
| `model/table_timetable.py` | The hour shown: TGVs on the 12-minute beat, every place of every track filled by rule, checked; reads the TER hour of `model/inputs/ter_timetable.json`, checks every rule again against the TGVs and exports it with its measures |
| `model/ter_timetable.py` | The minutes of the regional express trains in the TGV tunnels, fitted between the TGVs by a constraint solver (needs `ortools`; its result is kept in `model/inputs/ter_timetable.json`, so it only needs re-running if the TGV hour or the regional trains change) |
| `model/headway.py` | The annex on train spacing: each train run metre by metre in the tunnels of the triangle and of the approaches (speed limits, slope, points), the least time between two trains block by block (blocking times, UIC code 406) for two sets of train performance and three signalling cases, and the three hours of the timetable replayed on it |
| `model/inputs/` | Access times by point and by commune, three weightings; `job_access.json`, the results of the job-access demand model fitted on the census (code and data in the project files) |
| `src/js/model.js` | The accounts and the cost build-up again, in the browser, for the calculators |

## Publishing

`index.html` and `en.html` are complete pages for any static host, and opens from disk with no server.

## Status

Version of 15 October 2026, evening: the plan with regional express trains in the TGV tunnels (version 4.1), on the 12-minute beat, with 15% risk on the cost, and the approach tunnels ending at the ring road. Nothing here is a design: quantities are planning assumptions and
the drawings are sketches. The access model, traffic estimates and construction cost were checked twice by an independent
reviewer for an earlier report of 12 October 2026. See "What changed in this version" in the Method annex.

## Licence

Text, figures, data and model: [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) (CC BY 4.0), see `LICENSE` at the root.
Credit: Jean-Charles Gasche, Hexagone³, https://jcgasche.github.io/hexagone-cube/
Contact: hexagone.cube.paris@gmail.com
