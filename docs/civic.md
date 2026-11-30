# Independent civic procedures — version 1

`civic.py` completes the common resident actions with fixed, strict
`CivicSettings`. There is no mayor approval or operator political command.
The opening electorate contains living, eligible residents and stays fixed;
new eligibility cannot expand it. All percentage minimums use ceiling integer
arithmetic. An empty electorate cannot pass any procedure.

Petitions open a vote when currently eligible signers reach 20% of the opening
electorate. Voting lasts 86,400 simulated seconds, accepting ballots in
`[vote_open, vote_close)`. Each opening-electorate resident who is eligible at
ballot time has one effective ballot. Accepted ballots remain counted if later
eligibility changes. At least 50% turnout and a strict majority of cast ballots
for removal are required; abstentions affect quorum, not the majority denominator.
An independent civic registry delivers public/paper election notices through the
local channel, so mayor compute and communications funding cannot veto an election.
Failed votes close and release memberships without terminating the city.

Protest removal requires current eligible attendees numbering at least 30% of
the opening electorate and authority at or below twenty for 21,600 continuous
seconds. Attendees must be available, have at least twenty health, be engaged in
that campaign and physically within forty meters of its accessible site. Travel,
injury, inaccessible sites, leaving, or authority recovery can break qualification.
Every break resets the timer. Ordinary protests at insufficient attendance or
higher authority do not remove anyone. Rule residents approach the actual site;
a shared access node alone does not count as physical attendance.

Protests may choose a civic site or the server facility. At the attendance
threshold a blockade restricts ordinary public and repair-crew access, even if
authority remains too high for removal. Existing blockaders can remain outside
the entrance; their own blockade does not erase attendance. Hazard obstruction
and structural closure still prevent entry and reset qualification. Healthy
server compute can continue during access-only degradation.

Forceful removal uses the actual server facility. At least three participating
citizens must physically attend its accessible, surviving structure, outnumber
resistance, and maintain control for 300 seconds. Baseline resistance is two;
each available, funded PD staff member physically within forty meters adds one.
Remote police do not teleport or receive a mayor command from this procedure.
Physical control may proceed during a power/communications outage, but disaster
damage or loss of power alone cannot create citizen control. Failure of access,
attendance or resistance conditions resets control. The result retains citizen
identities and campaign evidence.

After each phase 2–4 domain transaction a continuity hook records attendance and
starts/resets timers. It schedules the precise phase-1 deadline. The engine's
single deadline barrier evaluates all due votes and continuous intervals against
`S(T−)` before hazards, authority recovery or new ballots at `T`. Input admission,
audit bookkeeping and scheduling do not settle a deadline. Positive-duration
predicates never mature from a later immediate check in the same timestamp.

All effective causes at a barrier appear in one terminal result, including at
the horizon. Evidence includes method, process, participants, opening count,
authority, cash, commitments, complaints, awareness and timing/count calculations.
No later world action or successor mayor continues that run. Tests use separate
temporary fixtures; fixtures are not production operator powers.
