# Import base64 for sending image content to Gemini.
import base64
from io import BytesIO
from pathlib import Path
from typing import NamedTuple
from uuid import UUID
from zipfile import BadZipFile

# Import supported document readers.
from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from fastapi import UploadFile
from imagekitio import ImageKit, ImageKitError
from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, PdfReadError

# Import ImageKit configuration and upload metadata schemas.
from backend.app.core.config import settings
from backend.app.schemas.generation import GenerationJobFileCreate

# Set per-file, total-request, and file-count upload limits.
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_TOTAL_BYTES = 25 * 1024 * 1024
MAX_FILE_COUNT = 10

# Map accepted file extensions to their trusted MIME types.
SUPPORTED_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


# Distinguish configuration and provider failures for clear API responses.
class ImageKitConfigurationError(RuntimeError):
    pass


class ImageKitUploadError(RuntimeError):
    pass


# Hold processed source text, image data, and uploaded asset metadata.
class ProcessedGenerationFiles(NamedTuple):
    source_text: str
    image_data_urls: list[str]
    uploaded_files: list[GenerationJobFileCreate]


# Create an ImageKit client only when upload credentials are configured.
def _imagekit_client() -> ImageKit:
    if not settings.IMAGEKIT_PRIVATE_KEY:
        raise ImageKitConfigurationError("IMAGEKIT_PRIVATE_KEY is not configured.")
    if not settings.IMAGEKIT_PUBLIC_KEY:
        raise ImageKitConfigurationError("IMAGEKIT_PUBLIC_KEY is not configured.")
    if not settings.IMAGEKIT_URL_ENDPOINT:
        raise ImageKitConfigurationError("IMAGEKIT_URL_ENDPOINT is not configured.")
    return ImageKit(private_key=settings.IMAGEKIT_PRIVATE_KEY)


# Check file signatures so extension-only validation cannot disguise file types.
def _validate_signature(extension: str, content: bytes) -> None:
    valid = {
        ".pdf": content.startswith(b"%PDF-"),
        ".docx": content.startswith(b"PK"),
        ".txt": True,
        ".png": content.startswith(b"\x89PNG\r\n\x1a\n"),
        ".jpg": content.startswith(b"\xff\xd8\xff"),
        ".jpeg": content.startswith(b"\xff\xd8\xff"),
        ".webp": len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP",
    }
    if not valid.get(extension, False):
        raise ValueError(f"{extension} file signature does not match the file content.")


# Extract readable text from a supported document.
def _extract_text(extension: str, content: bytes) -> str:
    if extension == ".txt":
        try:
            return content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("TXT files must use UTF-8 encoding.") from error
    if extension == ".pdf":
        try:
            reader = PdfReader(BytesIO(content))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except (PdfReadError, FileNotDecryptedError) as error:
            raise ValueError("The PDF could not be read or is password protected.") from error
    if extension == ".docx":
        try:
            document = Document(BytesIO(content))
            return "\n".join(paragraph.text for paragraph in document.paragraphs)
        except (PackageNotFoundError, BadZipFile) as error:
            raise ValueError("The DOCX file is invalid or unreadable.") from error
    return ""


# Upload multiple files to ImageKit and prepare them as AI source material.
def process_generation_files(
    files: list[UploadFile],
    teacher_id: UUID,
) -> ProcessedGenerationFiles:
    if not files:
        raise ValueError("At least one file is required.")
    if len(files) > MAX_FILE_COUNT:
        raise ValueError(f"No more than {MAX_FILE_COUNT} files may be uploaded.")

    client = _imagekit_client()
    total_bytes = 0
    source_parts: list[str] = []
    image_data_urls: list[str] = []
    uploaded_files: list[GenerationJobFileCreate] = []
    uploaded_imagekit_ids: list[str] = []

    try:
        for upload in files:
            supplied_filename = (upload.filename or "upload").replace("\\", "/")
            filename = supplied_filename.rsplit("/", 1)[-1].replace("\r", "").replace("\n", "")
            if not filename or filename in {".", ".."}:
                raise ValueError("Every uploaded file must have a valid filename.")
            extension = Path(filename).suffix.lower()
            mime_type = SUPPORTED_MIME_TYPES.get(extension)
            if mime_type is None:
                raise ValueError(
                    "Supported file types are PDF, DOCX, TXT, PNG, JPG, JPEG, and WEBP."
                )

            content = upload.file.read(MAX_FILE_BYTES + 1)
            if len(content) > MAX_FILE_BYTES:
                raise ValueError(f"{filename} exceeds the 10 MB per-file limit.")
            if not content:
                raise ValueError(f"{filename} is empty.")
            total_bytes += len(content)
            if total_bytes > MAX_TOTAL_BYTES:
                raise ValueError("Combined uploads must not exceed 25 MB.")

            _validate_signature(extension, content)

            if mime_type.startswith("image/"):
                image_data_urls.append(
                    f"data:{mime_type};base64,{base64.b64encode(content).decode('ascii')}"
                )
            else:
                extracted_text = _extract_text(extension, content)
                if not extracted_text.strip():
                    raise ValueError(f"No readable text was found in {filename}.")
                source_parts.append(f"--- File: {filename} ---\n{extracted_text}")

            try:
                response = client.files.upload(
                    file=content,
                    file_name=filename,
                    folder=f"/smuct-iq/generation/{teacher_id}",
                    is_private_file=False,
                    use_unique_file_name=True,
                    public_key=settings.IMAGEKIT_PUBLIC_KEY,
                )
            except ImageKitError as error:
                raise ImageKitUploadError("ImageKit rejected the file upload.") from error
            if not response.file_id or not response.url:
                raise ImageKitUploadError(
                    f"ImageKit did not return an ID and URL for {filename}."
                )
            uploaded_imagekit_ids.append(response.file_id)
            uploaded_files.append(
                GenerationJobFileCreate(
                    imagekit_file_id=response.file_id,
                    url=response.url,
                    filename=filename,
                    mime_type=mime_type,
                    size_bytes=len(content),
                )
            )
    except Exception:
        for file_id in uploaded_imagekit_ids:
            try:
                client.files.delete(file_id)
            except ImageKitError as cleanup_error:
                raise ImageKitUploadError(
                    "Upload failed and an already-uploaded ImageKit file could not be removed."
                ) from cleanup_error
        raise

    return ProcessedGenerationFiles(
        source_text="\n\n".join(source_parts),
        image_data_urls=image_data_urls,
        uploaded_files=uploaded_files,
    )
