"""Rimuove lo sfondo dalle foto senza ridurre la qualità.

I pixel originali non vengono ricalcolati: il modello produce solo la maschera,
che diventa il canale alpha. Risoluzione, profilo colore ed EXIF restano quelli
della foto, e il risultato è salvato senza perdita (PNG, oppure WebP lossless).

Installazione:
    python -m pip install "rembg[cpu]" pillow
    (facoltativo, per le foto .heic dell'iPhone: python -m pip install pillow-heif)

Uso:
    python rimuovi_sfondo.py foto.jpg
    python rimuovi_sfondo.py cartella_foto -o cartella_uscita

Al primo avvio il modello scelto viene scaricato in ~/.u2net; poi tutto gira in
locale e le foto non escono dal computer.
"""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageCms, ImageOps

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
    ESTENSIONI_HEIF = {".heic", ".heif"}
except ImportError:
    ESTENSIONI_HEIF = set()

ESTENSIONI = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"} | ESTENSIONI_HEIF

# Foto molto grandi (oltre ~89 MP) sono legittime: alza il limite di Pillow.
Image.MAX_IMAGE_PIXELS = 500_000_000


def prepara(foto: Image.Image) -> tuple[Image.Image, dict]:
    """Raddrizza la foto e la porta in un modo colore che accetta la trasparenza."""
    foto = ImageOps.exif_transpose(foto)
    icc = foto.info.get("icc_profile")
    exif = foto.getexif().tobytes()

    if foto.mode == "CMYK":
        # PNG e WebP non supportano CMYK: unico caso in cui i colori vanno convertiti.
        if icc:
            srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
            foto = ImageCms.profileToProfile(
                foto, ImageCms.ImageCmsProfile(io.BytesIO(icc)), srgb, outputMode="RGB"
            )
            icc = srgb.tobytes()
        else:
            foto = foto.convert("RGB")

    if foto.mode in ("1", "L", "LA"):
        # Resta in scala di grigi, così il profilo colore rimane valido.
        foto = foto.convert("LA")
    elif foto.mode.startswith(("I", "F")):
        raise ValueError(f"immagini a 16/32 bit non supportate (modo {foto.mode})")
    else:
        foto = foto.convert("RGBA")

    metadati = {}
    if icc:
        metadati["icc_profile"] = icc
    if exif:
        metadati["exif"] = exif
    return foto, metadati


def applica_maschera(foto: Image.Image, maschera: Image.Image) -> Image.Image:
    """Usa la maschera come alpha, rispettando la trasparenza già presente."""
    risultato = foto.copy()
    risultato.putalpha(ImageChops.multiply(foto.getchannel("A"), maschera.convert("L")))
    return risultato


def elabora(origine: Path, destinazione: Path, sessione) -> None:
    from rembg import remove

    with Image.open(origine) as aperta:
        foto, metadati = prepara(aperta)

    maschera = remove(foto.convert("RGB"), session=sessione, only_mask=True)
    risultato = applica_maschera(foto, maschera)

    if destinazione.suffix == ".webp":
        # exact=True conserva i colori anche sotto i pixel trasparenti.
        metadati.update(lossless=True, quality=100, exact=True)
    risultato.save(destinazione, **metadati)


def trova_foto(percorso: Path) -> list[Path]:
    if percorso.is_file():
        return [percorso]
    if percorso.is_dir():
        return sorted(
            p
            for p in percorso.iterdir()
            if p.is_file()
            and p.suffix.lower() in ESTENSIONI
            and not p.stem.endswith("_senza_sfondo")
        )
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description="Rimuove lo sfondo dalle foto.")
    parser.add_argument("ingresso", type=Path, help="una foto o una cartella di foto")
    parser.add_argument("-o", "--uscita", type=Path, help="cartella di destinazione")
    parser.add_argument("-f", "--formato", choices=("png", "webp"), default="png")
    parser.add_argument(
        "-m",
        "--modello",
        default="birefnet-general",
        help="modello rembg: birefnet-general (preciso, default), "
        "birefnet-portrait (persone), isnet-general-use (più leggero e veloce)",
    )
    parser.add_argument("--sovrascrivi", action="store_true", help="rifà i file già presenti")
    args = parser.parse_args()

    foto = trova_foto(args.ingresso)
    if not foto:
        print(f"Nessuna foto trovata in: {args.ingresso}", file=sys.stderr)
        return 1

    try:
        from rembg import new_session
    except ImportError:
        print('Manca rembg. Installalo con: python -m pip install "rembg[cpu]"', file=sys.stderr)
        return 1

    if args.uscita:
        args.uscita.mkdir(parents=True, exist_ok=True)

    sessione = new_session(args.modello)
    usati: set[Path] = set()
    errori = 0

    for i, origine in enumerate(foto, 1):
        cartella = args.uscita or origine.parent
        destinazione = cartella / f"{origine.stem}_senza_sfondo.{args.formato}"
        if destinazione in usati:  # es. foto.jpg e foto.png nella stessa cartella
            estensione = origine.suffix.lstrip(".").lower()
            destinazione = cartella / f"{origine.stem}_{estensione}_senza_sfondo.{args.formato}"
        usati.add(destinazione)

        if destinazione.exists() and not args.sovrascrivi:
            print(f"[{i}/{len(foto)}] salto {origine.name}: {destinazione.name} esiste già")
            continue
        try:
            elabora(origine, destinazione, sessione)
            print(f"[{i}/{len(foto)}] {origine.name} -> {destinazione}")
        except Exception as errore:  # una foto rotta non deve fermare le altre
            errori += 1
            print(f"[{i}/{len(foto)}] ERRORE {origine.name}: {errore}", file=sys.stderr)

    return 1 if errori else 0


if __name__ == "__main__":
    sys.exit(main())
