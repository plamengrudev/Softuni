from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet

from django.db import transaction
from django.utils import timezone
from django.db import transaction

from catalog.models import Category, Tag
from community.models import Comment, Report
from memes.models import Meme
from memes.tasks import generate_meme_thumbnail
from memes.tasks import generate_meme_thumbnail
from showcases.models import Showcase

from .permissions import (
    CanReviewReports,
    IsOwnerOrStaffForChanges
)
from .serializers import (
    CategorySerializer,
    CollectionSerializer,
    CommentSerializer,
    MemeSerializer,
    ReportSerializer,
    TagSerializer
)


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
        meme = serializer.save(owner=self.request.user)
        transaction.on_commit(
            lambda: generate_meme_thumbnail.delay(meme.pk)
        )

    def perform_update(self, serializer):
        image_changed = "image" in serializer.validated_data
        meme = serializer.save()

        if image_changed:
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
    serializer_class = ReportSerializer

    def get_permissions(self):
        if self.action in ["list", "retrieve", "update", "partial_update", "destroy"]:
            return [CanReviewReports()]
        return [IsAuthenticatedOrReadOnly()]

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
        image_changed = "image" in serializer.validated_data
        meme = serializer.save()

        if image_changed:
            meme.processing_status = Meme.ProcessingStatus.PENDING
            meme.processing_error = ""
            meme.save(update_fields=[
                "processing_status",
                "processing_error"
            ])
            transaction.on_commit(
                lambda: generate_meme_thumbnail.delay(meme.pk)
            )