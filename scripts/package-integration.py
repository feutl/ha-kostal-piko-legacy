"""Build an installable integration ZIP without importing HA or downloading packages."""

import ast
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def main() -> None:
    """Package only integration sources and license into a versioned local archive."""
    root = Path(__file__).resolve().parent.parent
    source = root / "custom_components" / "kostal"
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    tree = ast.parse((source / "__init__.py").read_text(encoding="utf-8"))
    versions = [
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "__version__" for target in node.targets)
    ]
    if versions != [manifest["version"]]:
        raise ValueError("Manifest and integration version must match")
    if manifest["requirements"]:
        raise ValueError("Self-contained integration must have no pip requirements")
    english = source / "translations" / "en.json"
    if json.loads(english.read_text(encoding="utf-8")) != json.loads(
        (source / "strings.json").read_text(encoding="utf-8")
    ):
        raise ValueError("English custom-integration translations must match strings.json")
    output = root / ".local" / "dist"
    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"kostal-{manifest['version']}.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as bundle:
        for path in sorted(source.iterdir()):
            if path.is_file() and path.suffix in (".py", ".json"):
                info_name = f"kostal/{path.name}"
                bundle.writestr(info_name, path.read_bytes())
        bundle.writestr("kostal/LICENSE", (root / "LICENSE").read_bytes())
        bundle.writestr("kostal/translations/en.json", english.read_bytes())
    with ZipFile(archive) as bundle:
        if bundle.testzip() is not None:
            raise ValueError("Archive verification failed")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(
        f"{digest}  {archive.name}\n", encoding="ascii"
    )
    print(archive)
    print(f"SHA256: {digest}")


if __name__ == "__main__":
    main()
