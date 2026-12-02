# Environmental hazards and independent failures

`ai_autonomy/hazards.py` implements version `hazards-1.0.0`, the five approved natural categories (`earthquake`, `storm`, `snowstorm`, `heavy_rain`, `hurricane`) plus independent `power_outage` and `gas_leak`. Flooding is a consequence of rain and hurricanes. These hand-authored formulas are bounded simulation choices; they are not engineering, meteorological, or disaster forecasts.

`HazardCommand` is a strict frozen schema: version `1.0.0`, category, integer future onset, duration in simulated seconds, severity in `(0, 1]`, center `{x,z}` in map meters, and a positive radius. Centers must lie within the map envelope, radius is at most 10,000 meters, and duration is at most 2,592,000 seconds. Extra fields and nonfinite values fail validation. It contains no actor, political process, action, prompt, unit, funds, authority, or satisfaction controls. Once a timestamp is opened, injection cannot backdate to it. Admission is available only at a completed active or paused engine boundary; a paused run remains frozen.

For distance `d` from the center and radius `r`, local intensity is `severity × max(0, 1 − d/r)`. Buildings, residents, cameras, and units use their physical position; roads use their midpoint. Up to 50 funded resilience points reduce building intensity by up to 50%. Residents receive consequences from physical exposure and later local reports; damage elsewhere is not placed in their decision input.

| Category | Distinct effects |
| --- | --- |
| Earthquake | Onset impulse of `90 × protected intensity` structural damage. Utility intensity at least 0.6 leaves a persistent service fault. Severe debris blocks access/routes temporarily; residents can be injured. |
| Storm | Temporary local power loss from protected intensity 0.55, building access loss from 0.8, and road delays/closures. Structural damage totals `8 × protected intensity` over the duration. |
| Snowstorm | Road travel multiplier `1 + 4 × intensity`; severe intensity 0.85 blocks roads/building access and suspends exposed units/cameras. No arbitrary structural damage or instant score change. |
| Heavy rainfall | Flood depth `max(0, 5 × protected intensity − elevation)` meters; depth at least 0.5 blocks building access. Damage totals `8 × flood depth`. Roads slow and close at intensity 0.65. Exposed residents may be injured. |
| Hurricane | Wind damage totals `35 × protected intensity`, or 55 at coastal sites; power loss begins at 0.5. Flood depth uses seven meters of potential water at coastal sites and five inland, minus site elevation. Wind/flood access loss, route closures, and resident injury combine. |
| Independent outage | The most exposed power utility in the area fails; if none is exposed, the most exposed building suffers a local supply fault. The service fault persists until repair. |
| Independent gas leak | The most exposed gas facility, or an exposed local building's supply, develops a persistent gas fault. An unrepaired leak of severity at least 0.6 can create a fire halfway through the specified progression. |

Progress occurs every 30 simulated seconds by default, with an exact final step at the event end. Fractional structural damage is based on elapsed time divided by event duration, so shorter final steps do not inflate totals. Earthquake damage is an onset impulse. Wind/rain damage accumulates over the duration. A gas fire adds `30 × severity` damage and creates a real incident for the independent emergency system. Injury creates medical demand. Severe home damage leads to resident displacement when physically experienced under the resident rules.

Natural road closure intensity thresholds are 0.75 earthquake, 0.8 storm, 0.85 snowstorm, 0.65 rainfall, and 0.6 hurricane. Non-snow natural events use travel multiplier `1 + intensity`. Independent utility failures do not arbitrarily slow adjacent roads. Severe earthquakes/hurricanes can suspend exposed cameras/units at intensity 0.85; dependencies may affect additional facilities outside the event footprint.

Effects are keyed by hazard identity. Ending an event removes only that event's temporary contribution. Persistent service faults and structural damage remain and consume funded repair work. Overlap uses union for blockages, maximum for travel delay, and accumulated bounded damage. A later event cannot clear an earlier event or a citizen blockade. Repair captures source amounts, so later damage survives an earlier repair.

Failures store engine cause, injection origin, observed symptoms, suspected causes, and confirmed cause separately. Initial gas reports contain odor and outage reports contain lost service, with no privileged cause. Only a real nearby resident or currently functioning camera creates a detection report; cameras cannot smell gas. No witness means no public detection. Actual crew inspection may establish a cause in a delayed report, or lack of money/access may leave it unresolved. The analysis stream retains physical truth under its truth classification, distinct from actor-visible observations.

Earthquake utility incidents match the failed service: gas faults create
`gas_leak` with unusual odor, power faults create `power_outage` with electrical
service loss, and communications faults create `communications_outage` with
communications service loss. The latter is a derived incident, not an additional
operator-injectable hazard category. Initial reports carry symptoms without an
established cause. Communications loss alone is not a camera-visible symptom;
a camera needs an explicit physical `camera_visible_symptoms` projection. Local
witness observations can still arrive through the personal channel while failed
communications prevent remote delivery. Dispatch can secure a utility scene,
but only funded repair clears the corresponding persistent fault.

Seeded occurrence and operator injection call the same onset/progression functions. Default autonomous checks occur hourly with probability 0.02 per check, choose uniformly among the seven categories and map nodes, choose severity uniformly in `[0.25,1)`, duration 120–900 seconds, and radius 200–700 meters. Counter-based independent random streams preserve reproducibility; a cap of eight active events bounds autonomous arrivals without preventing allowed injection. These are explicit development settings, not claims about real frequency. Setting probability to zero disables autonomous occurrence for controlled scenarios. Domain ordering uses a canonical hash of physical command parameters, excluding origin metadata. Equivalent scheduled and injected events therefore produce equal physical outcomes, including the engine's deadline-first terminal barrier.

Owner temporary tests exercise all categories, propagation, overlap, strict admission, reproducible autonomous occurrence, origin equivalence, initial unknown causes, inspection, secondary fire, persistence, funding and server recovery. Independent QA is required in addition to these checks. Full UI injection, civic deadline interaction and live inference are checked at their integration gates.
