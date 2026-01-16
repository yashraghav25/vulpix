
import genuity
print("Genuity Version:", getattr(genuity, "__version__", "unknown"))
print("Top level exports:", dir(genuity))

try:
    from genuity import TabuDiffBasicAPI
    print("TabuDiffBasicAPI imported successfully from top level")
except ImportError:
    print("TabuDiffBasicAPI NOT found at top level")

# Try to find it in submodules
import inspect
import pkgutil

def find_class_in_package(package, class_name):
    path = package.__path__
    prefix = package.__name__ + "."

    for _, name, is_pkg in pkgutil.walk_packages(path, prefix):
        if "tabudiff" in name:
            print(f"Found related module: {name}")
            try:
                module = __import__(name, fromlist=[class_name])
                if hasattr(module, class_name):
                    print(f"FOUND {class_name} in {name}")
            except Exception as e:
                pass

find_class_in_package(genuity, "TabuDiffBasicAPI")
