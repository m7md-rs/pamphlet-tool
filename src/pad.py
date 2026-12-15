from pypdf import PdfReader, PdfWriter
from pathlib import Path


def pad(input_path: Path, count: int, pad_start: bool, output_path: Path):
    reader = PdfReader(input_path)
    writer = PdfWriter(reader)

    dimensions = reader.pages[0 if pad_start else -1].mediabox
    width, height = float(dimensions.width), float(dimensions.height)
    for _ in range(count):
        if pad_start:
            writer.insert_blank_page(width=width, height=height)
        else:
            writer.add_blank_page(width=width, height=height)

    writer.write(output_path)
    print(f"[*] Padded file with {count} blank pages at {'start' if pad_start else 'end'}: {output_path}")
