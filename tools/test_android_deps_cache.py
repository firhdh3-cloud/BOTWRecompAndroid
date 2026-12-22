#!/usr/bin/env python3
"""Guard incremental Android dependency preparation and serialized CI builds."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
script = (root / "android/deps/build_deps.sh").read_text(encoding="utf-8")
workflow = (root / ".github/workflows/android-java-compile.yml").read_text(encoding="utf-8")

checks = {
    "unpacked sources are keyed by the verified archive checksum":
        'current=$(sha256sum "$archive" | cut -d \' \' -f 1)' in script
        and 'stamp="$dest/.source-sha256"' in script,
    "unchanged source trees are reused without deletion":
        'if [ -f "$stamp" ] && [ "$(cat "$stamp")" = "$current" ]; then' in script
        and script.index('then\n        return\n    fi') < script.index('rm -rf "$dest"'),
    "changed archives trigger a clean and verified extraction":
        'tar --force-local -xf "$1" -C "$dest" --strip-components 1' in script
        and 'printf \'%s\\n\' "$current" > "$stamp"' in script,
    "native build parallelism is bounded by a validated positive setting":
        'JOBS=${BUILD_JOBS:-$(nproc 2>/dev/null || echo 8)}' in script
        and 'BUILD_JOBS must be a positive integer' in script,
    "CI caches source, output and unpacked dependency work trees":
        'android/deps/src' in workflow and 'android/deps/out' in workflow
        and 'android/deps/work' in workflow,
    "CI limits dependency build parallelism":
        'export BUILD_JOBS=2' in workflow,
    "Android compile runs are serialized per branch without cancelling active builds":
        'group: android-java-compile-${{ github.ref }}' in workflow
        and 'cancel-in-progress: false' in workflow,
}

failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{len(checks) - len(failed)}/{len(checks)} Android dependency-cache checks passed.")
raise SystemExit(bool(failed))
