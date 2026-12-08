import struct
import zlib
from pathlib import Path


def write_png(filepath: Path, width: int, height: int, pixels: list[list[tuple[int, int, int, int]]]):
    """Writes an RGBA pixel grid to a valid PNG file using only standard library modules."""
    filepath.parent.mkdir(parents=True, exist_ok=True)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    raw_rows = bytearray()
    for row in pixels:
        raw_rows.append(0)  # Filter type 0 (None)
        for r, g, b, a in row:
            raw_rows.extend((r, g, b, a))

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 6, 0, 0, 0)  # 8-bit RGBA
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw_rows), level=9))
        + chunk(b"IEND", b"")
    )
    filepath.write_bytes(png_bytes)
    print(f"[CREATED] {filepath} ({width}x{height})")


def render_jumperless_icon(size: int) -> list[list[tuple[int, int, int, int]]]:
    """Draws a dark rounded breadboard tile with glowing neon jumper traces."""
    bg = (24, 24, 30, 255)
    border = (65, 70, 85, 255)
    hole = (48, 52, 64, 255)
    transparent = (0, 0, 0, 0)

    # Neon Jumperless LED colors
    pink = (255, 45, 135, 255)
    cyan = (0, 225, 255, 255)
    green = (55, 255, 110, 255)
    yellow = (255, 215, 0, 255)

    # Build on a normalized 24x24 virtual grid and scale cleanly
    grid = [[bg for _ in range(24)] for _ in range(24)]

    # Round outer corners
    corners = {(0, 0), (0, 1), (1, 0), (23, 0), (22, 0), (23, 1),
               (0, 23), (0, 22), (1, 23), (23, 23), (22, 23), (23, 22)}
    for y in range(24):
        for x in range(24):
            if (x, y) in corners:
                grid[y][x] = transparent
            elif x in (0, 23) or y in (0, 23):
                grid[y][x] = border

    # Subtle breadboard pin grid
    for y in range(4, 21, 4):
        for x in range(4, 21, 4):
            grid[y][x] = hole

    # Trace 1 (Cyan): Top-left to middle-right
    for x in range(4, 13):
        grid[5][x] = cyan
    for y in range(5, 11):
        grid[y][12] = cyan
    for x in range(12, 20):
        grid[10][x] = cyan

    # Trace 2 (Pink/Magenta): Stylized 'J' jumper trace
    for x in range(11, 19):
        grid[4][x] = pink
    for y in range(4, 18):
        grid[y][15] = pink
    for x in range(8, 16):
        grid[17][x] = pink
    for y in range(14, 18):
        grid[y][8] = pink

    # Trace 3 (Green & Yellow): Lower signal bus
    for x in range(4, 12):
        grid[13][x] = green
    for x in range(11, 20):
        grid[19][x] = yellow

    # Scale virtual 24x24 grid to target size (24 or 64)
    pixels = []
    for y in range(size):
        vy = min(23, int(y * 24 / size))
        row = []
        for x in range(size):
            vx = min(23, int(x * 24 / size))
            row.append(grid[vy][vx])
        pixels.append(row)

    return pixels


if __name__ == "__main__":
    write_png(Path("plugins/icon_24.png"), 24, 24, render_jumperless_icon(24))
    write_png(Path("resources/icon.png"), 64, 64, render_jumperless_icon(64))
