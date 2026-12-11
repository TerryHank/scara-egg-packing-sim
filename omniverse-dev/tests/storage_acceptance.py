import asyncio, hashlib, json, tempfile
from pathlib import Path
import ovstorage

root = Path(__file__).resolve().parents[1]
document = root/'demo'/'carton_drop.usda'
async def main():
    with tempfile.TemporaryDirectory(prefix='ovstorage-test-') as d:
        path = Path(d)/'roundtrip.usda'
        stack = await ovstorage.Stack().backend(ovstorage.file.FileBackend('local')).build()
        data = document.read_bytes()
        await stack.write(path.as_uri(), data)
        read, _ = await stack.read_bytes(path.as_uri())
        assert path.is_file() and read == data and path.read_bytes() == read
        print(json.dumps({'ovstorage': 'local USD round trip passed',
                          'bytes': len(read), 'sha256': hashlib.sha256(read).hexdigest()}))
asyncio.run(main())
