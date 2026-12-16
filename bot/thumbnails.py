import subprocess
from pathlib import Path

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

from .config import (
    JPEG_QUALITY,
    LARGE_IMAGE_SIZE_LIMIT,
    LARGE_IMAGE_THUMB_QUALITY,
    MAX_THUMB_SIZE,
)


# ============================================================
# IMAGE SUPPORT
# ============================================================

# Enables Pillow to open HEIC/HEIF files.
register_heif_opener()

# Permit high-resolution camera images while retaining a hard safety cap.
# Pillow checks this before decoding; 250 million pixels is the maximum accepted.
Image.MAX_IMAGE_PIXELS = 250_000_000


# ============================================================
# FILE TYPE DETECTION
# ============================================================

def get_file_type(document):
    if not document:
        return None

    filename = document.file_name or ""
    extension = Path(filename).suffix.lower()
    mime_type = (document.mime_type or "").lower()

    # HEIC / HEIF images
    if extension in {".heic", ".heif"}:
        return "image"

    if mime_type in {
        "image/heic",
        "image/heif",
        "image/heic-sequence",
        "image/heif-sequence",
    }:
        return "image"

    # JPEG images
    if extension in {".jpg", ".jpeg"}:
        return "image"

    if mime_type in {"image/jpeg", "image/jpg"}:
        return "image"

    # MP4 videos
    if extension == ".mp4" or mime_type == "video/mp4":
        return "mp4"

    return None


# ============================================================
# IMAGE PREVIEW
# ============================================================

def create_image_thumbnail(original_path: Path, thumbnail_path: Path):
    """
    Create a JPEG preview without modifying the original file.

    Images larger than 17 MB get a lower-quality JPEG thumbnail.
    JPEG draft decoding is requested before full decode to reduce memory
    use for very high-resolution JPEGs when the decoder supports it.
    """

    is_large_image = original_path.stat().st_size > LARGE_IMAGE_SIZE_LIMIT
    thumbnail_quality = (
        LARGE_IMAGE_THUMB_QUALITY if is_large_image else JPEG_QUALITY
    )

    with Image.open(original_path) as image:
        # Reject exceptionally large images instead of risking excessive RAM.
        width, height = image.size
        if width * height > Image.MAX_IMAGE_PIXELS:
            raise ValueError(
                f"Image resolution too large: {width}x{height} "
                f"({width * height:,} pixels). "
                f"Maximum is {Image.MAX_IMAGE_PIXELS:,} pixels."
            )

        # JPEG decoders can often downsample during decoding. This is
        # especially useful for large camera JPGs. Other formats may ignore it.
        if is_large_image:
            image.draft("RGB", (MAX_THUMB_SIZE * 2, MAX_THUMB_SIZE * 2))

        image = ImageOps.exif_transpose(image)

        if image.mode != "RGB":
            image = image.convert("RGB")

        image.thumbnail(
            (MAX_THUMB_SIZE, MAX_THUMB_SIZE),
            Image.Resampling.LANCZOS,
        )

        image.save(
            thumbnail_path,
            format="JPEG",
            quality=thumbnail_quality,
            optimize=not is_large_image,
        )


# ============================================================
# MP4 PREVIEW
# ============================================================

def create_mp4_thumbnail(original_path: Path, thumbnail_path: Path):
    command = [
        "ffmpeg",
        "-loglevel", "error",
        "-i", str(original_path),
        "-ss", "1",
        "-frames:v", "1",
        "-vf",
        (
            "scale="
            f"w='min({MAX_THUMB_SIZE},iw)':"
            f"h='min({MAX_THUMB_SIZE},ih)':"
            "force_original_aspect_ratio=decrease"
        ),
        "-q:v", "4",
        "-y", str(thumbnail_path),
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        # Fallback for videos shorter than one second or videos
        # where seeking to one second fails.
        fallback_command = [
            "ffmpeg",
            "-loglevel", "error",
            "-i", str(original_path),
            "-frames:v", "1",
            "-vf",
            (
                "scale="
                f"w='min({MAX_THUMB_SIZE},iw)':"
                f"h='min({MAX_THUMB_SIZE},ih)':"
                "force_original_aspect_ratio=decrease"
            ),
            "-q:v", "4",
            "-y", str(thumbnail_path),
        ]

        fallback_result = subprocess.run(
            fallback_command,
            capture_output=True,
            text=True,
        )

        if fallback_result.returncode != 0:
            raise RuntimeError(
                "FFmpeg could not extract a preview frame: "
                + fallback_result.stderr
            )