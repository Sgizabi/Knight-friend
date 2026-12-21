"""Optional plans for the courtyard. Only a separate, eligible raise does work."""
import life

PLANNING = True
# A refit and one additional level inside the roof. Neither moves a wall or
# changes what a catalogue building does. No new need bonuses or material costs.
PART = {"renovate": "interior", "extend": "loft"}
SESSIONS = {"renovate": 2, "extend": life.OWN_NEEDED}
FITTINGS = ("bench", "shelves", "lantern", "worktable")
PURPOSES = ("storage", "reading", "rest", "making", "study", "drawing", "writing")


def current(keep):
    return keep.get("alteration") or life.under_way(keep)


def targets(keep):
    return {b["place"]: b for b in life.finished_buildings(keep)
            if life.site_ok(b.get("plot")) and not life.damaged(keep, b["place"])}


def available(keep):
    if not PLANNING:
        return False
    plan = current(keep)
    if not plan:
        return life.can_raise(keep)
    return (life.repaired(keep, "doorway") and not plan.get("paused")
            and life.site_ok(plan.get("plot"))
            and ("alteration" not in keep or plan["place"] in targets(keep)))


def description(plan):
    kind = plan.get("op", "build")
    design = f", {plan['purpose']} with {plan['fitting']}" if "purpose" in plan else ""
    return f"{kind} {plan['name']} on plot {plan['plot']}{design} ({plan['done']}/{plan['needed']})"


def options(keep, work, manage_allowed=True):
    if not PLANNING:
        return ""
    plan = current(keep)
    text = ""
    design = f"purpose {list(PURPOSES)}, fitting {list(FITTINGS)}"
    if plan:
        state = "paused" if plan.get("paused") else "open"
        text = f"Plan ({state}): {description(plan)}."
        if work:
            text += " 'raise' does one session on this plan."
        op = "resume" if plan.get("paused") else "pause"
        if manage_allowed:
            text += (f' With another activity, optional JSON "works":{{"op":""}}: {op}, abandon or revise '
                     f"(include {design}).")
    else:
        if work:
            text = life.describe_building_options(keep)
        sites = targets(keep)
        if sites and manage_allowed and life.repaired(keep, "doorway"):
            lofts = [key for key, b in sites.items() if not b.get("loft")]
            text += ('\nWith an activity other than raise, optional JSON "works":{"op":"","place":"","purpose":"","fitting":""} '
                     "plans later work: "
                     f"op renovate (refit, {SESSIONS['renovate']} sessions) at place {list(sites)}"
                     + (f" or extend (inside loft, {life.OWN_NEEDED} sessions) at {lofts}" if lofts else "")
                     + f"; {design}.")
    return text


def plot_number(value):
    """A plot as he may write it: 4 or "4". Never a boolean. Only plain 0-9 digits count:
    str.isdigit() also passes "²", which int() then refuses, and that stopped a wake."""
    if isinstance(value, str) and value.strip().isascii() and value.strip().isdigit():
        return int(value.strip())
    return value


def manage(keep, request, stamp):
    """A design decision has no physical effect. Save reversals with the wake.
    A refused request comes back with only a summary, so he is told it wasn't recorded."""
    if not PLANNING or not request or isinstance(request, str) and not request.strip():
        return None   # (left out: also false, 0 or "", the ways a model says "none")
    if not isinstance(request, dict):   # e.g. "works":"pause": he meant something, so tell him it didn't take
        # (no example op in the reason: naming one would suggest it)
        return {"summary": "the building plan was not recorded (works must be a JSON object, as in the reply format)",
                "refused": True}
    if all(v in ("", None, [], {}) for v in request.values()):
        return None   # (an echoed empty template is no request)
    request = dict(request)
    for key in ("op", "purpose", "fitting"):
        if isinstance(request.get(key), str):
            request[key] = request[key].strip().lower()
    if "plot" in request:
        request["plot"] = plot_number(request["plot"])
    outcome = _manage(keep, request, stamp)
    if isinstance(outcome, str):
        return {"summary": f"the building plan was not recorded ({outcome})", "refused": True}
    return outcome


def _manage(keep, request, stamp):
    op = request.get("op")
    plan = current(keep)
    if "plot" in request and type(request["plot"]) is not int:
        return "plot must be a number"
    if plan and ("place" in request and request["place"] != plan["place"]
                 or "plot" in request and request["plot"] != plan["plot"]):
        return f"the {'paused' if plan.get('paused') else 'open'} plan is for {plan['name']}"
    if op in ("pause", "resume", "abandon"):
        if not plan:
            return "there is no plan to " + op
        if op != "abandon" and bool(plan.get("paused")) == (op == "pause"):
            return "it is already " + ("paused" if op == "pause" else "open")
        if op == "abandon":
            if "alteration" in keep:
                del keep["alteration"]
            else:
                keep["buildings"].remove(plan)
        else:
            plan["paused"] = op == "pause"
        verb = {"pause": "paused", "resume": "resumed", "abandon": "abandoned"}[op]
    else:
        if op not in ("revise", "renovate", "extend"):
            return "op must be one of " + ", ".join(
                ("revise", "pause" if not plan or not plan.get("paused") else "resume", "abandon") if plan
                else ("renovate", "extend"))
        purpose, fitting = request.get("purpose"), request.get("fitting")
        if purpose not in PURPOSES:
            return f"purpose must be one of {', '.join(PURPOSES)}"
        if fitting not in FITTINGS:
            return f"fitting must be one of {', '.join(FITTINGS)}"
        if op == "revise":
            if not plan:
                return "there is no plan to revise"
            if plan.get("purpose") == purpose and plan.get("fitting") == fitting:
                return "the plan already says that"
            if "alteration" in keep:
                b = next((b for b in life.finished_buildings(keep) if b["place"] == plan["place"]), None)
                if not b or b.get(PART[plan["op"]]) == dict(purpose=purpose, fitting=fitting):
                    return "the building already has that"
            verb = "revised"
        else:
            if plan:
                return (f"one plan at a time, and the plan for {plan['name']} is "
                        + ("paused" if plan.get("paused") else "open"))
            if not life.repaired(keep, "doorway"):
                return "the doorway needs mending first"
            place = request.get("place")
            sites = targets(keep)
            b = sites.get(place) if isinstance(place, str) else None
            if not b:
                return "place must be one of " + ", ".join(sites) if sites else "no finished building is free to work on"
            if request.get("plot", b["plot"]) != b["plot"]:
                return f"{b['name']} stands on plot {b['plot']}"
            if op == "extend" and b.get("loft"):
                return f"{b['name']} already has its loft"
            if b.get(PART[op]) == dict(purpose=purpose, fitting=fitting):
                return f"{b['name']} already has that"
            plan = dict(op=op, place=place, name=b["name"], plot=b["plot"], started=stamp,
                        done=0, needed=SESSIONS[op])
            keep["alteration"] = plan
            verb = "made"
        plan.update(purpose=purpose, fitting=fitting)
    return {"change": op, "plan": dict(plan), "summary": f"{verb} a plan to {description(plan)}; no building work"}


def work(keep, stamp):
    plan = keep["alteration"]
    b = targets(keep)[plan["place"]]
    plan["done"] += 1
    result = {"ok": True, "plan": dict(plan)}
    if plan["done"] == plan["needed"]:
        part = PART[plan["op"]]
        result["plan"]["finished"] = stamp
        result.update(previous=b.get(part), change="finished", summary="finished work to " + description(plan))
        b[part] = dict(purpose=plan["purpose"], fitting=plan["fitting"])
        del keep["alteration"]
    else:
        result.update(change="progress", summary="worked on plan to " + description(plan))
    return result
