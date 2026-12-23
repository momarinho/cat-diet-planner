import asyncio
import base64
import binascii
import contextlib
import os
import shutil
import tempfile
from dataclasses import dataclass

MAX_IMAGE_BYTES = 5 * 1024 * 1024


class OcrError(RuntimeError):
    """Error raised when label image OCR fails or is unavailable."""

    def __init__(self, code: str, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class OcrResult:
    text: str
    engine: str


def decode_label_image_base64(raw_input: str) -> tuple[bytes, str]:
    """Decode base64 or data URL string and validate supported image magic bytes."""
    payload = raw_input.strip()
    if "," in payload and payload.startswith("data:"):
        payload = payload.split(",", 1)[1]

    try:
        image_bytes = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise OcrError("INVALID_IMAGE_BASE64", "Invalid base64 image payload.") from exc

    if not image_bytes:
        raise OcrError("EMPTY_IMAGE", "Uploaded image is empty.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise OcrError(
            "IMAGE_TOO_LARGE",
            "Image exceeds the 5 MB limit.",
            status_code=413,
        )

    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return image_bytes, ".png"
    if image_bytes.startswith(b"\xff\xd8\xff"):
        return image_bytes, ".jpg"
    if image_bytes.startswith(b"RIFF") and image_bytes[8:12] == b"WEBP":
        return image_bytes, ".webp"

    raise OcrError(
        "UNSUPPORTED_IMAGE_FORMAT",
        "Only PNG, JPEG, and WebP label images are supported.",
    )


async def _pick_tesseract_lang(tesseract_bin: str) -> str:
    proc = await asyncio.create_subprocess_exec(
        tesseract_bin,
        "--list-langs",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, _ = await proc.communicate()
    langs = {line.strip() for line in stdout.decode("utf-8", errors="ignore").splitlines()}
    if "por" in langs and "eng" in langs:
        return "por+eng"
    if "por" in langs:
        return "por"
    return "eng"


async def run_tesseract_ocr(raw_image_base64: str) -> OcrResult:
    """Run local Tesseract OCR on a validated base64 image and return extracted text."""
    # Validate client payload before checking optional OCR binary availability.
    image_bytes, suffix = decode_label_image_base64(raw_image_base64)
    tesseract_bin = shutil.which("tesseract")
    if not tesseract_bin:
        raise OcrError(
            "OCR_ENGINE_UNAVAILABLE",
            "Tesseract is not installed on this server; paste label text instead.",
            status_code=503,
        )

    lang = await _pick_tesseract_lang(tesseract_bin)

    fd, tmp_path = tempfile.mkstemp(prefix="catdiet_label_", suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(image_bytes)

        proc = await asyncio.create_subprocess_exec(
            tesseract_bin,
            tmp_path,
            "stdout",
            "-l",
            lang,
            "--psm",
            "6",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15.0)
        except TimeoutError as exc:
            proc.kill()
            raise OcrError(
                "OCR_TIMEOUT",
                "OCR timed out; try a clearer/smaller image or paste the label text.",
                status_code=504,
            ) from exc

        if proc.returncode != 0:
            err_msg = stderr.decode("utf-8", errors="ignore").strip()[:200]
            raise OcrError("OCR_FAILED", f"Tesseract failed: {err_msg}", status_code=422)

        text = stdout.decode("utf-8", errors="ignore").strip()
        return OcrResult(text=text, engine=f"tesseract:{lang}")
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp_path)
