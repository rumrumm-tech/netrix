import os

# GUI tests run headless on CI and developer machines alike.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
