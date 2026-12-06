import logging

from django.db import transaction
from django.utils import timezone
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet

from catalog.models import Category, Tag
from community.models import Comment, Report
from memes.models import Meme
from memes.tasks import generate_meme_thumbnail
from showcases.models import Showcase

from .permissions import (
    CanReviewReports,
    IsOwnerOrStaffForChanges,
    IsReporterOrModerator
)
from .serializers import (
    CategorySerializer,
    CollectionSerializer,
    CommentSerializer,
    MemeSerializer,
    ReportReviewSerializer,
    ReportSerializer,
    TagSerializer
)

logger = logging.getLogger(__name__)


class CategoryViewSet(ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class TagViewSet(ReadOnlyModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer


class MemeViewSet(ModelViewSet):
    serializer_class = MemeSerializer
    permission_classes = [
        IsAuthenticatedOrReadOnly,
        IsOwnerOrStaffForChanges
    ]

    def get_queryset(self):
        return Meme.objects.select_related(
            "owner",
            "category"
        ).prefetch_related("tags")

    def perform_create(self, serializer):
        meme = serializer.save(owner=self.request.user)
        transaction.on_commit(
            lambda: generate_meme_thumbnail.delay(meme.pk)
        )

    def perform_update(self, serializer):
        image_changed = "image" in serializer.validated_data
        old_image_storage = serializer.instance.image.storage
        old_image_name = serializer.instance.image.name
        meme = serializer.save()

        if not image_changed:
            return

        if old_image_name and old_image_name != meme.image.name:
            try:
                old_image_storage.delete(old_image_name)
            except OSError:
                logger.exception(
                    "Could not delete replaced meme image %r",
                    old_image_name
                )

        if meme.thumbnail:
            meme.thumbnail.delete(save=False)

        meme.thumbnail = ""
        meme.processing_status = Meme.ProcessingStatus.PENDING
        meme.processing_error = ""
        meme.save(update_fields=[
            "thumbnail",
            "processing_status",
            "processing_error"
        ])
        transaction.on_commit(
            lambda: generate_meme_thumbnail.delay(meme.pk)
        )


class CollectionViewSet(ModelViewSet):
    serializer_class = CollectionSerializer
    permission_classes = [
        IsAuthenticatedOrReadOnly,
        IsOwnerOrStaffForChanges
    ]

    def get_queryset(self):
        return Showcase.objects.select_related(
            "owner"
        ).prefetch_related("memes")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class CommentViewSet(ModelViewSet):
    serializer_class = CommentSerializer
    permission_classes = [
        IsAuthenticatedOrReadOnly,
        IsOwnerOrStaffForChanges
    ]

    def get_queryset(self):
        return Comment.objects.select_related(
            "meme",
            "author"
        )

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class ReportViewSet(ModelViewSet):
    def get_permissions(self):
        if self.action in ["list", "update", "partial_update", "destroy"]:
            return [CanReviewReports()]
        if self.action == "retrieve":
            return [
                IsAuthenticatedOrReadOnly(),
                IsReporterOrModerator()
            ]
        return [IsAuthenticatedOrReadOnly()]

    def get_serializer_class(self):
        if self.action in ["update", "partial_update"]:
            return ReportReviewSerializer
        return ReportSerializer

    def get_queryset(self):
        queryset = Report.objects.select_related(
            "meme",
            "reporter",
            "reviewed_by"
        )

        if (
            self.request.user.is_authenticated
            and self.request.user.has_perm("community.change_report")
        ):
            return queryset

        return queryset.filter(reporter=self.request.user)

    def perform_create(self, serializer):
        serializer.save(reporter=self.request.user)

    def perform_update(self, serializer):
        status = serializer.validated_data.get(
            "status",
            serializer.instance.status
        )

        if status == Report.Status.OPEN:
            serializer.save(reviewed_by=None, reviewed_at=None)
            return

        serializer.save(
            reviewed_by=self.request.user,
            reviewed_at=timezone.now()
        )
