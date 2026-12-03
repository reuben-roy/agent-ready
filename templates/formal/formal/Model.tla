---- MODULE Model ----
EXTENDS Integers

VARIABLE state

TypeOK == state \in {"Idle", "Running", "Done"}

Init == state = "Idle"

Start ==
    /\ state = "Idle"
    /\ state' = "Running"

Finish ==
    /\ state = "Running"
    /\ state' = "Done"

Reset ==
    /\ state = "Done"
    /\ state' = "Idle"

Next == Start \/ Finish \/ Reset

Spec == Init /\ [][Next]_state
====
