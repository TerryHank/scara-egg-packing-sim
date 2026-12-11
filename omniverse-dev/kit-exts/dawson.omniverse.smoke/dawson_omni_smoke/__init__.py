import carb
import omni.ext

class Smoke(omni.ext.IExt):
    def on_startup(self, ext_id):
        carb.settings.get_settings().set_bool("/dawson/kit_smoke_ok", True)
        print(f"KIT_EXTENSION_STARTED {ext_id}", flush=True)

    def on_shutdown(self):
        print("KIT_EXTENSION_STOPPED", flush=True)
