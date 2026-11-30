# Last touches on the built notebook: an orthographic camera, then save and let go of the file.
import json
ROOT = "C:/Users/andrewswanson/Desktop/Hackallax"
V = json.load(open(ROOT + "/ntop/build/notebook_values.json"))["values"]
if abs(notebook.get_block_input("Shaft Bore Clearance", "Input") - 0.002) > 1e-9:
    notebook.set_block_input("Shaft Bore Clearance", "Input", 0.002, "in")
    notebook.set_block_comment("Shaft Bore Clearance", "Rotor bore over the shoulder, on diameter. Print the bore undersize and ream it with a standard 3/8 in reamer for a sliding fit on the 0.372 to 0.374 in shoulder.\nDefault: 0.002 | Range: 0.001 to 0.004 | Units: in")
mid = 0.5 * (V["Housing Outer Radius"] + V["Ground Z"])
view.set_camera(eye=[36, 50, 22 + mid], target=[0, 0, mid], up=[0, 0, 1], view_width=1.6 * (V["Housing Outer Radius"] - V["Ground Z"]), projection="orthographic")
for s in notebook.list_sections()[1:9]:
    notebook.collapse_section(s["id"])
print(notebook.block_state("Rotor")["buildState"], notebook.get_block_input("All Design Checks Pass", "Input"))
notebook.save_notebook()
notebook.new_notebook()
print("saved and closed")
