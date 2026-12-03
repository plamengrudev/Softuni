from django.test import TestCase

# Create your tests here.
from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import Category
from community.models import Comment, Report
from memes.models import Meme
from showcases.models import Showcase

User = get_user_model()


class ApiAccessTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="api-owner",
            password="A-strong-password-2026"
        )
        self.other_user = User.objects.create_user(
            username="api-other",
            password="A-strong-password-2026"
        )
        self.category = Category.objects.create(name="API testing")
        self.meme = Meme.objects.create(
            title="Public API meme",
            image="memes/api.png",
            category=self.category,
            owner=self.owner
        )

    def test_anonymous_user_can_list_memes(self):
        response = self.client.get("/api/v1/memes/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_anonymous_user_cannot_create_meme(self):
        response = self.client.post(
            "/api/v1/memes/",
            {
                "title": "Unauthorized API meme",
                "category": self.category.pk
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_owner_is_assigned_from_authenticated_user(self):
        self.client.force_authenticate(self.owner)
        buffer = BytesIO()
        Image.new("RGB", (10, 10), "green").save(buffer, format="PNG")
        image = SimpleUploadedFile(
            "valid.png",
            buffer.getvalue(),
            content_type="image/png"
        )

        response = self.client.post(
            "/api/v1/memes/",
            {
                "title": "Created through API",
                "image": image,
                "category": self.category.pk
            },
            format="multipart"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data
        )
        self.assertEqual(
            Meme.objects.get(pk=response.data["id"]).owner,
            self.owner
        )

    def test_non_owner_cannot_update_meme(self):
        self.client.force_authenticate(self.other_user)

        response = self.client.patch(
            f"/api/v1/memes/{self.meme.pk}/",
            {"title": "Forged API update"},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

        self.meme.refresh_from_db()
        self.assertEqual(self.meme.title, "Public API meme")

    def test_owner_can_delete_meme(self):
        self.client.force_authenticate(self.owner)

        response = self.client.delete(
            f"/api/v1/memes/{self.meme.pk}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT
        )
        self.assertFalse(
            Meme.objects.filter(pk=self.meme.pk).exists()
        )


class ApiCollectionAndCommentTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="api-content-owner",
            password="A-strong-password-2026"
        )
        self.other_user = User.objects.create_user(
            username="api-content-other",
            password="A-strong-password-2026"
        )
        self.category = Category.objects.create(name="API content")
        self.meme = Meme.objects.create(
            title="API content meme",
            image="memes/api-content.png",
            category=self.category,
            owner=self.owner
        )
        self.collection = Showcase.objects.create(
            title="API collection",
            owner=self.owner
        )
        self.comment = Comment.objects.create(
            meme=self.meme,
            author=self.owner,
            body="API comment"
        )

    def test_non_owner_cannot_update_collection(self):
        self.client.force_authenticate(self.other_user)

        response = self.client.patch(
            f"/api/v1/collections/{self.collection.pk}/",
            {"title": "Forged collection title"},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_comment_author_is_assigned_from_request(self):
        self.client.force_authenticate(self.other_user)

        response = self.client.post(
            "/api/v1/comments/",
            {
                "meme": self.meme.pk,
                "body": "A comment created through the API."
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )
        self.assertEqual(
            Comment.objects.get(pk=response.data["id"]).author,
            self.other_user
        )

    def test_non_author_cannot_delete_comment(self):
        self.client.force_authenticate(self.other_user)

        response = self.client.delete(
            f"/api/v1/comments/{self.comment.pk}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )
        self.assertTrue(
            Comment.objects.filter(pk=self.comment.pk).exists()
        )


class ApiReportTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="api-report-owner",
            password="A-strong-password-2026"
        )
        self.member = User.objects.create_user(
            username="api-report-member",
            password="A-strong-password-2026"
        )
        self.moderator = User.objects.create_user(
            username="api-report-moderator",
            password="A-strong-password-2026"
        )
        self.moderator.groups.add(
            Group.objects.get(name="Moderator")
        )

        self.category = Category.objects.create(name="API reports")
        self.meme = Meme.objects.create(
            title="API reported meme",
            image="memes/api-report.png",
            category=self.category,
            owner=self.owner
        )

    def test_member_can_create_report(self):
        self.client.force_authenticate(self.member)

        response = self.client.post(
            "/api/v1/reports/",
            {
                "meme": self.meme.pk,
                "reason": "This is a valid API report reason."
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )
        self.assertEqual(
            Report.objects.get(pk=response.data["id"]).reporter,
            self.member
        )

    def test_member_cannot_list_reports(self):
        self.client.force_authenticate(self.member)

        response = self.client.get("/api/v1/reports/")

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_moderator_can_list_reports(self):
        Report.objects.create(
            meme=self.meme,
            reporter=self.member,
            reason="A report awaiting review."
        )
        self.client.force_authenticate(self.moderator)

        response = self.client.get("/api/v1/reports/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)