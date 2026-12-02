# Last touches on the built notebook: check it, set an orthographic camera, save and let go of the file.
import json
ROOT = "C:/Users/andrewswanson/Desktop/Hackallax"
exec(compile(open(ROOT + "/ntop/build/units.py", encoding="utf-8").read(), "units.py", "exec"))   # read(), app_scale()
V = json.load(open(ROOT + "/ntop/build/notebook_values.json"))["values"]
if notebook.block_state("Rotor")["buildState"] != "e_OK" or not notebook.get_block_input("All Design Checks Pass", "Input"):
    raise RuntimeError("the notebook did not build or a design check in section 09 fails: not finalized")
K = app_scale()                      # the camera takes the session's own length unit
mid = 0.5 * (V["Housing Outer Radius"] + V["Ground Z"])
view.set_camera(eye=[36 * K, 50 * K, (22 + mid) * K], target=[0, 0, mid * K], up=[0, 0, 1],
                view_width=1.6 * (V["Housing Outer Radius"] - V["Ground Z"]) * K, projection="orthographic")
for s in notebook.list_sections()[1:10]:
    notebook.collapse_section(s["id"])
print("built and all design checks pass; session length unit:", notebook.get_block_input_units("Pitch Radius", "Input"))
notebook.save_notebook()
notebook.new_notebook()
print("saved and closed")
