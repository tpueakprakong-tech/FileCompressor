"""Generates icon.ico (and icon.png) for FileCompressor — a blue 'compress' badge."""
from PIL import Image, ImageDraw

S = 256
cx = S // 2

# --- vertical gradient background ---
top_col, bot_col = (56, 130, 246), (29, 64, 175)  # blue-500 -> blue-800
grad = Image.new("RGB", (S, S))
gd = ImageDraw.Draw(grad)
for y in range(S):
    t = y / (S - 1)
    gd.line(
        [(0, y), (S, y)],
        fill=(
            int(top_col[0] * (1 - t) + bot_col[0] * t),
            int(top_col[1] * (1 - t) + bot_col[1] * t),
            int(top_col[2] * (1 - t) + bot_col[2] * t),
        ),
    )

# --- rounded-square mask ---
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([10, 10, S - 10, S - 10], radius=52, fill=255)

icon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
icon.paste(grad, (0, 0), mask)

# --- white "compress" arrows squeezing toward a center bar ---
d = ImageDraw.Draw(icon)
white = (255, 255, 255, 255)

d.rounded_rectangle([66, 121, 190, 137], radius=7, fill=white)          # center plane
# top arrow (pointing down)
d.rounded_rectangle([cx - 14, 52, cx + 14, 100], radius=8, fill=white)  # stem
d.polygon([(cx - 38, 98), (cx + 38, 98), (cx, 120)], fill=white)        # head
# bottom arrow (pointing up)
d.rounded_rectangle([cx - 14, 160, cx + 14, 208], radius=8, fill=white) # stem
d.polygon([(cx - 38, 162), (cx + 38, 162), (cx, 140)], fill=white)      # head

icon.save("icon.png")
icon.save("icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                             (64, 64), (128, 128), (256, 256)])
print("wrote icon.ico and icon.png")
