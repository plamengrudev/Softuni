from django.db import migrations


def create_groups(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")

    member_group, _ = Group.objects.get_or_create(name="Member")
    moderator_group, _ = Group.objects.get_or_create(name="Moderator")

    member_codenames = [
        ("memes", "add_meme"),
        ("memes", "change_meme"),
        ("memes", "delete_meme"),
        ("showcases", "add_showcase"),
        ("showcases", "change_showcase"),
        ("showcases", "delete_showcase"),
        ("community", "add_comment"),
        ("community", "change_comment"),
        ("community", "delete_comment"),
        ("community", "add_vote"),
        ("community", "change_vote"),
        ("community", "add_report")
    ]

    moderator_codenames = member_codenames + [
        ("catalog", "add_category"),
        ("catalog", "change_category"),
        ("catalog", "delete_category"),
        ("catalog", "add_tag"),
        ("catalog", "change_tag"),
        ("catalog", "delete_tag"),
        ("community", "view_report"),
        ("community", "change_report"),
        ("community", "delete_report"),
        ("community", "delete_vote"),
        ("memes", "view_meme")
    ]

    def get_permissions(codename_pairs):
        ContentType = apps.get_model("contenttypes", "ContentType")
        permissions = []

        for app_label, codename in codename_pairs:
            model_name = codename.split("_", 1)[1]
            action = codename.split("_", 1)[0]
            content_type, _ = ContentType.objects.get_or_create(
                app_label=app_label,
                model=model_name
            )

            permission, _ = Permission.objects.get_or_create(
                content_type=content_type,
                codename=codename,
                defaults={
                    "name": f"Can {action} {model_name}"
                }
            )
            permissions.append(permission)

        return permissions

    member_group.permissions.set(get_permissions(member_codenames))
    moderator_group.permissions.set(get_permissions(moderator_codenames))


def delete_groups(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(
        name__in=["Member", "Moderator"]
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("catalog", "0004_category_unique_lower_category_name_and_more"),
        ("community", "0002_add_vote_value_constraint"),
        ("memes", "0007_meme_owner"),
        ("showcases", "0004_showcase_owner")
    ]

    operations = [
        migrations.RunPython(create_groups, delete_groups)
    ]