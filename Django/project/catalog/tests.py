from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from .forms import CategoryForm
from .models import Category, Tag

User = get_user_model()


class CatalogTests(TestCase):
    def test_category_creation_and_str(self):
        category = Category.objects.create(name="Prequel Memes")
        self.assertEqual(str(category), "Prequel Memes")

    def test_category_form_rejects_short_or_reposted_names(self):
        Category.objects.create(name="Doge Lore")

        too_short = CategoryForm(data={"name":"F"})
        self.assertFalse(too_short.is_valid())

        repost_category = CategoryForm(data={"name": "doge lore"})
        self.assertFalse(repost_category.is_valid())


class CatalogAccessTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Permission Category")
        self.tag = Tag.objects.create(name="permission-tag")
        self.member = User.objects.create_user(
            username="catalog-member",
            password="A-strong-password-2026"
        )
        self.moderator = User.objects.create_user(
            username="catalog-moderator",
            password="A-strong-password-2026"
        )
        self.moderator.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="catalog",
                codename="delete_category"
            ),
            Permission.objects.get(
                content_type__app_label="catalog",
                codename="delete_tag"
            )
        )

    def test_anonymous_users_cannot_open_create_views(self):
        for url_name in ("category-create", "tag-create"):
            url = reverse(url_name)
            response = self.client.get(url)

            self.assertRedirects(
                response,
                f"{reverse('accounts:login')}?next={url}"
            )

    def test_anonymous_post_does_not_create_catalog_objects(self):
        category_response = self.client.post(
            reverse("category-create"),
            {"name": "Sneaky Category"}
        )
        tag_response = self.client.post(
            reverse("tag-create"),
            {"name": "sneaky-tag"}
        )

        self.assertEqual(category_response.status_code, 302)
        self.assertEqual(tag_response.status_code, 302)
        self.assertFalse(
            Category.objects.filter(name="Sneaky Category").exists()
        )
        self.assertFalse(Tag.objects.filter(name="sneaky-tag").exists())

    def test_create_links_are_hidden_from_anonymous_users(self):
        category_page = self.client.get(reverse("category-list"))
        tag_page = self.client.get(reverse("tag-list"))

        self.assertNotContains(category_page, reverse("category-create"))
        self.assertNotContains(tag_page, reverse("tag-create"))

    def test_signed_in_member_can_create_category_and_tag(self):
        self.client.force_login(self.member)
        category_page = self.client.get(reverse("category-list"))

        self.assertContains(category_page, reverse("category-create"))

        category_response = self.client.post(
            reverse("category-create"),
            {"name": "Fresh Category"}
        )
        tag_response = self.client.post(
            reverse("tag-create"),
            {"name": "fresh-tag"}
        )

        self.assertRedirects(category_response, reverse("category-list"))
        self.assertRedirects(tag_response, reverse("tag-list"))
        self.assertTrue(
            Category.objects.filter(name="Fresh Category").exists()
        )
        self.assertTrue(Tag.objects.filter(name="fresh-tag").exists())

    def test_anonymous_delete_redirects_to_login(self):
        for url_name, obj in (
            ("category-delete", self.category),
            ("tag-delete", self.tag)
        ):
            url = reverse(url_name, kwargs={"pk": obj.pk})
            response = self.client.get(url)

            self.assertRedirects(
                response,
                f"{reverse('accounts:login')}?next={url}"
            )

    def test_delete_links_require_delete_permission(self):
        category_url = reverse(
            "category-detail",
            kwargs={"pk": self.category.pk}
        )
        tag_url = reverse("tag-detail", kwargs={"pk": self.tag.pk})
        category_delete = reverse(
            "category-delete",
            kwargs={"pk": self.category.pk}
        )
        tag_delete = reverse("tag-delete", kwargs={"pk": self.tag.pk})

        anonymous_category = self.client.get(category_url)
        anonymous_tag = self.client.get(tag_url)
        self.assertNotContains(anonymous_category, category_delete)
        self.assertNotContains(anonymous_tag, tag_delete)

        self.client.force_login(self.member)
        member_category = self.client.get(category_url)
        member_tag = self.client.get(tag_url)
        self.assertNotContains(member_category, category_delete)
        self.assertNotContains(member_tag, tag_delete)

        self.client.force_login(self.moderator)
        moderator_category = self.client.get(category_url)
        moderator_tag = self.client.get(tag_url)
        self.assertContains(moderator_category, category_delete)
        self.assertContains(moderator_tag, tag_delete)

    def test_member_cannot_delete_category_or_tag(self):
        self.client.force_login(self.member)
        category_response = self.client.post(
            reverse("category-delete", kwargs={"pk": self.category.pk})
        )
        tag_response = self.client.post(
            reverse("tag-delete", kwargs={"pk": self.tag.pk})
        )

        self.assertEqual(category_response.status_code, 403)
        self.assertEqual(tag_response.status_code, 403)
        self.assertTrue(
            Category.objects.filter(pk=self.category.pk).exists()
        )
        self.assertTrue(Tag.objects.filter(pk=self.tag.pk).exists())

    def test_user_with_delete_permission_can_delete_empty_category_and_tag(self):
        self.client.force_login(self.moderator)
        category_response = self.client.post(
            reverse("category-delete", kwargs={"pk": self.category.pk})
        )
        tag_response = self.client.post(
            reverse("tag-delete", kwargs={"pk": self.tag.pk})
        )

        self.assertRedirects(category_response, reverse("category-list"))
        self.assertRedirects(tag_response, reverse("tag-list"))
        self.assertFalse(
            Category.objects.filter(pk=self.category.pk).exists()
        )
        self.assertFalse(Tag.objects.filter(pk=self.tag.pk).exists())