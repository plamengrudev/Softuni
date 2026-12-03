from django.contrib import admin

from .models import Showcase


@admin.register(Showcase)
class ShowcaseAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "owner",
        "meme_count",
        "created_at"
    )
    search_fields = (
        "title",
        "owner__username",
        "description"
    )
    readonly_fields = ("created_at",)
    filter_horizontal = ("memes",)