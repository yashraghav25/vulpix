
import genuity
import sys
from pathlib import Path

print("Genuity Version:", getattr(genuity, '__version__', 'unknown'))
print("Genuity Path:", genuity.__file__)
print("Dir(genuity):", dir(genuity))

try:
    from genuity import CTGAN
    print("CTGAN found in genuity")
except ImportError:
    print("CTGAN NOT found in genuity")
    
# Deep search
def find_cls(module, target):
    for name in dir(module):
        try:
            attr = getattr(module, name)
            if name == target:
                print(f"FOUND: {module.__name__}.{name}")
            elif hasattr(attr, '__path__'): # is package
                # Recursion logic is complex, just manual check known paths
                pass
        except:
            pass
            
import genuity.core_generator as cg
print("Dir(core_generator):", dir(cg))

try:
    import genuity
    import genuity.core_generator.ctgan as ctgan_pkg
    print("Dir(ctgan_pkg):", dir(ctgan_pkg))
    
    for attr in dir(ctgan_pkg):
        print(f"  {attr}: {type(getattr(ctgan_pkg, attr))}")
        
except Exception as e:
    print(e)
