from rest_framework import serializers

from catalog.models import Category, Tag
from community.models import Comment, Report
from memes.models import Meme
from showcases.models import Showcase


class PublicUserSerializer(serializers.Serializer):
    username = serializers.CharField(read_only=True)
    display_name = serializers.CharField(read_only=True)


class CategorySerializer(serializers.ModelSerializer):
    meme_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ["id", "name", "meme_count"]

    def get_meme_count(self, obj):
        return obj.meme_count()


class TagSerializer(serializers.ModelSerializer):
    meme_count = serializers.SerializerMethodField()

    class Meta:
        model = Tag
        fields = ["id", "name", "meme_count"]

    def get_meme_count(self, obj):
        return obj.meme_count()


class MemeSerializer(serializers.ModelSerializer):
    owner = PublicUserSerializer(read_only=True)
    category_name = serializers.CharField(
        source="category.name",
        read_only=True
    )
    tag_names = serializers.SlugRelatedField(
        source="tags",
        many=True,
        read_only=True,
        slug_field="name"
    )

    class Meta:
        model = Meme
        fields = [
            "id",
            "title",
            "image",
            "thumbnail",
            "owner",
            "category",
            "category_name",
            "tags",
            "tag_names",
            "rating",
            "processing_status",
            "created_at"
        ]
        read_only_fields = [
            "thumbnail",
            "processing_status",
            "rating",
            "created_at"
        ]

    def validate_title(self, value):
        title = value.strip()

        if len(title) < 3:
            raise serializers.ValidationError(
                "Title must be at least 3 characters long."
            )

        duplicates = Meme.objects.filter(
            title__iexact=title
        )

        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)

        if duplicates.exists():
            raise serializers.ValidationError(
                "A meme with this title already exists."
            )

        return title

    def validate_image(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError(
                "Image must be smaller than 5 MB."
            )
        return value

    def validate_tags(self, value):
        if len(value) > 5:
            raise serializers.ValidationError(
                "A meme can have at most 5 tags."
            )
        return value


class CollectionSerializer(serializers.ModelSerializer):
    owner = PublicUserSerializer(read_only=True)
    meme_count = serializers.SerializerMethodField()

    class Meta:
        model = Showcase
        fields = [
            "id",
            "title",
            "description",
            "owner",
            "memes",
            "meme_count",
            "created_at"
        ]
        read_only_fields = ["created_at"]

    def get_meme_count(self, obj):
        return obj.meme_count()


class CommentSerializer(serializers.ModelSerializer):
    author = PublicUserSerializer(read_only=True)

    class Meta:
        model = Comment
        fields = [
            "id",
            "meme",
            "author",
            "body",
            "created_at",
            "updated_at"
        ]
        read_only_fields = ["created_at", "updated_at"]

    def validate_body(self, value):
        body = value.strip()

        if len(body) < 2:
            raise serializers.ValidationError(
                "Comments must contain at least 2 characters."
            )

        return body


class ReportSerializer(serializers.ModelSerializer):
    reporter = PublicUserSerializer(read_only=True)
    reviewed_by = PublicUserSerializer(read_only=True)

    class Meta:
        model = Report
        fields = [
            "id",
            "meme",
            "reporter",
            "reason",
            "status",
            "reviewed_by",
            "reviewed_at",
            "created_at"
        ]
        read_only_fields = [
            "status",
            "reviewed_by",
            "reviewed_at",
            "created_at"
        ]

    def validate_reason(self, value):
        reason = value.strip()

        if len(reason) < 10:
            raise serializers.ValidationError(
                "Please provide at least 10 characters."
            )

        return reason

    def validate(self, attrs):
        request = self.context.get("request")
        meme = attrs.get("meme")

        if (
            self.instance is None
            and request
            and request.user.is_authenticated
            and meme
            and Report.objects.filter(
                meme=meme,
                reporter=request.user
            ).exists()
        ):
            raise serializers.ValidationError(
                "You have already reported this meme."
            )

        return attrs


class ReportReviewSerializer(ReportSerializer):
    class Meta(ReportSerializer.Meta):
        read_only_fields = [
            "id",
            "meme",
            "reporter",
            "reason",
            "reviewed_by",
            "reviewed_at",
            "created_at"
        ]
