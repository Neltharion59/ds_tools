# ds_tools

Image file conversion utilities.

## Setup

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then from the repository root:

```powershell
uv sync
```

This creates `.venv` and installs the dependencies pinned in `uv.lock`.

## Usage

Convert every file of one format in a directory to another format:

```powershell
uv run file_conversions/run_conversion.py psd png "C:\path\to\folder"
```

Supported formats: `png`, `jpg`/`jpeg`, `dds`, `webp`, `psd`, `raw`.

Preset scripts are also available (edit `path_wd` at the top of each file to change the target directory):

```powershell
uv run file_conversions/psd2png.py
uv run file_conversions/psd2raw.py
uv run file_conversions/png2psd.py
uv run file_conversions/webp2png.py
```

Raw conversion uses `file_conversions/utils/PsdToRaw.exe` (Windows).
