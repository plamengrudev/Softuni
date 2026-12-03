from io import BytesIO
from pathlib import Path

from celery import shared_task
from django.core.files.base import ContentFile
from PIL import Image, ImageOps

from .models import Meme


@shared_task(
    bind=True,
    autoretry_for=(OSError,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3}
)
def generate_meme_thumbnail(self, meme_id):
    try:
        meme = Meme.objects.get(pk=meme_id)
    except Meme.DoesNotExist:
        return {
            "status": "skipped",
            "reason": "meme_deleted"
        }

    meme.processing_status=Meme.ProcessingStatus.PROCESSING
    meme.processing_error = ""
    meme.save(update_fields=[
        "processing_status",
        "processing_error"
    ])

    try:
        with meme.image.open("rb") as source:
            with Image.open(source) as image:
                image = ImageOps.exif_transpose(image)
                image.thumbnail((640, 640))
                image = image.convert("RGB")

                output = BytesIO()
                image.save(output, format="JPEG", quality=82)
                output.seek(0)

                thumbnail_name = (
                    f"{Path(meme.image.name).stem}-thumbnail.jpg"
                )

                if meme.thumbnail:
                    meme.thumbnail.delete(save=False)

                meme.thumbnail.save(
                    thumbnail_name,
                    ContentFile(output.read()),
                    save=False
                )
                meme.processing_status = Meme.ProcessingStatus.READY
                meme.save(update_fields=[
                    "thumbnail",
                    "processing_status"
                ])

    except Exception as exc:
        meme.processing_status = Meme.ProcessingStatus.FAILED
        meme.processing_error= str(exc)
        meme.save(update_fields=[
            "processing_status",
            "processing_error"
        ])
        raise

    return {
        "status": "ready",
        "meme_id": meme.pk,
        "thumbnail": meme.thumbnail.name
    }