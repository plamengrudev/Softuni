from django.contrib import admin

from .models import Meme


@admin.register(Meme)
class MemeAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "owner",
        "category",
        "rating",
        "processing_status",
        "created_at"
    )
    list_filter = (
        "processing_status",
        "category",
        "created_at"
    )
    search_fields = (
        "title",
        "owner__username",
        "owner__display_name"
    )
    readonly_fields = (
        "rating",
        "thumbnail",
        "processing_status",
        "processing_error",
        "created_at"
    )
    autocomplete_fields = (
        "owner",
        "category",
        "tags"
    )