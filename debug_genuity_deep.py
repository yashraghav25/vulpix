
import pkgutil
import genuity

print("Walking genuity packages:")
for loader, name, is_pkg in pkgutil.walk_packages(genuity.__path__, genuity.__name__ + "."):
    if "tabudiff" in name:
        print(name)
        try:
             mod = __import__(name, fromlist=['*'])
             print("  Exports:", dir(mod))
        except Exception as e:
             print("  Could not import:", e)
