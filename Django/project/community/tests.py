from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from catalog.models import Category
from memes.models import Meme

from django.contrib.auth.models import Group

from .forms import CommentForm, ReportForm
from .models import Comment, Report

User = get_user_model()


class CommentFormTests(TestCase):
    def test_comment_rejects_short_body(self):
        form = CommentForm(data={"body": "x"})

        self.assertFalse(form.is_valid())
        self.assertFormError(
            form,
            "body",
            "Comments must contain at least 2 characters."
        )

    def test_comment_strips_surrounding_whitespace(self):
        form = CommentForm(data={"body": "  Great meme  "})

        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["body"], "Great meme")


class CommentCrudTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(
            username="comment-author",
            password="A-strong-password-2026"
        )
        self.other_user = User.objects.create_user(
            username="comment-outsider",
            password="A-strong-password-2026"
        )
        self.category = Category.objects.create(name="Comment testing")
        self.meme = Meme.objects.create(
            title="Commentable meme",
            image="memes/comment-test.png",
            category=self.category,
            owner=self.author
        )
        self.comment = Comment.objects.create(
            meme=self.meme,
            author=self.author,
            body="Original comment"
        )

    def test_anonymous_user_is_redirected_from_comment_creation(self):
        url = reverse(
            "community:comment-create",
            kwargs={"meme_pk": self.meme.pk}
        )

        response = self.client.get(url)

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={url}"
        )

    def test_authenticated_user_can_create_comment(self):
        self.client.force_login(self.other_user)
        url = reverse(
            "community:comment-create",
            kwargs={"meme_pk": self.meme.pk}
        )

        response = self.client.post(
            url,
            {"body": "A useful and valid comment"}
        )

        self.assertRedirects(response, self.meme.get_absolute_url())
        self.assertTrue(
            Comment.objects.filter(
                meme=self.meme,
                author=self.other_user,
                body="A useful and valid comment"
            ).exists()
        )

    def test_author_can_edit_comment(self):
        self.client.force_login(self.author)

        response = self.client.post(
            reverse(
                "community:comment-edit",
                kwargs={"pk": self.comment.pk}
            ),
            {"body": "Updated comment"}
        )

        self.assertRedirects(response, self.meme.get_absolute_url())
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.body, "Updated comment")

    def test_non_author_cannot_edit_comment(self):
        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse(
                "community:comment-edit",
                kwargs={"pk": self.comment.pk}
            )
        )

        self.assertEqual(response.status_code, 403)

    def test_author_can_delete_comment(self):
        self.client.force_login(self.author)

        response = self.client.post(
            reverse(
                "community:comment-delete",
                kwargs={"pk": self.comment.pk}
            )
        )

        self.assertRedirects(response, self.meme.get_absolute_url())
        self.assertFalse(
            Comment.objects.filter(pk=self.comment.pk).exists()
        )

    def test_non_author_cannot_delete_comment(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse(
                "community:comment-delete",
                kwargs={"pk": self.comment.pk}
            )
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(
            Comment.objects.filter(pk=self.comment.pk).exists()
        )
class ReportFormTests(TestCase):
    def test_report_rejects_short_reason(self):
        form = ReportForm(data={"reason": "Bad"})

        self.assertFalse(form.is_valid())
        self.assertFormError(
            form,
            "reason",
            "Please provide at least 10 characters."
        )


class ReportCreationTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="reported-meme-owner",
            password="A-strong-password-2026"
        )
        self.reporter = User.objects.create_user(
            username="meme-reporter",
            password="A-strong-password-2026"
        )
        self.category = Category.objects.create(name="Reporting")
        self.meme = Meme.objects.create(
            title="Reported meme",
            image="memes/reported.png",
            category=self.category,
            owner=self.owner
        )
        self.url = reverse(
            "community:report-create",
            kwargs={"meme_pk": self.meme.pk}
        )

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={self.url}"
        )

    def test_member_can_report_meme(self):
        self.client.force_login(self.reporter)

        response = self.client.post(
            self.url,
            {"reason": "This meme contains inappropriate content."}
        )

        self.assertRedirects(response, self.meme.get_absolute_url())
        self.assertTrue(
            Report.objects.filter(
                meme=self.meme,
                reporter=self.reporter,
                status=Report.Status.OPEN
            ).exists()
        )

    def test_duplicate_report_is_rejected(self):
        Report.objects.create(
            meme=self.meme,
            reporter=self.reporter,
            reason="Initial valid report reason."
        )
        self.client.force_login(self.reporter)

        response = self.client.post(
            self.url,
            {"reason": "This is a second report reason."}
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "You have already reported this meme."
        )
        self.assertEqual(
            Report.objects.filter(
                meme=self.meme,
                reporter=self.reporter
            ).count(),
            1
        )

    def test_owner_identity_cannot_be_forged(self):
        self.client.force_login(self.reporter)

        self.client.post(
            self.url,
            {
                "reason": "A valid report submitted by the member.",
                "reporter": self.owner.pk,
                "status": Report.Status.DISMISSED
            }
        )

        report = Report.objects.get(
            meme=self.meme,
            reporter=self.reporter
        )

        self.assertEqual(report.reporter, self.reporter)
        self.assertEqual(report.status, Report.Status.OPEN)
        
class ReportModerationTests(TestCase):
    def setUp(self):
        self.member = User.objects.create_user(
            username="moderation-member",
            password="A-strong-password-2026"
        )
        self.moderator = User.objects.create_user(
            username="report-moderator",
            password="A-strong-password-2026"
        )
        moderator_group = Group.objects.get(name="Moderator")
        self.moderator.groups.add(moderator_group)

        self.owner = User.objects.create_user(
            username="moderated-meme-owner",
            password="A-strong-password-2026"
        )
        self.category = Category.objects.create(name="Moderation")
        self.meme = Meme.objects.create(
            title="Meme awaiting review",
            image="memes/moderation.png",
            category=self.category,
            owner=self.owner
        )
        self.report = Report.objects.create(
            meme=self.meme,
            reporter=self.member,
            reason="This meme needs moderator review."
        )

    def test_anonymous_user_is_redirected_from_report_list(self):
        response = self.client.get(
            reverse("community:report-list")
        )

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next="
            f"{reverse('community:report-list')}"
        )

    def test_member_cannot_open_report_list(self):
        self.client.force_login(self.member)

        response = self.client.get(
            reverse("community:report-list")
        )

        self.assertEqual(response.status_code, 403)

    def test_moderator_can_open_report_list(self):
        self.client.force_login(self.moderator)

        response = self.client.get(
            reverse("community:report-list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.report.reason)

    def test_report_list_filters_by_status(self):
        self.client.force_login(self.moderator)

        response = self.client.get(
            reverse("community:report-list"),
            {"status": Report.Status.DISMISSED}
        )

        self.assertNotContains(response, self.report.reason)

    def test_moderator_review_updates_report_metadata(self):
        self.client.force_login(self.moderator)

        response = self.client.post(
            reverse(
                "community:report-review",
                kwargs={"pk": self.report.pk}
            ),
            {"status": Report.Status.REVIEWED}
        )

        self.assertRedirects(
            response,
            reverse("community:report-list")
        )

        self.report.refresh_from_db()
        self.assertEqual(self.report.status, Report.Status.REVIEWED)
        self.assertEqual(self.report.reviewed_by, self.moderator)
        self.assertIsNotNone(self.report.reviewed_at)

    def test_member_cannot_review_report(self):
        self.client.force_login(self.member)

        response = self.client.post(
            reverse(
                "community:report-review",
                kwargs={"pk": self.report.pk}
            ),
            {"status": Report.Status.DISMISSED}
        )

        self.assertEqual(response.status_code, 403)

        self.report.refresh_from_db()
        self.assertEqual(self.report.status, Report.Status.OPEN)