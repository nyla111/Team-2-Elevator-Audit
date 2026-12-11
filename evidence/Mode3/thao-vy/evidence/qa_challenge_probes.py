"""QA challenge probes (simulator only, no DB). Run from repo root with PYTHONPATH=."""
from simulation.operational import OperationalError, OperationalSimulator


def new():
    return OperationalSimulator(auto_advance=False, load_from_db=False)


def p_issue7_realistic():
    """#7 without the mid-travel precondition: obstruction during a normal dwell at a served floor."""
    s = new(); c = s.cars["E1"]
    s.submit_car_call("E1", 3); s.submit_car_call("E1", 10)
    while not (c.current_floor == 3 and c.door_state == "OPEN"):
        s.advance(1)
    s.door_obstruction("E1", True)          # valid: car stopped, doors open
    s.advance(4)                             # dwell expires while obstructed
    mid = (c.current_floor, c.door_state)
    s.door_obstruction("E1", False)
    after_clear = (c.current_floor, c.door_state)
    traj = []
    for _ in range(3):
        s.advance(1); traj.append((c.current_floor, c.direction, c.door_state))
    print("#7-realistic: during obstruction", mid, "| after clear", after_clear, "| next 3 s", traj)


def p_d04_open_then_dwell():
    s = new(); c = s.cars["E1"]
    s.door_obstruction("E1", True)
    s.passenger_door_command("E1", "OPEN")
    a = c.door_state
    s.advance(2)
    print("D04 normal_open: after OPEN", a, "| after 2 s", c.door_state,
          "| obstruction_started", c.obstruction_started, "| CLOSE cmds",
          [x["status"] for x in s.commands if "action=CLOSE" in x["detail"]])


def p_d05_periodic():
    s = new()
    for t in range(0, 60, 5):
        s.door_obstruction("E1", True)
        s.advance(5)
    print("D05 periodic re-report every 5 s for 60 s: warnings =",
          sum(i.kind == "DOOR_OBSTRUCTION" for i in s.incidents.values()))


def p_d03_after_fire():
    s = new()
    hall, _ = s.submit_hall_call(origin_floor=10, direction="UP")
    s.advance(1)
    fire = s.building_emergency("FIRE")
    st = s.hall_call_status(hall["request_id"])["status"]
    s.incident_action(fire["incident_id"], "ACKNOWLEDGE", actor="ADMIN")
    s.incident_action(fire["incident_id"], "RESOLVE", actor="ADMIN", technician_confirmation=True)
    after = s.hall_call_status(hall["request_id"])
    print("D03: during FIRE", st, "| after resolve", after["status"], after["assigned_car"],
          "| no reconciliation step was required")


def p_d07_workaround_and_atomicity():
    s = new()
    lost = s.communication_loss("E1"); fire = s.building_emergency("FIRE")
    s.incident_action(fire["incident_id"], "ACKNOWLEDGE", actor="ADMIN")
    s.incident_action(fire["incident_id"], "RESOLVE", actor="ADMIN", technician_confirmation=True)
    c = s.cars["E1"]
    print("D07a: E1 availability", c.availability, "connected", c.connected,
          "| comm incident", s.incidents[lost["incident_id"]].status)
    for name, fn in (("reconcile", lambda: s.reconcile_connection("E1", actor="T")),
                     ("resolve comm incident", lambda: s.incident_action(lost["incident_id"], "RESOLVE", actor="T", technician_confirmation=True)),
                     ("isolate IN_SERVICE", lambda: s.isolate("E1", "IN_SERVICE"))):
        try:
            fn(); print("  ", name, "-> OK")
        except OperationalError as e:
            print("  ", name, "-> rejected:", e)
    s.communication_loss("E1")  # stub re-injection workaround
    try:
        s.reconcile_connection("E1", actor="T")
        print("   workaround (re-inject comm loss, reconcile) -> OK, availability", c.availability)
    except OperationalError as e:
        print("   workaround rejected:", e)

    s = new(); c = s.cars["E1"]
    req = s.submit_car_call("E1", 9); s.advance(1)
    s.building_emergency("FIRE"); s.communication_loss("E1")
    before = (c.availability, c.connected, s.car_calls[req["request_id"]].status)
    try:
        s.reconcile_connection("E1", actor="T")
    except OperationalError as e:
        err = str(e)
    after = (c.availability, c.connected, s.car_calls[req["request_id"]].status)
    print("D07b: before", before, "| rejected:", err, "| after", after)


def p_d08_control():
    for action in ("FALSE_ALARM", "RESOLVE"):
        s = new()
        iid = s.trigger_emergency("E1", "HELP")["incident_id"]
        s.incident_action(iid, "ACKNOWLEDGE", actor="ADMIN")
        s.incident_action(iid, action, actor="ADMIN")
        s.advance(61)
        print(f"D08 close via {action}: escalation events =",
              sum(e["event_type"] == "INCIDENT_ESCALATION" for e in s.events),
              "status", s.incidents[iid].status)


def p_d02_sequence():
    s = new(); c = s.cars["E1"]; c.current_floor = 8
    h = s.trigger_emergency("E1", "HELP")
    s.confirm_help_as_stuck(h["incident_id"], actor="ADMIN")
    s.trigger_emergency("E1", "MEDICAL")
    traj = []
    for _ in range(8):
        s.advance(1); traj.append((c.current_floor, c.door_state))
    print("D02 stuck@8 then MEDICAL: medical_run cmd",
          [x["status"] for x in s.commands if x["command_type"] == "MEDICAL_RUN"], "traj", traj)


def p_d06_obstruction_role():
    s = new()
    s.door_obstruction("E1", True); s.advance(11)
    w = next(i for i in s.incidents.values() if i.kind == "DOOR_OBSTRUCTION")
    s.incident_action(w.incident_id, "RESOLVE", actor="ADMIN", technician_confirmation=True)
    print("D06 obstruction RESOLVE from OPEN (no ack) while active:", w.status,
          "| door", s.cars["E1"].door_state)


def p_d12_help_isolation():
    s = new()
    h = s.trigger_emergency("E1", "HELP")
    hall, _ = s.submit_hall_call(origin_floor=10, direction="UP")
    st = s.confirm_help_as_stuck(h["incident_id"], actor="ADMIN")
    print("D12: hall assigned E1 after HELP:", hall["assigned_car"], "| after stuck:",
          s.hall_call_status(hall["request_id"])["status"], s.hall_call_status(hall["request_id"])["assigned_car"],
          "| incident related_requests", st["related_requests"])


for f in list(globals().values()):
    if callable(f) and getattr(f, "__name__", "").startswith("p_"):
        f()
