from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum

from django.urls import reverse
from django.conf import settings

class MemeQuerySet(models.QuerySet):
    def popular(self):
        return self.order_by("-rating", "-created_at", "-pk")

class Meme(models.Model):
    class ProcessingStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    title = models.CharField(max_length=80)
    
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memes"
    )

    image = models.ImageField(
        upload_to="memes/",
    )
    
    thumbnail = models.ImageField(
        upload_to="memes/thumbnails/",
        blank=True
    )
    processing_status = models.CharField(
        max_length=20,
        choices=ProcessingStatus.choices,
        default=ProcessingStatus.PENDING
    )
    processing_error = models.TextField(blank=True)

    category = models.ForeignKey(
        "catalog.Category",
        on_delete=models.PROTECT,
        related_name="memes",
    )

    tags = models.ManyToManyField(
        "catalog.Tag",
        blank=True,
        related_name="memes",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    rating = models.IntegerField(default=0)
    objects = MemeQuerySet.as_manager()
    class Meta:
        ordering = ["-created_at", "-pk"]

    def clean(self):
        errors = {}
        if self.title and len(self.title.strip()) < 3:
            errors["title"] = "Title must be at least 3 characters long."
        if errors:
            raise ValidationError(errors)
        
    def get_absolute_url(self):
        return reverse("meme-detail", kwargs={"pk": self.pk})
    
    def recalculate_rating(self):
        self.rating = (
            self.votes.aggregate(total=Sum("value"))["total"] or 0
        )

        self.save(update_fields=["rating"])
        return self.rating

    def __str__(self):
        return self.title


    