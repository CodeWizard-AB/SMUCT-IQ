# Import an in-memory upload stream for tests.
from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

# Import FastAPI's upload object and pytest monkeypatch fixture support.
from fastapi import UploadFile

# Import the generation file processor being tested.
from backend.app.services import generation_files


# Test multiple documents and images are uploaded and passed to generation.
def test_process_multiple_generation_files(monkeypatch):
    class FakeFiles:
        def __init__(self):
            self.uploaded = []

        def upload(self, **kwargs):
            self.uploaded.append(kwargs)
            index = len(self.uploaded)
            return SimpleNamespace(
                file_id=f"imagekit-{index}",
                url=f"https://ik.imagekit.io/test/{index}.txt",
            )

    fake_files = FakeFiles()

    class FakeImageKit:
        def __init__(self, **kwargs):
            self.files = fake_files

    monkeypatch.setattr(generation_files, "ImageKit", FakeImageKit)
    monkeypatch.setattr(generation_files.settings, "IMAGEKIT_PRIVATE_KEY", "private")
    monkeypatch.setattr(generation_files.settings, "IMAGEKIT_PUBLIC_KEY", "public")
    monkeypatch.setattr(
        generation_files.settings,
        "IMAGEKIT_URL_ENDPOINT",
        "https://ik.imagekit.io/test",
    )

    uploads = [
        UploadFile(filename="lecture-one.txt", file=BytesIO(b"First lecture notes")),
        UploadFile(filename="lecture-two.txt", file=BytesIO(b"Second lecture notes")),
        UploadFile(
            filename="diagram.png",
            file=BytesIO(b"\x89PNG\r\n\x1a\nimage data"),
        ),
    ]
    processed = generation_files.process_generation_files(uploads, uuid4())

    assert "First lecture notes" in processed.source_text
    assert "Second lecture notes" in processed.source_text
    assert [item.filename for item in processed.uploaded_files] == [
        "lecture-one.txt",
        "lecture-two.txt",
        "diagram.png",
    ]
    assert [item.url for item in processed.uploaded_files] == [
        "https://ik.imagekit.io/test/1.txt",
        "https://ik.imagekit.io/test/2.txt",
        "https://ik.imagekit.io/test/3.txt",
    ]
    assert len(processed.image_data_urls) == 1
    assert processed.image_data_urls[0].startswith("data:image/png;base64,")
    assert len(fake_files.uploaded) == 3
