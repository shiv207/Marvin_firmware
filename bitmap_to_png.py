import os
import re
from PIL import Image

INPUT_FILE = "face-bitmaps.h"
OUTPUT_DIR = "face_images"
IMG_WIDTH = 128
IMG_HEIGHT = 64
SCALE = 4
PIXEL_ON = (255, 255, 255)
PIXEL_OFF = (0, 0, 0)


def parse_bitmaps(filepath):
    with open(filepath, "r") as f:
        text = f.read()

    bitmaps = {}
    pattern = re.compile(
        r"epd_bitmap_(\w+)\s*\[\s*\]\s*PROGMEM\s*=\s*\{([^}]+)\}", re.DOTALL
    )

    for match in pattern.finditer(text):
        name = match.group(1)
        raw_data = match.group(2)
        hex_values = re.findall(r"0x([0-9a-fA-F]{2})", raw_data)
        byte_list = [int(h, 16) for h in hex_values]

        if len(byte_list) != IMG_WIDTH * IMG_HEIGHT // 8:
            print(f"  [skip] {name} — got {len(byte_list)} bytes, expected 1024")
            continue

        bitmaps[name] = byte_list

    return bitmaps


def bytes_to_image(byte_list, scale=SCALE):
    img = Image.new("RGB", (IMG_WIDTH * scale, IMG_HEIGHT * scale), PIXEL_OFF)
    pixels = img.load()

    for row in range(IMG_HEIGHT):
        for col_byte in range(IMG_WIDTH // 8):
            byte = byte_list[row * 16 + col_byte]
            for bit in range(8):
                is_on = (byte >> (7 - bit)) & 1
                colour = PIXEL_ON if is_on else PIXEL_OFF
                px = col_byte * 8 + bit
                for dy in range(scale):
                    for dx in range(scale):
                        pixels[px * scale + dx, row * scale + dy] = colour

    return img


def main():
    print(f"Reading {INPUT_FILE} …")
    bitmaps = parse_bitmaps(INPUT_FILE)
    print(f"Found {len(bitmaps)} bitmaps.\n")

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    for name, byte_list in sorted(bitmaps.items()):
        img = bytes_to_image(byte_list)
        out_path = os.path.join(OUTPUT_DIR, f"{name}.png")
        img.save(out_path)
        print(f"  saved  {out_path}")

    print(f"\nDone!  {len(bitmaps)} PNGs saved to ./{OUTPUT_DIR}/")


if __name__ == "__main__":
    main()
