from omni.kit_app import KitApp
import carb
import importlib.metadata as md
from pathlib import Path
import os

root = Path(__file__).resolve().parents[1]
app = KitApp()
app.startup(["--no-window", "--portable-root", os.environ.get("OMNI_DEV_PORTABLE_ROOT", "/tmp/dawson-kit-portable"),
             "--ext-folder", str(root / "kit-exts"), "--enable", "dawson.omniverse.smoke",
             "--/app/enableStdoutOutput=true", "--/app/extensions/registryEnabled=false"])
try:
    assert carb.settings.get_settings().get_as_bool("/dawson/kit_smoke_ok"), "Extension did not execute"
    print(f"KIT_CAPTURE version={md.version('omniverse-kit')} local_extension=pass", flush=True)
finally:
    code = app.shutdown()
assert code == 0, code
print("KIT_HEADLESS_CORE_PASS")
