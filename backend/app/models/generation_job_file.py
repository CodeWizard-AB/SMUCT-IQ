# Import UUID helpers for file record identifiers.
from uuid import UUID, uuid4

# Import SQLModel fields and table support.
from sqlmodel import Field, SQLModel


# Store the ImageKit asset metadata associated with a generation request.
class GenerationJobFile(SQLModel, table=True):
    __tablename__ = "generation_job_files"

    # Identify this database record.
    id: UUID = Field(default_factory=uuid4, primary_key=True)

    # Link this asset to the generation request that used it.
    generation_job_id: UUID = Field(
        foreign_key="generation_jobs.id",
        index=True,
        ondelete="CASCADE",
    )

    # Keep ImageKit's identifier so assets can be managed later.
    imagekit_file_id: str = Field(unique=True, max_length=100)

    # Expose the public URL so the frontend can preview or download the file.
    url: str = Field(max_length=2048)

    # Preserve the uploaded name and content type for the frontend.
    filename: str = Field(max_length=255)
    mime_type: str = Field(max_length=100)

    # Store the original upload size in bytes.
    size_bytes: int = Field(ge=0)
