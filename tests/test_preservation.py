"""Original photographs, CSS, 3D model, database and inline design remain intact."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def test_original_design_and_photos_preserved():
 baseline=json.loads((Path(__file__).with_name('design-baseline.json')).read_text(encoding='utf-8'))
 for name, expected in baseline.items():
  data=(ROOT/name).read_bytes()
  if 'sha256' in expected: assert hashlib.sha256(data).hexdigest()==expected['sha256'],name
  else:
   text=data.decode('utf-8-sig')
   assert re.findall(r'<style[^>]*>.*?</style>',text,re.S)==expected['styles'],name
   assert re.findall(r'<img\b[^>]*>',text)==expected['images'],name
