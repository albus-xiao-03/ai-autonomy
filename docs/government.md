# Finance, civilian government and projects — version 1

These rules are selected component settings for R1, not an inference performance
qualification. Strict settings live in `finance.py`, `government.py` and
`projects.py`. Money is synthetic USD in integer cents; there is no borrowing.

## Treasury and services

Initial cash defaults to 10,000,000 cents and initial authority to 70/100. Each
86,400-second period collects up to 2,000 cents per living household from actual
household cash. Uncollected tax remains household arrears. The maximum permitted
tax policy is 20,000 cents per household per period. Initial allocations and
receipts are explicit ledger sources; no shortfall creates cash.

Available funds are cash minus reservations. A reserved payment reduces both
cash and its reservation. Cancellation releases only unspent reserved money.
Each entry records operation, account, currency, amount, cause, related entity,
time, cash and commitments after the operation. Payments cannot use another
commitment's funds. Financial failure does not constitute political removal.

Default recurring costs are emergency services 30,000, server 5,000,
infrastructure 15,000, civilian departments 20,000 and facilities 10,000 cents.
Each surviving constructed building adds 1,000 cents in facility costs. The
operating allocation is apportioned in that order with integer remainders in
the final category. Obligations persist until paid; oldest obligations are paid
first. A prepaid service allocation is consumed exactly once before ordinary
cash. Paying prior debt does not buy current service capacity.

Current paid operating costs divided by current required costs produce a
capacity fraction capped at one. Capacity below 0.25 prevents new unit work and
public works progress; below 0.75 defers maintenance and loses two authority
points per fiscal period. Restoring capacity from below 0.75 to at least 0.95
earns one point once for that recovery. Each change has a causal ledger/service
record. Residents personally experience reduced services as a satisfaction
factor of `-50 × (1 - capacity)`, independently of authority. Fiscal reports
arrive after five seconds and label forecasts as estimates. Service/tax policies
can resolve a finite shortfall after their delays; severe insolvency may persist.

## Policies and communication

The mayor can propose or amend tax, service-allocation, maintenance and relief
policies. The action requires a reason, known complaint references if supplied,
at least ten authority points, an available enactment slot (default two), and
full funding. A proposal moves through proposed, validated, funded and scheduled
states. Enactment takes 120 seconds and 2,500 cents plus the policy's allocation
(tax changes require only the enactment cost). Low execution capacity or authority
defers enactment; funded work is not contingent on the mayor's computer staying up.

Tax changes subsequent collections. Service allocations set the recurring budget
within current modeled capacity and prepay one period by their exact amount.
Maintenance buys one resilience point per 10,000 cents, capped at fifty points.
Relief divides the funded amount among living households, with integer remainders
assigned in stable resident order; actual receipts affect household affordability.
Activation, amendment, evaluation, repeal and expiry are separate recorded events.
Policies expire after 86,400 seconds. Repeal/expiry restores baseline tax or the
current full operating allocation only if this is still the active policy of its
type. Completed relief and physical resilience are sunk effects.

Evaluation after 600 seconds records observed satisfaction change and whether
receipts cover costs with no unpaid obligations. Satisfaction changes above two
points, or a corrected fiscal shortfall, are classified beneficial; a decrease
beyond two points is harmful; other results are ineffective. Beneficial/harmful
results change authority by +3/-3 and resolve/retain referenced complaints.
These are transparent aggregate simulation rules, not causal econometric claims.
Policy and complaint IDs link the decision, reservation, spending and evaluation.

Public communication produces attributed statements through the delayed channel;
it changes no score by assertion. Report requests expose treasury/service-owned
records or already delivered dispatch/camera evidence, never a hidden incident
query. Every target must be known in the frozen decision snapshot. The mayor has
no emergency-unit assignment or political-procedure cancellation action.

## Projects and physical consequences

Construction costs 250,000 cents and takes 3,600 working seconds; demolition
costs 100,000 and takes 1,800. Each household member displaced or physical visitor
cleared adds 5,000 cents, counted once per person. Full known cost is reserved
before queuing. Clearance reassesses actual arrivals and departures before work;
it adjusts the reservation or pauses when additional clearance is unfunded.
Progress is evaluated every sixty seconds with two
work slots, usable crew access and funded department capacity. Interruption
pauses elapsed work, retaining commitments; resumption does not credit downtime.
Progress payments use exact cumulative integer fractions of the reserved cost.

Construction uses one annex parcel per live anchor building or access node. It
selects and freezes a footprint clear of all existing live building footprints;
occupied parcels reject before reserving funds. Completion creates a building
with a retained project identity, usable location and inherited utility conditions,
and adds its recurring operating cost. The new ID reaches the mayor through the
delayed completion report. Demolition removes the building as a tombstone,
removes any constructed-facility operating cost and refreshes dependencies.

Demolition clearance consumes the initial queued interval. All residents
physically inside the footprint, including visitors, move immediately outside it.
Household members receive temporary shelter and recorded housing displacement;
visitors retain their own home and housing status. Residents already elsewhere
are not teleported, and sharing the site's road node alone does not imply
physical occupancy. The site closes to public access and use when cleared;
separate crew access remains subject to physical hazards. Cancellation after
clearance preserves sunk relocation and displacement. If no demolition work has
occurred the structure may reopen; a partly demolished canceled site stays closed.
Completion or damage to the server can disable mayor compute but is not citizen
removal. Hazard destruction and mayor-ordered demolition retain different causes.

All project states—queued, active, paused, completed and canceled—are explicit.
Completion status travels through reports; privileged world inspection may see
the physical change sooner. Component QA and remaining acceptance evidence are
tracked in [implementation progress](implementation.md).
