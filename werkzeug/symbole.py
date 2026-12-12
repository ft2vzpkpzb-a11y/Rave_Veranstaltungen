"""Alle App-Symbole aus einer 1024-px-Vorlage neu erzeugen (braucht Pillow).

    python3 werkzeug/symbole.py assets/vorlage-1024.jpg assets

Die Vorlage hat einen schwarzen Grund; die Android-Fassung („maskable“) setzt das
Motiv auf 80 % und füllt den Rand schwarz, damit Androids Kreismaske nichts abschneidet.
Die PNGs werden auf 128 Farben reduziert – beim Planeten-Motiv ohne sichtbaren Unterschied,
aber gut halb so groß.
"""

import sys
from pathlib import Path

from PIL import Image

quelle, ziel = Path(sys.argv[1]), Path(sys.argv[2])
bild = Image.open(quelle).convert("RGB")
if bild.size != (1024, 1024):
    sys.exit(f"Vorlage muss 1024 × 1024 px haben, ist {bild.size[0]} × {bild.size[1]}")


def speichern(im: Image.Image, name: str) -> None:
    im.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(ziel / name, optimize=True)


for name, groesse in (("icon-512.png", 512), ("icon-192.png", 192), ("apple-touch-icon.png", 180), ("kopf-symbol.png", 112)):
    speichern(bild.resize((groesse, groesse), Image.LANCZOS), name)
bild.resize((32, 32), Image.LANCZOS).save(ziel / "favicon-32.png", optimize=True)
bild.resize((48, 48), Image.LANCZOS).save(ziel / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])

gross = 512
maske = Image.new("RGB", (gross, gross), (0, 0, 0))
motiv = bild.resize((int(gross * 0.8),) * 2, Image.LANCZOS)
maske.paste(motiv, ((gross - motiv.width) // 2,) * 2)
speichern(maske, "icon-maskable-512.png")
print("Symbole geschrieben nach", ziel)
