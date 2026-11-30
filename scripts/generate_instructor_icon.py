"""Icono de la consola, generado de forma reproducible para Electron Builder."""
from pathlib import Path
from PIL import Image, ImageDraw

SIZE = 1024
image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
draw = ImageDraw.Draw(image)
draw.rounded_rectangle((45, 45, 979, 979), radius=230, fill="#0d202c")
draw.rounded_rectangle((78, 78, 946, 946), radius=205, outline="#315b65", width=8)
center = (512, 550)
for radius, width, start, end in [(340, 38, 218, 322), (225, 42, 216, 324)]:
    box = (center[0]-radius, center[1]-radius, center[0]+radius, center[1]+radius)
    draw.arc(box, start, end, fill="#88ead1", width=width)
draw.line((512, 542, 512, 770), fill="#88ead1", width=48)
draw.ellipse((451, 482, 573, 604), fill="#88ead1")
draw.rounded_rectangle((337, 780, 687, 820), radius=20, fill="#447c86")
target = Path(__file__).resolve().parents[1] / "instructor_app" / "assets"
target.mkdir(parents=True, exist_ok=True)
image.save(target / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
