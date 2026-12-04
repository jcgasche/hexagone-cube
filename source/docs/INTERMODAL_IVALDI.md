# Train, plane and car across France: Ivaldi and Vibes' model on our city pairs

First run, 4 December 2026. Code: `model/intermodal.py`, results: `model/outputs/intermodal.json`. Not wired into the site: this is a test of method, and it rests on three figures we do not have.

## The two papers

- M. Ivaldi and C. Vibes, "Intermodal and Intramodal Competition in Passenger Rail Transport", working paper, 23 March 2005 (SSRN 637242; published as "Price Competition in the Intercity Passenger Transport Market: a Simulation Model", Journal of Transport Economics and Policy 42, 2008).
- M. Ivaldi and C. Vibes, "Analyse coût-bénéfice dans un contexte de concurrence intermodale et intramodale", Économie & prévision 178-179, 2007, pages 41 to 49, https://shs.cairn.info/revue-economie-et-prevision-1-2007-2-page-41

The PDFs are not in this public repository, because the publishers' terms do not allow redistribution; copies are in the project's private files.

## What the method is

One city pair is one market. A traveller chooses a mode (train, plane, car), then a service inside the mode, or does not travel at all (the "outside alternative"). Demand is a nested logit. Each service has a quality index made of a constant, its speed and its frequency. Operators set prices against each other (Bertrand-Nash). The model is calibrated, not estimated: it needs, for one pair, the passengers of each service, the usual price paid, speed, frequency, and a few marginal costs or price elasticities from the literature. The share of people who do not travel is set by judgment (30 % for leisure, 15 % for business).

The 2007 paper is our case exactly: a new piece of rail infrastructure enters as a faster rail service, the model gives the new prices and shares, the traffic taken from each mode, the traffic induced, and the travellers' gain (consumer surplus). On Cologne to Berlin, an express train at 220 km/h cuts the non-travellers by 29 % (business) to 54 % (leisure).

## What transposes, and what we did

Everything transposes: the papers were written to be used "when detailed data are not available". We took:

- the demand and price equations as written (their equations 5, 6, 8 and 9);
- their euro values of quality: one more kilometre a minute of speed is worth 30.3 euros to a leisure traveller and 58.75 euros to a business traveller; frequency as they weigh it;
- their share of non-travellers and their within-mode correlation (0.26 and 0.21);
- their calibration step for the price sensitivity: set on each market from a price elasticity of the literature. We used -1.25 for the train, the value they find for Deutsche Bahn.

From our side: the 19 city pairs whose rail route runs through Paris and that have a counted air flow (DGAC 2025); rail times and trains a day read from SNCF's timetable for 8 of them (rounded estimates for the other 11); two rail services where a direct train round Paris exists (it stays; the journey with a change of station becomes a through train).

## Results (19 pairs, a year)

| | Their method, price sensitivity set on each pair | Their Cologne-Berlin parameters copied as they are |
|---|---|---|
| Rail passengers today (assumed, see below) | 0.98 million | 0.98 million |
| New rail passengers | +230,000 (+23 %) | +450,000 (+46 %) |
| of which from the plane | 37,000 to 80,000 (16 to 35 %) | 75,000 to 143,000 |
| of which from the car | 35 to 56 % | 34 to 55 % |
| of which new trips | about 30 % | about 30 % |
| Travellers' gain | 17 million euros a year | 20 million euros a year |
| With the operators' price reaction | train fares up 1 to 4 euros, new rail passengers +20 % | +38 % |

Reading:

1. **The response to time is a little stronger than in the study.** With time alone (frequency held), rail traffic rises 18 %, an elasticity to travel time of -1.3 to -1.8 on most pairs; the study uses -1.0 to -1.1.
2. **Fewer passengers leave the plane than the study counts.** The study's curve (rail's share by rail time) moves 193,000 air passengers; this model moves 37,000 to 80,000. The gap is largest on Bordeaux-Lille (8,000 against 54,000) and Bordeaux-Strasbourg (5,000 against 31,000). In a logit, the train takes from each mode in proportion to its share, and the plane does not lose more because it is the closest rival. Plane-to-train is 2 % of the study's benefits, so the stake is small, but the direction matters.
3. **Most new rail passengers come from the car** (a third to a half), then new trips (30 %), then the plane. On the Marseille through station SNCF Réseau finds 62 % from the road and 17 % induced.
4. **Copying the German parameters doubles the answer.** The price sensitivity found on Cologne-Berlin, where the train has half the leisure market, is too strong for pairs where it has a tenth. This is why the calibration must be redone per market, as the paper says.
5. **Toulouse-Lille confirms Ivaldi's remark**: the plane loses 1,600 passengers out of 112,000.

## What blocks a real answer: the data we miss

The split between plane, car and new trips above is not a finding. It follows mechanically from three figures we assumed.

| # | Missing | What we assumed | Who has it |
|---|---|---|---|
| 1 | **Rail passengers by city pair** (the 19 pairs, a year, both directions) | Derived from the air count with a published share-by-time curve: 0.98 million in all | SNCF Voyageurs; inside SNCF Réseau's national passenger model |
| 2 | **Car travellers by city pair** | 40, 55 or 70 % of travellers | The ministry's MODEV matrices; mobile-phone data |
| 3 | **Share of non-travellers** (market size) | The paper's 30 % and 15 %, set by judgment for Germany in 2003 | A question for the authors: how would they set it for France? |
| 4 | Usual fare paid by mode and by pair | Train 80, plane 90 euros (leisure) | SNCF yield data; DGAC price observatory gives an index, not levels |
| 5 | Share of business travellers | 25 % on every mode | The 2019 mobility survey detailed files; SNCF |
| 6 | Marginal cost per passenger, train and plane | Recovered from the price equation: 16 to 29 euros for the train | Operators (Deutsche Bahn gave 13 euros in the paper) |
| 7 | Coach and car-sharing passengers | Left out, as in the paper | ART for coach |

Also to do: read the timetable for the 11 pairs with estimated times; add pairs without a counted air flow (Rennes-Strasbourg, Rennes-Dijon, Lille-Dijon), which need figures 1 and 2 to exist at all.
