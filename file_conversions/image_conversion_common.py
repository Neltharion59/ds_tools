import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from psd_tools import PSDImage
from pytoshop import enums, image_data
from pytoshop.user import nested_layers

PSD_TO_RAW = Path(__file__).resolve().parent / "utils" / "PsdToRaw.exe"

FORMAT_ALIASES = {"jpeg": "jpg"}

PILLOW_FORMATS = {
    "png": "PNG",
    "jpg": "JPEG",
    "dds": "DDS",
    "webp": "WEBP",
}

SPECIAL_FORMATS = {"psd", "raw"}

INPUT_FORMATS = set(PILLOW_FORMATS) | SPECIAL_FORMATS
OUTPUT_FORMATS = set(PILLOW_FORMATS) | SPECIAL_FORMATS

RAW_MAGIC = b"ipaR"
RAW_HEADER_SIZE = 16
RAW_PIXEL_FORMAT = "8888"


def _normalize_format(image_format):
    fmt = image_format.strip().lower().lstrip(".")
    return FORMAT_ALIASES.get(fmt, fmt)


def _validate_format(image_format, valid_formats, direction):
    if image_format not in valid_formats:
        raise ValueError(f'Unknown {direction} format: "{image_format}"')


def _find_source_files(directory, source_format):
    suffixes = {f".{source_format}"}
    if source_format == "jpg":
        suffixes.add(".jpeg")

    return sorted(
        path
        for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() in suffixes
    )


def convert_images(input_format, output_format, path_wd):
    source_format = _normalize_format(input_format)
    target_format = _normalize_format(output_format)

    _validate_format(source_format, INPUT_FORMATS, "input")
    _validate_format(target_format, OUTPUT_FORMATS, "output")

    work_dir = Path(path_wd)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_extension = output_format.strip().lstrip(".")

    for source_path in _find_source_files(work_dir, source_format):
        output_path = work_dir / f"{source_path.stem}.{output_extension}"
        _convert_file(source_format, target_format, source_path, output_path)
        print(f"Converted: {source_path.name} -> {output_path.name}")


def _convert_file(source_format, target_format, source_path, output_path):
    needs_image = target_format != "raw" or source_format != "psd"
    image = _read_image(source_format, source_path) if needs_image else None

    try:
        _write_image(image, source_format, source_path, target_format, output_path)
    finally:
        if image is not None:
            image.close()


def _read_image(image_format, file_path):
    readers = {
        "psd": _read_psd,
        "raw": _read_raw,
    }
    reader = readers.get(image_format, _read_pillow)
    return reader(file_path)


def _read_pillow(file_path):
    with Image.open(file_path) as image:
        image.load()
        return image


def _read_psd(file_path):
    psd = PSDImage.open(file_path)
    image = psd.composite()
    if image is None:
        raise ValueError(f"Could not composite PSD image: {file_path}")
    return image


def _read_raw(file_path):
    data = file_path.read_bytes()

    if len(data) < RAW_HEADER_SIZE or data[:4] != RAW_MAGIC:
        raise ValueError(f"Invalid RAW file: {file_path}")

    pixel_format = data[4:8].decode("ascii", errors="replace")
    if pixel_format != RAW_PIXEL_FORMAT:
        raise ValueError(
            f'Unsupported RAW pixel format "{pixel_format}" in {file_path}'
        )

    width, height = struct.unpack_from("<HH", data, 12)
    pixel_count = width * height
    pixels = np.frombuffer(
        data,
        dtype=np.uint8,
        count=pixel_count * 4,
        offset=RAW_HEADER_SIZE,
    ).reshape(height, width, 4)

    rgba = pixels[:, :, [2, 1, 0, 3]]
    return Image.fromarray(np.ascontiguousarray(rgba))


def _write_image(image, source_format, source_path, target_format, output_path):
    if target_format == "psd":
        _write_psd(image, output_path, source_path.stem)
    elif target_format == "raw":
        _write_raw(image, source_format, source_path, output_path)
    else:
        _write_pillow(image, target_format, output_path)


def _write_pillow(image, target_format, output_path):
    if target_format == "jpg" and image.mode != "RGB":
        image = image.convert("RGB")
    elif target_format == "dds" and image.mode not in ("RGB", "RGBA", "L", "LA"):
        has_alpha = "A" in image.getbands() or "transparency" in image.info
        image = image.convert("RGBA" if has_alpha else "RGB")

    image.save(output_path, format=PILLOW_FORMATS[target_format])


def _write_psd(image, output_path, layer_name):
    pixels = np.array(image.convert("RGBA"), dtype=np.uint8)
    height, width = pixels.shape[:2]

    channels = {
        -1: pixels[:, :, 3],
        0: pixels[:, :, 0],
        1: pixels[:, :, 1],
        2: pixels[:, :, 2],
    }

    layer = nested_layers.Image(
        name=layer_name,
        top=0,
        left=0,
        bottom=height,
        right=width,
        channels=channels,
        color_mode=enums.ColorMode.rgb,
    )

    psd = nested_layers.nested_layers_to_psd(
        [layer],
        color_mode=enums.ColorMode.rgb,
    )

    composite = np.transpose(pixels, (2, 0, 1))
    psd.num_channels = 4
    psd.image_data = image_data.ImageData(channels=composite)

    with open(output_path, "wb") as f:
        psd.write(f)


def _write_raw(image, source_format, source_path, output_path):
    with tempfile.TemporaryDirectory() as temp_dir:
        psd_path = Path(temp_dir) / f"{source_path.stem}.psd"

        if source_format == "psd":
            shutil.copyfile(source_path, psd_path)
        else:
            _write_psd(image, psd_path, source_path.stem)

        subprocess.run([str(PSD_TO_RAW), str(psd_path)], check=True)

        raw_path = psd_path.with_suffix(".raw")
        if not raw_path.is_file():
            raise RuntimeError(f"PsdToRaw did not create expected file: {raw_path}")

        if output_path.exists():
            output_path.unlink()
        shutil.move(str(raw_path), str(output_path))


def read_file(input_format, file_path):
    image = _read_image(_normalize_format(input_format), Path(file_path))
    return image, True


def write_file(output_format, image, file_path, output_path):
    source_path = Path(file_path)
    source_format = _normalize_format(source_path.suffix)
    _write_image(
        image,
        source_format,
        source_path,
        _normalize_format(output_format),
        Path(output_path),
    )
