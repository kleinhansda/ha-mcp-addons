#!/bin/bash
# Prüft patches/download_rechte.py mit echter ACL: test_download_rechte.sh <site-packages mit core/> (als root)
set -euo pipefail
hier=$(cd "$(dirname "$0")/.." && pwd); t=$(mktemp -d); trap 'rm -rf "$t"' EXIT; chmod 755 "$t"
mkdir "$t/s"; cp -r "$1/core" "$t/s/"; mkdir "$t/ziel"
setfacl -m u:nobody:rwx -m d:u:nobody:rwX "$t/ziel"
python3 "$hier/patches/download_rechte.py" "$t/s"
WORKSPACE_ATTACHMENT_DIR="$t/ziel" python3 - "$t/s/core/attachment_storage.py" <<'PY'
import importlib.util, sys, tempfile
sp = importlib.util.spec_from_file_location("a", sys.argv[1]); a = importlib.util.module_from_spec(sp); sp.loader.exec_module(a)
st = a.AttachmentStorage()
import os, pathlib
alt = pathlib.Path(os.environ["WORKSPACE_ATTACHMENT_DIR"]) / "alt.svg"; alt.write_text("x"); os.utime(alt, (1e9, 1e9))
assert st.sweep_expired() == 0 and alt.exists(), "alte Datei gelöscht"; alt.unlink()
st.save_attachment_bytes(b"x", "bytes.svg")
# andere Partition wie im Container (/tmp und /share): erzwingt den Kopierweg von shutil.move
f = tempfile.NamedTemporaryFile(dir="/dev/shm", delete=False); f.write(b"x"); f.close()
st.save_attachment_from_path(f.name, "pfad.pdf")
PY
n=0
for f in "$t"/ziel/*; do
  setpriv --reuid=65534 --regid=65534 --clear-groups cat "$f" >/dev/null; n=$((n + 1))
  [ "$(stat -c %a "$f" | tail -c 2)" = 0 ] || { echo "FEHLER: $f für alle offen"; exit 1; }
done
[ "$n" = 2 ] && echo "ok: beide Wege lesbar, für andere gesperrt, alte Dateien bleiben"
