# Committed large binary assets

Six distinct original binaries are stored in 33 ordered parts, representing nine original archive paths. Run `python hydrate_large_assets.py` from the research root. It verifies every part and combined SHA256, restores the original paths, and refuses to overwrite changed data. No external network or download is needed after a full Git clone. `--verify-only` does not restore files.
