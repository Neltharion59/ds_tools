import argparse

from image_conversion_common import convert_images


def parse_args():
    parser = argparse.ArgumentParser(
        description="Convert all images in a directory from one format to another."
    )
    parser.add_argument("input_format", help="Source format, e.g. PNG, JPG, DDS, PSD, RAW")
    parser.add_argument("output_format", help="Target format, e.g. PNG, JPG, DDS, PSD, RAW")
    parser.add_argument("target_dir", help="Directory containing the files to convert")
    return parser.parse_args()


def main():
    args = parse_args()
    convert_images(args.input_format, args.output_format, args.target_dir)


if __name__ == "__main__":
    main()
