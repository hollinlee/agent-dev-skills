#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def iter_images(source_dir, recursive):
    pattern = "**/*" if recursive else "*"
    for path in sorted(source_dir.glob(pattern)):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def path_keys(path):
    name = str(path.resolve())
    if sys.platform in ("darwin", "win32"):
        name = name.casefold()
    keys = {name}
    try:
        stat = path.stat()
    except FileNotFoundError:
        pass
    else:
        keys.add((stat.st_dev, stat.st_ino))
    return keys


def unique_output_paths(output_dir, stem, overwrite, reserved):
    index = 1
    while True:
        suffix = "" if index == 1 else f"-v{index}"
        paths = tuple(
            output_dir / f"{stem}{suffix}{extension}"
            for extension in (".drawio", ".png", ".audit.md")
        )
        candidate_keys = set()
        for path in paths:
            if path.is_symlink() or (path.exists() and not (overwrite and path.is_file())):
                break
            keys = path_keys(path)
            if not keys.isdisjoint(reserved) or not keys.isdisjoint(candidate_keys):
                break
            candidate_keys.update(keys)
        else:
            reserved.update(candidate_keys)
            return paths
        index += 1


def make_manifest(source_dir, output_dir, recursive=False, overwrite=False):
    source_dir = source_dir.resolve()
    output_dir = output_dir.resolve()
    entries = []
    images = list(iter_images(source_dir, recursive))
    reserved = set().union(*(path_keys(image) for image in images))

    for index, image_path in enumerate(images, start=1):
        stem = image_path.stem
        drawio_path, preview_path, audit_path = unique_output_paths(output_dir, stem, overwrite, reserved)

        entries.append(
            {
                "index": index,
                "status": "pending",
                "image": str(image_path.resolve()),
                "drawio": str(drawio_path),
                "preview": str(preview_path),
                "audit": str(audit_path),
            }
        )

    return {
        "source_dir": str(source_dir),
        "output_dir": str(output_dir),
        "recursive": recursive,
        "overwrite": overwrite,
        "image_extensions": sorted(IMAGE_EXTENSIONS),
        "entries": entries,
    }


def print_summary(manifest):
    entries = manifest["entries"]
    print(f"source_dir: {manifest['source_dir']}")
    print(f"output_dir: {manifest['output_dir']}")
    print(f"entries: {len(entries)}")
    for entry in entries:
        print(
            f"{entry['index']:03d} [{entry['status']}] "
            f"{Path(entry['image']).name} -> {Path(entry['drawio']).name}"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Create a Draw.io reconstruction batch manifest from an image folder."
    )
    parser.add_argument("source_dir", help="Directory containing reference images")
    parser.add_argument(
        "--output-dir",
        help="Directory for generated .drawio, .png and .audit.md files (defaults to source_dir)",
    )
    parser.add_argument(
        "--manifest",
        help="Manifest path (defaults to <output-dir>/drawio_batch_manifest.json)",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Scan image files recursively",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow manifest entries to target existing output paths",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Write the manifest JSON file instead of only printing a summary",
    )
    args = parser.parse_args()

    source_dir = Path(args.source_dir)
    if not source_dir.exists() or not source_dir.is_dir():
        print(f"missing directory: {source_dir}")
        return 1

    output_dir = Path(args.output_dir) if args.output_dir else source_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    manifest = make_manifest(
        source_dir,
        output_dir,
        recursive=args.recursive,
        overwrite=args.overwrite,
    )
    print_summary(manifest)

    if args.write:
        manifest_path = Path(args.manifest) if args.manifest else output_dir / "drawio_batch_manifest.json"
        manifest_keys = path_keys(manifest_path)
        if any(
            not manifest_keys.isdisjoint(path_keys(Path(entry[key])))
            for entry in manifest["entries"]
            for key in ("image", "drawio", "preview", "audit")
        ):
            parser.error("manifest path conflicts with an image or assigned output")
        if manifest_path.exists() and manifest_path.resolve().name.lower().endswith(".audit.md"):
            parser.error("manifest path conflicts with an existing audit file")
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"wrote: {manifest_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
