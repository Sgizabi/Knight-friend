"""Run unchanged on both revisions. Opportunity-controlled, synthetic eight-wake days."""
import datetime as dt
import json
import time
from collections import Counter
from unittest.mock import patch

from reliability_test import Clock, OfflineWorld, Script, k, llm


class Meter(Script):
    def __init__(self):
        super().__init__(*(["stone-counting"] * 1440))
        self.calls = Counter()
        self.daily = Counter()
        self.ceiling = Counter()
        self.peak = Counter()

    def chat(self, messages, **kw):
        task = messages[-1]["content"].splitlines()[0][6:]
        reply = super().chat(messages, **kw)
        if task == "reflect":
            data = json.loads(reply)
            i = len(self.reflections)
            data["bookmark"] = i == 1 or i % 41 == 0
            if i == 1:
                data.update(diary="A blue pebble in the snow.", personal=dict(op="set", text="Why blue?"))
            if i == 2:
                data["personal"] = dict(op="remember", text="First snow")
            reply = json.dumps(data)
        inputs = sum(llm.estimate_tokens(m["content"]) for m in messages)
        maximum = int(1.15 * inputs) + kw.get("max_tokens", 1500)
        self.peak[task] = max(self.peak[task], maximum)
        self.calls[task] += 1
        self.daily[Clock.at.date()] += inputs + llm.estimate_tokens(reply)
        self.ceiling[Clock.at.date()] += maximum
        return reply


def measure(test):
    brain = Meter()
    n = k.Knight(brain, "short")
    n.keep["repairs"] = {key: r["needed"] for key, r in k.life.REPAIRS.items()}
    for key in k.life.STRUCTURES:
        b = k.life.start_building(n.keep, key)
        while not b["finished"]:
            k.life.raise_work(n.keep)
    n.memory["pastimes"] = [dict(slug="stone-counting", name="Stones", kind="thoughtful",
                                 place="fire", action="sit", strength=1, times=1, about="stones")]
    start = Clock.at
    samples = {}
    with patch.object(k.Knight, "save_body"), patch.object(k, "preview"):
        for i in range(1440):
            Clock.at = start + dt.timedelta(days=i // 8, minutes=30 * (i % 8))
            n.needs.update(dict.fromkeys(k.life.NEEDS, 50))
            n.events = []
            d = n.decide(n.context(None, None), 0)
            assert d["activity"] == "stone-counting" and brain.options[-1] == brain.options[0]
            n.act(d)
            assert n.events[0]["ok"] and not n.events[0].get("fallback")
            n.reflect(d, None)
            if n.memory["entries_since_condense"] >= 8:
                n.condense()
            if i + 1 in (240, 720, 1440):
                k.save("memory.json", n.memory)
                k.life.save_keep(test.world, n.keep)
                n = k.Knight(brain, "short")
                sizes = {p: (test.world / p).stat().st_size for p in ("memory.json", "diary.jsonl", "evidence.jsonl")}
                if hasattr(k, "continuity"):
                    t = time.perf_counter()
                    for _ in range(500):
                        k.continuity.recall(n.diary[:-2])
                    sizes["recall_us"] = round((time.perf_counter() - t) * 2000, 1)
                samples[(i+1)//8] = sizes
    assert len(k.read_lines("diary.jsonl")) == 1442
    return dict(samples=samples, calls=brain.calls, peak_request=brain.peak, peak_day=max(brain.daily.values()),
                reserved_day=max(brain.ceiling.values()), mean_day=round(sum(brain.daily.values()) / 180))


if __name__ == "__main__":
    fixture = OfflineWorld()
    try:
        fixture.setUp()
        result = measure(fixture)
    finally:
        fixture.doCleanups()
    print(json.dumps(result))
