#!/bin/bash
set -e

SNAPSHOT=/app/data/faultlens_snapshot.snapshot
STORAGE=/app/data/qdrant_space

# Restore snapshot once into embedded storage before the API starts.
# The API server will then open the same storage path.
if [ -f "$SNAPSHOT" ] && [ ! -d "$STORAGE/collection/faultlens" ]; then
    echo "Restoring Qdrant snapshot into $STORAGE ..."
    python3 - <<'PYEOF'
import pathlib
from qdrant_client import QdrantClient

SNAPSHOT = pathlib.Path("/app/data/faultlens_snapshot.snapshot")
STORAGE  = "/app/data/qdrant_space"

client = QdrantClient(path=STORAGE)
client.recover_snapshot(
    collection_name="faultlens",
    location=str(SNAPSHOT.resolve()),
)
client.close()
print("Snapshot restored.")
PYEOF
else
    echo "Snapshot already restored or not found - skipping."
fi

exec supervisord -c /app/space/supervisord.conf
