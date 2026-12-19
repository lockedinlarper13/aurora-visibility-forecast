"""Print interpreter + installed distributions (pip-freeze equivalent; works in venvs without pip)."""
import importlib.metadata as m
import platform
import sys

print('python', sys.version.replace('\n', ' '))
print('executable', sys.executable)
print('platform', platform.platform())
for x in sorted({f"{d.metadata['Name']}=={d.version}" for d in m.distributions()}, key=str.lower):
    print(x)
