from django.contrib import admin

from .models import Comment, Report, Vote


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = (
        "meme",
        "author",
        "created_at",
        "updated_at"
    )
    list_filter = ("created_at",)
    search_fields = (
        "body",
        "author__username",
        "meme__title"
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = (
        "meme",
        "voter",
        "value",
        "updated_at"
    )
    list_filter = (
        "value",
        "updated_at"
    )
    search_fields = (
        "meme__title",
        "voter__username"
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = (
        "meme",
        "reporter",
        "status",
        "created_at",
        "reviewed_by",
        "reviewed_at"
    )
    list_filter = (
        "status",
        "created_at",
        "reviewed_at"
    )
    search_fields = (
        "meme__title",
        "reporter__username",
        "reason"
    )
    readonly_fields = (
        "reporter",
        "meme",
        "reason",
        "created_at"
    )