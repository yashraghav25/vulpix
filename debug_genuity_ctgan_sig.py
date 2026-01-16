
from genuity.core_generator.ctgan import CTGANAPI
import inspect

print("CTGANAPI Sig:", inspect.signature(CTGANAPI.__init__))
print("CTGANAPI fit Sig:", inspect.signature(CTGANAPI.fit))
