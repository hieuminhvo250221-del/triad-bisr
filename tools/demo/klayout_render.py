# Headless KLayout rendering of a GDS or a DEF:
#   IN=<gds|def> OUT=<png> [LEFS=a.lef:b.lef] [W=1600] [SHOW=cells|pdn|route]   (SHOW selects what a DEF contributes) klayout -zz -r tools/demo/klayout_render.py
import os

import pya

inp, out, w = os.environ["IN"], os.environ["OUT"], int(os.environ.get("W", "1600"))
lv = pya.LayoutView()
opts = pya.LoadLayoutOptions()
if inp.endswith(".def"):
    cfg = opts.lefdef_config
    cfg.lef_files = [p for p in os.environ.get("LEFS", "").split(":") if p]
    cfg.read_lef_with_def = False
    cfg.dbu = 0.001
    show = os.environ.get("SHOW", "cells")
    for attr, val in (("produce_cell_outlines", True), ("produce_obstructions", False), ("produce_blockages", False),
                      ("produce_pins", show == "route"), ("produce_via_geometry", show != "cells"),
                      ("produce_routing", show == "route"), ("produce_special_routing", show == "pdn"),
                      ("produce_placement_blockages", False), ("produce_regions", False), ("produce_fills", False)):
        try:
            setattr(cfg, attr, val)
        except Exception:
            pass
lv.load_layout(inp, opts, "", True)
lv.add_missing_layers()
lv.max_hier()
lv.set_config("background-color", "#ffffff")
lv.set_config("grid-visible", "false")
box = lv.active_cellview().layout().top_cell().bbox()
h = max(200, int(w * box.height() / box.width()))
lv.zoom_fit()
lv.save_image(out, w, h)
print(f"rendered {inp} -> {out} ({w}x{h})")
