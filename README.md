# PlayStation BIN Extractor

A small Python utility for extracting visible files and folders from PlayStation-style `.bin` disc images.

Important: a `.bin` file is usually a raw disc image, not a ZIP file. This tool reads the ISO9660 filesystem inside the image and copies those files out. It does not decompress custom game archives inside the disc.

## Features

- Extracts files from common PlayStation `.bin` layouts
- Supports raw ISO-style and CD sector images
- Preserves disc folders
- No third-party Python packages required
- Includes a Windows drag-and-drop launcher

## Easy Windows Use

Drag a `.bin` file onto:

```text
run_psx_bin_extractor.bat
```

The extracted files will be saved next to the `.bin` file in a folder named like:

```text
YourGame_extracted
```

## Command-Line Use

```powershell
python psx_bin_extractor.py "C:\path\to\game.bin"
```

Choose a specific output folder:

```powershell
python psx_bin_extractor.py "C:\path\to\game.bin" --output "C:\path\to\extracted-files"
```

## Supported Image Layouts

The extractor tries these common layouts:

- 2048-byte ISO sectors
- 2352-byte Mode 1 sectors
- 2352-byte Mode 2 XA/Form 1 sectors
- 2336-byte Mode 2 sectors

## Requirements

- Python 3.10 or newer
- A PlayStation `.bin` image that contains an ISO9660 filesystem

## Notes

Some games use multiple tracks, unusual dumps, or custom archive formats inside the extracted files. Those may need a specialized extractor after this first pass.
