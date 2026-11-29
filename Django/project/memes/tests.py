from django.test import TestCase
from catalog.models import Category
from django.contrib.auth import get_user_model

from community.models import Vote

from .models import Meme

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