# KLayout macro run by tools/demo/layout.sh: creates named views (Bookmarks menu) on the open layout.
# With SHOT=<png> in the environment it also saves an image of the first view and exits (used to verify that the window opened).
import os

import pya

mw = pya.Application.instance().main_window()
mw.load_layout(os.environ["GDS"], 1)
lv = mw.current_view()
if os.environ.get("LYP"):
    lv.load_layer_props(os.environ["LYP"])
    it = lv.begin_layers()
    while not it.at_end():
        node = it.current()
        if (node.name or node.source).startswith("areaid"):  # areaid.standardc lies on every cell row and hides the die
            node.visible = False
        it.next()
lv.max_hier()
cv = lv.active_cellview()
top = cv.layout().top_cell()
box = top.bbox()
um = lambda f: int(f * 1000)
macro = None
for inst in top.each_inst():
    if "sram" in inst.cell.name.lower():
        macro = inst.bbox()
        break


def view(name, b):
    lv.zoom_box(pya.DBox(b.left / 1000.0, b.bottom / 1000.0, b.right / 1000.0, b.top / 1000.0))
    lv.bookmark_view(name)


view("whole die", box)
if macro:
    view("SRAM macro", macro)
    w, h = box.width(), box.height()
    view("datapath row (right of the macro)", pya.Box(macro.right + um(20), macro.bottom, macro.right + int(w * 0.25), macro.bottom + int(h * 0.12)))
view("power grid (corner)", pya.Box(box.left, box.bottom, box.left + int(box.width() * 0.08), box.bottom + int(box.height() * 0.08)))
lv.zoom_fit()
shot = os.environ.get("SHOT")
if shot:
    lv.save_image(shot, 1200, 700)
    mw.close_all()
    pya.Application.instance().exit(0)
