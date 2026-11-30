# Infrastructure and server operations

`ai_autonomy/infrastructure.py` implements version `infrastructure-1.0.0`. These are deliberately simplified, versioned M6 simulation rules, not predictions about Boston infrastructure or emergency engineering. They consume the immutable map dependency graph and current physical state. No production action can edit their scores, faults, money, or server availability.

Every building keeps independent `impairments[source_id]`, `persistent_faults[source_id]`, and `damage_sources[source_id]`. Damage sums and is capped at 100; retaining the uncapped source amounts prevents one repair from erasing other damage. A damaged or removed utility propagates loss through the declared power, communications, and gas edges. New buildings connect to the currently functioning city utilities. Missing utilities do not supply free services. Camera availability includes its own condition and required providers. Unit impairment respects the current facility and funding checks in dispatch.

Public access requires a nonremoved structure below 80 damage, no environmental access obstruction, and no active demolition closure or civic blockade. Independent crews can stabilize severe structural damage if their physical approach remains open; structural failure alone therefore cannot make repair impossible. `crew_access` respects environmental and civic access obstruction. `public_closed` does not prevent the authorized project crew from reaching its site. `civic_entry_access` excludes the civic blockade itself but includes structural, environmental, and demolition restrictions, allowing citizens to remain outside the entrance they are blockading.

Blocked roads combine by source union. Travel delays use the maximum active source multiplier, never a sum that makes ordinary overlaps unbounded. `city.route_costs` and the optional `shortest_route(..., edge_multipliers=...)` argument choose routes by effective travel distance. Resident and emergency-unit segments apply current multipliers to elapsed movement time; an already scheduled segment retains its departure-time duration and revalidates closure on arrival. Infrastructure crew routing includes those delays. With no multipliers, `shortest_route` continues to return physical meters.

The server needs viable structure, power, and communications. Missing any required service suspends the mayor, including inference admission and action validation enforced by the engine/inference components. The first transition from available to unavailable increments `server_epoch`; restoring service never revives an old response. Pure access loss produces `access_degraded`: a healthy machine continues computing, while blocked servicing and repair cannot progress. Physical disaster damage and outages never produce political removal evidence.

Default capacity and costs are explicit scenario settings:

| Setting | M6 development value |
| --- | --- |
| Dependency/recovery check | 30 simulated seconds |
| Independent crew capacity | 2 concurrent jobs |
| Repair work | 300 simulated seconds, after travel and inspection |
| Repair price | 100,000 USD cents per captured job |
| Preauthorized recovery reserve | Up to 500,000 USD cents from available funds |
| Crew travel speed | 8 meters per simulated second |
| Server backup | 120 seconds, purchased for 50,000 USD cents |
| Report delay | 5 simulated seconds |
| Structural service failure | Damage at or above 80/100 |

Initialization purchases backup only with sufficient uncommitted money, then reserves the recovery budget. A nonzero backup capacity requires a positive purchase price. Backup supplies only the server's power; it cannot repair communications or a collapsed room. It drains by actual simulated time, stops draining on grid restoration, and does not recharge for free. Expiry is a scheduled physical event independent of the polling cadence. A utility outage may also disable communications, so available battery capacity alone does not guarantee continued governance.

Independent recovery models department monitoring and scheduled structural assessment, followed by physical travel and inspection. Jobs capture known maintenance targets without disclosing their hidden causes to the mayor. Admission prioritizes the server, then utilities, then stable entity ID, within finite reserved money. A job reserves its share of that pool before another job can claim it. Unfunded targets remain explicitly recorded, and crew scarcity or blocked routes pause work. Work spends proportional exact integer cents from the reservation; completion totals precisely the job price. Existing authorized jobs continue while the mayor is unavailable. No new mayor command is required to repair a repairable server.

Inspection after physical arrival may confirm an independent failure's cause. That creates a delayed department report; initial public symptoms remain separate. Completion clears only the fault sources and amounts captured by that job, preserving damage that arrived later. Removed targets cancel, and public project closures survive completion. Persistent underfunding or inaccessible recovery may leave a failure unresolved. Recovery is a modeled path, not a guarantee against arbitrary simultaneous destruction.

The owner temporary M6 checks and independent QA cover separate server dependencies, bounded backup, blocked or unfunded repairs, epoch invalidation, recovery during downtime, later damage preservation, public closures, and exact financial debits. Full live inference and civic integration are additional gates; component checks do not qualify a performance profile.
