"""Remove exterior white columns from a PNG, PDF and SVG figure set."""
from pathlib import Path
import re

from PIL import Image, ImageChops
from pypdf import PdfWriter, Transformation
from pypdf.generic import RectangleObject


def trim_figure_edges(stem: Path) -> dict:
    """Crop horizontally without resampling the PNG or rewriting SVG artwork."""
    png = stem.with_suffix('.png')
    with Image.open(png) as source:
        white = Image.new('RGBA', source.size, 'white')
        rendered = Image.alpha_composite(white, source.convert('RGBA')).convert('RGB')
        content = ImageChops.difference(rendered, white.convert('RGB')).getbbox()
        if content is None:
            raise ValueError(f'Figure has no visible content: {png}')

        # Keep a 0.3 mm buffer for anti-aliasing and backend font differences.
        dpi = source.info.get('dpi', (600, 600))
        buffer = max(2, round(dpi[0] * 0.3 / 25.4))
        width, height = source.size
        left = max(0, content[0] - buffer)
        right = min(width, content[2] + buffer)
        cropped = source.crop((left, 0, right, height))

    result = {'removed_left_px': left, 'removed_right_px': width - right,
              'width_px': right - left, 'height_px': height}
    if (left, right) == (0, width):
        return result

    x0, x1 = left / width, right / width
    svg = stem.with_suffix('.svg')
    svg_source = svg.read_text(encoding='utf-8')
    tag = re.search(r'<svg\b[^>]*>', svg_source)[0]
    viewbox = re.search(r'\bviewBox="([^"]+)"', tag)[1]
    svg_x, svg_y, svg_width, svg_height = map(float, viewbox.split())
    svg_length = re.search(r'\bwidth="([\d.]+)([a-z]*)"', tag)
    length, unit = svg_length.groups()
    svg_tag = tag.replace(viewbox, f'{svg_x + x0 * svg_width:.9g} {svg_y:.9g} '
                                   f'{(x1 - x0) * svg_width:.9g} {svg_height:.9g}', 1)
    svg_tag = svg_tag.replace(svg_length[0], f'width="{float(length) * (x1 - x0):.9g}{unit}"', 1)

    pdf = stem.with_suffix('.pdf')
    writer = PdfWriter(clone_from=pdf)
    (page,) = writer.pages
    box = page.mediabox
    crop_left = float(box.left) + x0 * float(box.width)
    page.add_transformation(Transformation().translate(tx=-crop_left))
    cropped_box = (0, box.bottom, (x1 - x0) * float(box.width), box.top)
    page.mediabox = RectangleObject(cropped_box)
    page.cropbox = RectangleObject(cropped_box)

    cropped.save(png, dpi=dpi)
    writer.write(pdf)
    svg.write_text(svg_source.replace(tag, svg_tag, 1), encoding='utf-8', newline='\n')
    return result
