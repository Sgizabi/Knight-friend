"""Offline contract for the viewer. Run with --sync after adding surveyed pads."""
import json
import re
import sys
import tempfile
from pathlib import Path

import life


def check():
    page = Path(__file__).resolve().parents[1] / "docs" / "keep.html"
    source = page.read_text(encoding="utf8")
    literal = f"const SITE_DATA = {json.dumps(life.PLOT_SITES)};"
    if "--sync" in sys.argv:
        source = re.sub(r"^const SITE_DATA = .*;$", literal, source, flags=re.M)
        page.write_text(source, encoding="utf8", newline="\n")
    assert literal in source and f"const NORTH = {life.PLOTS};" in source
    assert life.COURTYARD == ((-11.9, -2.5, 0), (-11.9, 2.7, 1), (-15.2, -2.5, 0), (-15.2, 2.7, 1))
    assert life.PLOT_SITES[4:] == ((-14, -15, 0), (-9, -15, 0), (-4, -15, 0))
    old = [{"plot": i, "key": key, "place": key, "finished": "2001-01-01", "done": 5, "needed": 5}
           for i, key in enumerate(life.STRUCTURES)]
    with tempfile.TemporaryDirectory() as tmp:
        world = Path(tmp)
        file = world / "keep.json"
        file.write_text(json.dumps({"buildings": old, "repairs": {"doorway": 3}}))
        before = file.read_bytes()
        keep = life.load_keep(world)
        # Keeper, 12-17: the northern sites are open to his own designs, never the catalogue.
        assert life.can_raise(keep) and life.free_plots(keep) == [4, 5, 6]
        assert life.free_plots(keep, own=False) == [] and not life.start_building(keep, "forge")
        assert not life.start_building(keep, "forge", plot=4)
        life.NORTH_OPEN = False
        assert not life.can_raise(keep) and not life.free_plots(keep)
        life.NORTH_OPEN = True
        assert life.preview_sites(keep) == [4, 5, 6]
        assert life.preview_sites(keep, [(-14, -13, -12, -11)]) == [5, 6]
        assert life.preview_sites(keep, [(-17, 0, -18, -10)]) == []
        assert keep["buildings"] == old and file.read_bytes() == before
        keep["buildings"].append(dict(old[0], plot=4, place="north"))
        life.save_keep(world, keep)
        again = life.load_keep(world)
        assert again == keep and again["buildings"][:4] == old
        assert life.preview_sites(again) == [5, 6] and life.free_plots(again) == [5, 6]
        del again["buildings"][2]
        assert life.free_plots(again) == [2, 5, 6] and life.free_plots(again, own=False) == [2]
    print("Plot identity, reservations, old save, open northern sites and round trip passed")


if __name__ == "__main__":
    check()
