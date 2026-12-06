from rest_framework.routers import DefaultRouter

from .views import (
    CategoryViewSet,
    CollectionViewSet,
    CommentViewSet,
    MemeViewSet,
    ReportViewSet,
    TagViewSet
)

router = DefaultRouter()
router.register("memes", MemeViewSet, basename="meme")
router.register("categories", CategoryViewSet, basename="api-category")
router.register("tags", TagViewSet, basename="api-tag")
router.register("collections", CollectionViewSet, basename="api-collection")
router.register("comments", CommentViewSet, basename="comment")
router.register("reports", ReportViewSet, basename="report")

urlpatterns = router.urls