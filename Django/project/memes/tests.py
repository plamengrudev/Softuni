from datetime import timedelta
from io import BytesIO
from unittest.mock import patch

from celery.exceptions import Retry
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from catalog.models import Category

from community.models import Vote

from .models import Meme
from .tasks import generate_meme_thumbnail, retry_incomplete_thumbnails

User = get_user_model()


class MemeVotingTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Voting test")
        self.owner = User.objects.create_user(
            username="voting-owner",
            password="A-strong-password-2026"
        )
        self.voter = User.objects.create_user(
            username="voting-member",
            password="A-strong-password-2026"
        )
        self.meme = Meme.objects.create(
            title="Voting test meme",
            image="memes/voting-test.png",
            category=self.category,
            owner=self.owner
        )

    def test_anonymous_vote_redirects_to_login(self):
        response = self.client.post(
            f"/memes/{self.meme.pk}/",
            {"vote": "up"}
        )

        self.assertRedirects(
            response,
            f"/accounts/login/?next=/memes/{self.meme.pk}/"
        )
        self.assertFalse(
            Vote.objects.filter(meme=self.meme).exists()
        )

    def test_member_can_upvote(self):
        self.client.force_login(self.voter)

        self.client.post(
            f"/memes/{self.meme.pk}/",
            {"vote": "up"}
        )

        self.meme.refresh_from_db()
        self.assertEqual(self.meme.rating, 1)
        self.assertTrue(
            Vote.objects.filter(
                meme=self.meme,
                voter=self.voter,
                value=Vote.Value.UP
            ).exists()
        )

    def test_changing_vote_updates_existing_vote(self):
        self.client.force_login(self.voter)

        self.client.post(
            f"/memes/{self.meme.pk}/",
            {"vote": "up"}
        )
        self.client.post(
            f"/memes/{self.meme.pk}/",
            {"vote": "down"}
        )

        self.meme.refresh_from_db()
        self.assertEqual(self.meme.rating, -1)
        self.assertEqual(
            Vote.objects.filter(
                meme=self.meme,
                voter=self.voter
            ).count(),
            1
        )

    def test_invalid_vote_does_not_create_record(self):
        self.client.force_login(self.voter)

        response = self.client.post(
            f"/memes/{self.meme.pk}/",
            {"vote": "invalid"}
        )

        self.assertRedirects(response, self.meme.get_absolute_url())
        self.assertFalse(
            Vote.objects.filter(meme=self.meme).exists()
        )

class MemeSlideshowTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Slideshow test")
        self.owner = User.objects.create_user(
			username="slideshow-owner",
			password="A-strong-password-2026"
		)
        

    def test_top_rating_includes_zero_and_negative_ratings(self):
        positive = Meme.objects.create(
            title="Positive meme",
            image="memes/positive.png",
            category=self.category,
            rating=2,
            owner=self.owner
        )
        zero = Meme.objects.create(
            title="Zero meme",
            image="memes/zero.png",
            category=self.category,
            rating=0,
            owner=self.owner
        )
        negative = Meme.objects.create(
            title="Negative meme",
            image="memes/negative.png",
            category=self.category,
            rating=-1,
            owner= self.owner
        )

        response = self.client.get("/memes/slideshow/?sort=top")

        self.assertEqual(
            list(response.context["memes"]),
            [positive, zero, negative],
        )
        
class MemeOwnershipTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="meme-owner",
            password="A-strong-password-2026"
        )
        self.other_user = User.objects.create_user(
            username="other-member",
            password="A-strong-password-2026"
        )
        self.category = Category.objects.create(name="Ownership test")
        self.meme = Meme.objects.create(
            title="Owner-protected meme",
            image="memes/owner-test.png",
            category=self.category,
            owner=self.owner
        )

    def test_anonymous_user_is_redirected_from_edit(self):
        response = self.client.get(f"/memes/{self.meme.pk}/edit/")

        self.assertRedirects(
            response,
            f"/accounts/login/?next=/memes/{self.meme.pk}/edit/"
        )

    def test_non_owner_cannot_edit_meme(self):
        self.client.force_login(self.other_user)

        response = self.client.get(f"/memes/{self.meme.pk}/edit/")

        self.assertEqual(response.status_code, 403)

    def test_non_owner_cannot_delete_meme(self):
        self.client.force_login(self.other_user)

        response = self.client.post(f"/memes/{self.meme.pk}/delete/")

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Meme.objects.filter(pk=self.meme.pk).exists())

    def test_owner_can_open_edit_page(self):
        self.client.force_login(self.owner)

        response = self.client.get(f"/memes/{self.meme.pk}/edit/")

        self.assertEqual(response.status_code, 200)


class MemeThumbnailTaskTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="thumbnail-owner",
            password="A-strong-password-2026"
        )
        self.category = Category.objects.create(name="Thumbnail testing")

        buffer = BytesIO()
        Image.new("RGB", (1200, 800), "blue").save(
            buffer,
            format="JPEG"
        )

        self.meme = Meme.objects.create(
            title="Thumbnail task meme",
            image=SimpleUploadedFile(
                "large-image.jpg",
                buffer.getvalue(),
                content_type="image/jpeg"
            ),
            category=self.category,
            owner=self.owner
        )

    @override_settings(
        CELERY_TASK_ALWAYS_EAGER=True,
        CELERY_TASK_EAGER_PROPAGATES=True
    )
    def test_task_generates_thumbnail_and_updates_status(self):
        result = generate_meme_thumbnail.apply(
            args=[self.meme.pk]
        ).get()

        self.meme.refresh_from_db()

        self.assertEqual(result["status"], "ready")
        self.assertEqual(
            self.meme.processing_status,
            Meme.ProcessingStatus.READY
        )
        self.assertTrue(self.meme.thumbnail)
        self.assertEqual(self.meme.processing_error, "")

        with self.meme.thumbnail.open("rb") as thumbnail_file:
            with Image.open(thumbnail_file) as thumbnail:
                self.assertLessEqual(thumbnail.width, 640)
                self.assertLessEqual(thumbnail.height, 640)

    def test_task_safely_skips_deleted_meme(self):
        result = generate_meme_thumbnail.apply(
            args=[999999]
        ).get()

        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["reason"], "meme_deleted")

    @override_settings(
        CELERY_TASK_ALWAYS_EAGER=True,
        CELERY_TASK_EAGER_PROPAGATES=True
    )
    @patch("memes.tasks.Image.open", side_effect=OSError("disk read failed"))
    def test_task_records_failure_before_retry_raises(self, image_open):
        with self.assertRaises(Retry):
            generate_meme_thumbnail.apply(
                args=[self.meme.pk],
                throw=True
            ).get()

        self.meme.refresh_from_db()
        self.assertEqual(
            self.meme.processing_status,
            Meme.ProcessingStatus.FAILED
        )
        self.assertIn("disk read failed", self.meme.processing_error)


class ThumbnailScheduleTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="schedule-owner",
            password="A-strong-password-2026"
        )
        self.category = Category.objects.create(name="Schedule testing")

    def make_meme(self, title, status):
        return Meme.objects.create(
            title=title,
            image="memes/schedule-test.jpg",
            category=self.category,
            owner=self.owner,
            processing_status=status
        )

    @patch("memes.tasks.generate_meme_thumbnail.delay")
    def test_requeues_missed_and_stuck_memes_only(self, delay):
        fresh_pending = self.make_meme(
            "Fresh pending",
            Meme.ProcessingStatus.PENDING
        )
        old_pending = self.make_meme(
            "Old pending",
            Meme.ProcessingStatus.PENDING
        )
        fresh_processing = self.make_meme(
            "Fresh processing",
            Meme.ProcessingStatus.PROCESSING
        )
        stuck = self.make_meme(
            "Stuck processing",
            Meme.ProcessingStatus.PROCESSING
        )
        ready = self.make_meme(
            "Ready",
            Meme.ProcessingStatus.READY
        )
        failed = self.make_meme(
            "Failed",
            Meme.ProcessingStatus.FAILED
        )

        Meme.objects.filter(pk=old_pending.pk).update(
            created_at=timezone.now() - timedelta(minutes=2)
        )
        Meme.objects.filter(pk=stuck.pk).update(
            created_at=timezone.now() - timedelta(minutes=20)
        )

        result = retry_incomplete_thumbnails()

        queued_ids = {call.args[0] for call in delay.call_args_list}
        self.assertEqual(queued_ids, {old_pending.pk, stuck.pk})
        self.assertEqual(result["queued"], 2)
        self.assertNotIn(fresh_pending.pk, queued_ids)
        self.assertNotIn(fresh_processing.pk, queued_ids)
        self.assertNotIn(ready.pk, queued_ids)
        self.assertNotIn(failed.pk, queued_ids)