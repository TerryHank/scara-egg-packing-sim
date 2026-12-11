from omni.kit_app import KitApp
from pathlib import Path
import os

root = Path(__file__).resolve().parents[1]
app = KitApp()
local = os.environ.get("OMNI_DEV_KIT_EXTS")
options = ["--no-window", "--portable-root",
           os.environ.get("OMNI_DEV_PORTABLE_ROOT", "/tmp/dawson-kit-portable"),
           "--ext-folder", str(root / "kit-exts"), "--enable", "dawson.omniverse.smoke",
           "--enable", "omni.usd-1.20.1", "--/app/enableStdoutOutput=true"]
if local:
    options += ["--ext-folder", local, "--/app/extensions/registryEnabled=false"]
else:
    options += ["--/app/extensions/registryEnabled=true"]
app.startup(options)
try:
    import omni.usd
    context = omni.usd.get_context()
    scene = root / "demo" / "carton_drop.usda"
    assert context.open_stage(str(scene)), f"Failed to open {scene.name}"
    stage = context.get_stage()
    assert stage and stage.GetPrimAtPath("/World/UpperCarton")
    from pxr import Sdf, Usd
    assert stage.GetPrimAtPath("/World/UpperCarton").CreateAttribute(
        "acceptance:kitRoundTrip", Sdf.ValueTypeNames.Bool, custom=True).Set(True)
    target = root / "demo" / "kit_roundtrip.usda"
    assert stage.GetRootLayer().Export(str(target))
    check = Usd.Stage.Open(str(target))
    assert check.GetPrimAtPath("/World/UpperCarton").GetAttribute("acceptance:kitRoundTrip").Get() is True
    print(f"KIT_USD_PASS prims={sum(1 for _ in check.Traverse())} edit_export_reopen=pass", flush=True)
finally:
    status = app.shutdown()
assert status == 0,status
