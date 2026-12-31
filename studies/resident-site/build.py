"""Puts the second resident's body and movements together as docs/resident.js, for the keep's page:

    py -X utf8 studies/resident-site/build.py

form, craft, hook, motion and activities are Codex's long hook study (02), copied as they are. The places where the
page needs them to differ are named here, and stop the build if they no longer match."""
from pathlib import Path

HERE = Path(__file__).resolve().parent


def between(text, start, end, new):
    assert text.count(start) == 1 and text.count(end) == 1, (start[:40], end[:40])
    a, b = text.index(start), text.index(end)
    assert a < b
    return text[:a] + new + text[b:]


def motion(text):
    # Rooken stood beside him in the study for scale; here time is his own, and never loops
    text = between(text, "const K=buildScaleKnight();", "// Metres in the root frame.", "let clock=0;\nfunction phaseAt(t,rate){return clock*rate}\n")
    for old, new in [
        ("function pose(a,t){", "// q: how much he is moving (m), how far he floats (hover), where he is between standing and lying (u), looking about\n"
                                "// (gaze, look), turning his head (turn), and his hands on their way to something he is about to hold (tuck, to)\nfunction settle(a,q){"),
        ("const travel=scalePose(t),m=pace(min(t,10)).m;", "const t=clock,m=q.m;"),
        ("const u=movement(t),", "const u=q.u,"),
        ("const gaze=ease(8.5,10,t)*ease(13.2,12,t);", "const gaze=q.gaze;"),
        ("const hover=(1-ease(8.1,9.34,t))*(.112+.015*wave)+ease(period-1.32,period-.1,t)*(.112+.015*wave);", "const hover=q.hover*(.112+.015*wave);"),
        ("head.rotation.y+=gaze*(.42-.83*ease(10.25,12.1,t));", "head.rotation.y+=gaze*q.look+q.turn;"),
        ("    const folded=body.quaternion", "    if(q.tuck){palm.position.lerp(q.to[s<0?0:1].p,q.tuck);palm.position.z+=.07*sin(PI*q.tuck);palm.quaternion.slerp(q.to[s<0?0:1].q,q.tuck);palm.scale.setScalar(1+(q.to[s<0?0:1].s-1)*ease(.7,1,q.tuck))}\n    const folded=body.quaternion"),
        ("arm.solve(a,down,sleep,release,ease(11.69,12.35,u));", "arm.solve(a,down,sleep,release*(1-q.tuck*q.grip),ease(11.69,12.35,u)*(1-q.tuck*q.grip));"),
        # cloth that yields to the ground: the ground he is on, wherever that is
        ("    o.updateWorldMatrix(true,false);inv.copy(o.matrixWorld).invert();", "    o.updateWorldMatrix(true,false);rel.copy(actor.root.matrixWorld).invert().multiply(o.matrixWorld);inv.copy(rel).invert();"),
        ("applyMatrix4(o.matrixWorld);\n      v.y=max", "applyMatrix4(rel);\n      v.y=max"),
        ("rest=p.array.slice(),v=V(),inv=new T.Matrix4();", "rest=p.array.slice(),v=V(),inv=new T.Matrix4(),rel=new T.Matrix4();"),
        ("  return travel;\n}\n", "}\n"),
    ]:
        if old == "  return travel;\n}\n":
            assert text.endswith(old), "end of pose"
            text = text[:-len(old)] + new
            continue
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return text


def activities(text):
    text = text[:text.index("function animateStudy(mode,t){")]
    for old, new in [
        ("  pose(a,base);\n  a.pole.visible=false;\n", "  settle(a,{...SAT,turn:0});\n  held.copy(a.head.quaternion);\n"),       # his scythe stays where he laid it
        ("  a.head.rotation.set(tilt,look,.025*sin(wave*2));\n", "  a.head.rotation.set(tilt,look,.025*sin(wave*2));\n  a.head.quaternion.slerp(held,1-lift.k);\n"),
        ("  a.body.rotation.x+=.014*sin(wave*2-.6);\n", "  a.body.rotation.x+=.014*sin(wave*2-.6)*lift.k;\n"),
        ("  arm.solve(a,1,0,1,1,point);\n", "  arm.solve(a,1,0,1,1,point.clone().multiplyScalar(lift.s).add(lift.p));\n"),
        ("  palm.position.copy(localPoint(frame,0,d,0));\n", "  palm.position.copy(localPoint(frame,0,d,0)).multiplyScalar(lift.s).add(lift.p);palm.scale.setScalar(lift.s);\n"),
    ]:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    assert text.count("-.157") == 2
    text = text.replace("-.157+", "waterAt+").replace("=-.157;", "=waterAt;")
    assert "-.157" not in text and text.count("waterAt") == 2
    return text.replace("'use strict';\n", "'use strict';\nlet waterAt=-.157;      // how far the lake lies below the ground he sits on\nconst SAT={m:0,u:14.4,hover:0,gaze:0,look:0,turn:0,tuck:0,grip:0},held=new T.Quaternion();\n// What he holds, on its way out from under his robe (or up from the ground): its size, its place, how far along\nconst lift={s:1,p:V(),k:1};\n", 1)


def build():
    parts = {n: (HERE / f"{n}.js").read_text(encoding="utf-8").replace("\r\n", "\n") for n in ("form", "craft", "hook", "motion", "activities", "body", "ways", "site")}
    parts["motion"], parts["activities"] = motion(parts["motion"]), activities(parts["activities"])
    inner = "\n".join(parts[n].replace("'use strict';\n", "", 1) for n in ("form", "craft", "hook", "motion", "activities", "body"))
    return ("// The second resident, on the page: his body, how he gets about, and his camp. Fetched only when he is shown.\n"
            "// Built by studies/resident-site/build.py; change the parts there, not this file.\n"
            f"function longHook(THREE, scene) {{\n{inner}\n}}\n{parts['ways']}\n{parts['site']}")


if __name__ == "__main__":
    target = HERE.parent.parent / "docs" / "resident.js"
    target.write_text(build(), encoding="utf-8", newline="\n")
    print(target.name, target.stat().st_size, "bytes")
