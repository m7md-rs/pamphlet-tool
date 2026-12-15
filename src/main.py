import sys
import argparse

from pypdf import PdfReader, PdfWriter
from pathlib import Path

from impose import impose, DrawOptions, OutputOptions, SignatureOptions
from pad import pad
from calculate_cover_size import calculate_cover_size


def main():
    parser = argparse.ArgumentParser(
        prog="pamphlet-tool",
        description="Prepare PDF for printing"
    )

    subparsers = parser.add_subparsers(required=True, help="subcommands")

    impose = subparsers.add_parser("impose", help="Impose a PDF before printing")
    impose.set_defaults(func=handle_impose)

    impose.add_argument(
        "input_path",
        metavar="input",
        type=Path,
        help="Path for the input PDF that will be imposed"
    )

    impose.add_argument(
        "-s", "--signature-size",
        dest="signature_size",
        type=int,
        default=None,
        help="The number of sheets/booklets per signature (Default: no signatures)"
    )

    impose.add_argument(
        "--rtl",
        dest="right_to_left",
        action="store_true",
        help="Horizontally mirror sheets to support RTL prints"
    )

    impose.add_argument(
        "-a", "--aggregate",
        dest="aggregate_signatures",
        action="store_true",
        help="If signatures are enabled (see -s), then aggregate all signatures into a single PDF"
    )

    impose.add_argument(
        "-k", "--split-sides",
        dest="split_sides",
        action="store_true",
        help="Create a seperate PDF for the front & back sides"
    )

    impose.add_argument(
        "--fold-marks",
        dest="fold_marks",
        action="store_true",
        help="Add a fold mark to the inner-side of each sheet"
    )

    impose.add_argument(
        "--hole-marks",
        dest="hole_count",
        metavar="COUNT",
        type=int,
        default=None,
        help="Add COUNT evenly-spaced hole marks to the inner-side of each sheet"
    )

    impose.add_argument(
        "-o", "--output",
        dest="output_dir",
        type=Path,
        default="./output",
        help="Output directory for the new imposed PDFs (Default: ./output)"
    )

    pad = subparsers.add_parser("pad", help="Insert blank padding pages to the end of a PDF") 
    pad.set_defaults(func=handle_pad)

    pad.add_argument(
        "input_path",
        metavar="input",
        type=Path,
        help="Path for the input PDF that will be padded"
    )

    pad.add_argument(
        "needed_padding",
        metavar="count",
        type=int,
        help="The number of padding pages to be inserted",
    )

    pad.add_argument(
        "-y", "--yes",
        dest="skip_confirmation",
        action="store_true",
        help="Skip the confirmation for overwriting the input file"
    )

    pad.add_argument(
        "-s", "--start",
        dest="pad_start",
        action="store_true",
        help="Pad count pages at the start of the PDF"
    )

    pad.add_argument(
        "-o", "--output",
        dest="output_path",
        type=Path,
        default=None,
        help="Output padded PDF to this path instead of overwriting the input file"
    )

    calculate_cover_size = subparsers.add_parser("calculate-cover-size", help="Calculate the required dimensions for a cover")
    calculate_cover_size.set_defaults(func=handle_calculate_cover_size)

    calculate_cover_size.add_argument(
        "input_path",
        metavar="input",
        type=Path,
        help="Path for an input file to calculate the required cover size for"
    )

    calculate_cover_size.add_argument(
        "-b", "--buffer",
        dest="buffer",
        type=float,
        default=20,
        help="A percentage value to add as a buffer for the spine's thickness (default: 20 percent)",
    )

    args = parser.parse_args()
    args.func(args)


def handle_impose(args: argparse.Namespace):
    validate_input_file(args.input_path)
    args.output_dir.mkdir(exist_ok=True)

    output_options = OutputOptions(args.output_dir, args.split_sides)
    draw_options = DrawOptions(args.fold_marks, args.hole_count, args.right_to_left)
    signature_options = SignatureOptions(args.signature_size, args.aggregate_signatures)

    impose(args.input_path, output_options, draw_options, signature_options)


def handle_pad(args: argparse.Namespace):
    validate_input_file(args.input_path)

    if args.output_path is None and not args.skip_confirmation:
        print(f"This will overwrite the input file: {args.input_path}")
        answer = input("Do you want to continue? [y/N] ")
        if answer.lower() not in ["y", "yes"]:
            return

    if args.output_path is None:
        pad(args.input_path, args.needed_padding, args.pad_start, args.input_path)
    else:
        pad(args.input_path, args.needed_padding, args.pad_start, args.output_path)


def handle_calculate_cover_size(args: argparse.Namespace):
    validate_input_file(args.input_path)
    calculate_cover_size(args.input_path, buffer=args.buffer)


def validate_input_file(input_path: Path):
    if not input_path.exists():
        print(f"[!] Error: Input file does not exist: {input_path}", file=sys.stderr)
        sys.exit(1)

    try:
        PdfReader(input_path)
        PdfWriter(input_path)
    except Exception:
        print(f"[!] Error: Input file must be a valid PDF: {input_path}", file=sys.stderr) 
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
