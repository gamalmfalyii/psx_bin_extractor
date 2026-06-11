import argparse
import os
import re
from dataclasses import dataclass
from pathlib import Path


LOGICAL_BLOCK_SIZE = 2048


@dataclass(frozen=True)
class SectorLayout:
    name: str
    sector_size: int
    data_offset: int
    data_size: int


@dataclass(frozen=True)
class DirectoryRecord:
    name: str
    extent: int
    size: int
    flags: int

    @property
    def is_directory(self) -> bool:
        return bool(self.flags & 0x02)


SECTOR_LAYOUTS = [
    SectorLayout("raw 2048-byte ISO", 2048, 0, 2048),
    SectorLayout("2352-byte Mode 1", 2352, 16, 2048),
    SectorLayout("2352-byte Mode 2 XA/Form 1", 2352, 24, 2048),
    SectorLayout("2336-byte Mode 2", 2336, 8, 2048),
]


def clean_name(name: str) -> str:
    if name in ("\x00", "\x01", ".", ".."):
        return name

    name = name.split(";")[0]
    name = name.rstrip(".")
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    return name or "unnamed"


def read_exact(file_obj, offset: int, size: int) -> bytes:
    file_obj.seek(offset)
    data = file_obj.read(size)
    if len(data) != size:
        raise ValueError("Unexpected end of file while reading disc image.")
    return data


class BinImage:
    def __init__(self, path: Path, layout: SectorLayout) -> None:
        self.path = path
        self.layout = layout
        self.file = path.open("rb")

    def close(self) -> None:
        self.file.close()

    def read_sector(self, lba: int) -> bytes:
        offset = (lba * self.layout.sector_size) + self.layout.data_offset
        return read_exact(self.file, offset, self.layout.data_size)

    def read_extent(self, lba: int, size: int) -> bytes:
        chunks = []
        remaining = size
        current_lba = lba

        while remaining > 0:
            sector = self.read_sector(current_lba)
            take = min(remaining, LOGICAL_BLOCK_SIZE)
            chunks.append(sector[:take])
            remaining -= take
            current_lba += 1

        return b"".join(chunks)


def looks_like_primary_volume_descriptor(data: bytes) -> bool:
    return len(data) >= 6 and data[0] == 1 and data[1:6] == b"CD001"


def detect_layout(path: Path) -> SectorLayout:
    size = path.stat().st_size

    for layout in SECTOR_LAYOUTS:
        if size < (17 * layout.sector_size):
            continue

        with path.open("rb") as file_obj:
            offset = (16 * layout.sector_size) + layout.data_offset
            descriptor = read_exact(file_obj, offset, LOGICAL_BLOCK_SIZE)
            if looks_like_primary_volume_descriptor(descriptor):
                return layout

    raise ValueError(
        "Could not find an ISO9660 primary volume descriptor. "
        "This may be a multi-track image, a compressed file, or an unsupported disc format."
    )


def parse_directory_record(data: bytes, offset: int) -> tuple[DirectoryRecord | None, int]:
    if offset >= len(data):
        return None, len(data)

    length = data[offset]
    if length == 0:
        next_sector = ((offset // LOGICAL_BLOCK_SIZE) + 1) * LOGICAL_BLOCK_SIZE
        return None, next_sector

    record = data[offset : offset + length]
    if len(record) < 34:
        return None, offset + max(length, 1)

    extent = int.from_bytes(record[2:6], "little")
    size = int.from_bytes(record[10:14], "little")
    flags = record[25]
    name_length = record[32]
    raw_name = record[33 : 33 + name_length]
    name = clean_name(raw_name.decode("latin-1", errors="replace"))

    return DirectoryRecord(name=name, extent=extent, size=size, flags=flags), offset + length


def read_root_record(primary_volume_descriptor: bytes) -> DirectoryRecord:
    record, _ = parse_directory_record(primary_volume_descriptor[156:], 0)
    if record is None or not record.is_directory:
        raise ValueError("Could not read the root directory record.")
    return record


def iter_directory(image: BinImage, directory: DirectoryRecord) -> list[DirectoryRecord]:
    directory_data = image.read_extent(directory.extent, directory.size)
    records = []
    offset = 0

    while offset < len(directory_data):
        record, next_offset = parse_directory_record(directory_data, offset)
        offset = next_offset

        if record is None:
            continue
        if record.name in (".", "..", "\x00", "\x01"):
            continue
        records.append(record)

    return records


def safe_join(base: Path, *parts: str) -> Path:
    target = base.joinpath(*parts).resolve()
    base_resolved = base.resolve()

    try:
        target.relative_to(base_resolved)
    except ValueError as exc:
        raise ValueError(f"Unsafe output path blocked: {target}") from exc

    return target


def extract_directory(image: BinImage, directory: DirectoryRecord, output_dir: Path, relative_parts: tuple[str, ...]) -> int:
    count = 0
    for record in iter_directory(image, directory):
        current_parts = relative_parts + (record.name,)
        destination = safe_join(output_dir, *current_parts)

        if record.is_directory:
            destination.mkdir(parents=True, exist_ok=True)
            count += extract_directory(image, record, output_dir, current_parts)
            continue

        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("wb") as out_file:
            remaining = record.size
            current_lba = record.extent

            while remaining > 0:
                sector = image.read_sector(current_lba)
                chunk = sector[: min(remaining, LOGICAL_BLOCK_SIZE)]
                out_file.write(chunk)
                remaining -= len(chunk)
                current_lba += 1

        count += 1
        print(f"Extracted {os.path.join(*current_parts)}")

    return count


def extract_bin(bin_path: Path, output_dir: Path) -> int:
    layout = detect_layout(bin_path)
    print(f"Detected layout: {layout.name}")

    image = BinImage(bin_path, layout)
    try:
        primary_volume_descriptor = image.read_sector(16)
        root = read_root_record(primary_volume_descriptor)
        output_dir.mkdir(parents=True, exist_ok=True)
        return extract_directory(image, root, output_dir, tuple())
    finally:
        image.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract ISO9660 files from PlayStation-style .bin disc images."
    )
    parser.add_argument("bin_file", help="Path to the PlayStation .bin file.")
    parser.add_argument(
        "-o",
        "--output",
        help="Folder where extracted files will be saved. Defaults to '<bin name>_extracted'.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    bin_path = Path(args.bin_file).expanduser().resolve()

    if not bin_path.exists():
        raise SystemExit(f"File not found: {bin_path}")
    if not bin_path.is_file():
        raise SystemExit(f"Not a file: {bin_path}")

    output_dir = Path(args.output).expanduser().resolve() if args.output else bin_path.with_suffix("").parent / f"{bin_path.stem}_extracted"
    extracted_count = extract_bin(bin_path, output_dir)
    print(f"Done. Extracted {extracted_count} file(s) to {output_dir}")


if __name__ == "__main__":
    main()
