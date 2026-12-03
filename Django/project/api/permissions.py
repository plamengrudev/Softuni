from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsOwnerOrStaffForChanges(BasePermission):
    message = "You can modify only your own content."

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True

        owner = getattr(obj, "owner", None)

        if owner is None:
            owner = getattr(obj, "author", None)

        return (
            request.user.is_authenticated
            and (
                owner == request.user
                or request.user.is_staff
            )
        )


class CanReviewReports(BasePermission):
    message = "Moderator permission is required."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False

        return (
            request.user.is_staff
            or request.user.has_perm("community.change_report")
        )


class IsReporterOrModerator(BasePermission):
    message = "You cannot access another member's report."

    def has_object_permission(self, request, view, obj):
        return (
            request.user.is_authenticated
            and (
                obj.reporter == request.user
                or request.user.is_staff
                or request.user.has_perm("community.change_report")
            )
        )