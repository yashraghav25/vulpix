
import pkgutil
import genuity
import sys

with open("genuity_structure.txt", "w") as f:
    for loader, name, is_pkg in pkgutil.walk_packages(genuity.__path__, genuity.__name__ + "."):
        if "tabudiff" in name:
            f.write(f"{name}\n")
            try:
                 mod = __import__(name, fromlist=['*'])
                 f.write(f"  Exports: {dir(mod)}\n")
            except Exception as e:
                 f.write(f"  Could not import: {e}\n")
print("Done writing structure.")
