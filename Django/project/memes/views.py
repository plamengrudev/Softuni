import logging

from django.contrib import messages
from django.db import transaction

from django.urls import reverse
from django.shortcuts import redirect
from django.contrib.messages.views import SuccessMessageMixin
from django.views.generic import CreateView, DeleteView, DetailView, UpdateView, ListView

from community.models import Vote
from django.urls import reverse_lazy

from .forms import MemeForm
from .models import Meme
from .mixins import AuthenticatedCreateMixin, OwnerRequiredMixin
from .tasks import generate_meme_thumbnail

logger = logging.getLogger(__name__)


def remove_stored_file(storage, name):
    try:
        storage.delete(name)
    except OSError:
        logger.exception("Could not delete stored image %r", name)
    
class MemeCreateView(AuthenticatedCreateMixin, CreateView):
    model = Meme
    form_class = MemeForm
    template_name = "memes/meme_form.html"
    success_url = reverse_lazy("meme-slideshow")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        transaction.on_commit(
            lambda: generate_meme_thumbnail.delay(form.instance.pk)
        )
        messages.success(self.request, "Meme created")
        return response


class MemeUpdateView(
    OwnerRequiredMixin,
    SuccessMessageMixin,
    UpdateView
):
    model = Meme
    form_class = MemeForm
    template_name = "memes/meme_edit.html"
    context_object_name = "meme"
    success_message = "Meme updated"

    def form_valid(self, form):
        old_image = self.get_object().image
        image_changed = "image" in form.changed_data

        try:
            response = super().form_valid(form)
        except OSError:
            form.add_error(
                "image",
                "The image could not be saved. Please try again"
            )
            return self.form_invalid(form)

        if old_image.name and old_image.name != self.object.image.name:
            remove_stored_file(old_image.storage, old_image.name)

        if image_changed:
            if self.object.thumbnail:
                self.object.thumbnail.delete(save=False)

            self.object.thumbnail = ""
            self.object.processing_status = Meme.ProcessingStatus.PENDING
            self.object.processing_error = ""
            self.object.save(update_fields=[
                "thumbnail",
                "processing_status",
                "processing_error"
            ])
            transaction.on_commit(
                lambda: generate_meme_thumbnail.delay(self.object.pk)
            )

        return response


class MemeDeleteView(
    OwnerRequiredMixin,
    SuccessMessageMixin,
    DeleteView
):
    model = Meme
    template_name = "memes/meme_confirm_delete.html"
    context_object_name = "meme"
    success_url = reverse_lazy("meme-slideshow")
    success_message = "Meme deleted."

    def form_valid(self, form):
        storage = self.object.image.storage
        image_name = self.object.image.name
        thumbnail_storage = self.object.thumbnail.storage
        thumbnail_name = self.object.thumbnail.name
        response = super().form_valid(form)

        if image_name:
            remove_stored_file(storage, image_name)

        if thumbnail_name:
            remove_stored_file(thumbnail_storage, thumbnail_name)

        return response


class MemeDetailView(DetailView):
    model = Meme
    template_name = "memes/meme_detail.html"
    context_object_name = "meme"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        if self.request.user.is_authenticated:
            context["current_vote"] = Vote.objects.filter(
                meme=self.object,
                voter=self.request.user
            ).first()
        else:
            context["current_vote"] = None

        return context

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        vote = request.POST.get("vote")

        if not request.user.is_authenticated:
            return redirect(
                f"{reverse('accounts:login')}?next={request.path}"
            )

        value = {
            "up": Vote.Value.UP,
            "down": Vote.Value.DOWN
        }.get(vote)

        if value is None:
            messages.error(request, "Select a valid vote.")
            return redirect("meme-detail", pk=self.object.pk)

        with transaction.atomic():
            Vote.objects.update_or_create(
                meme=self.object,
                voter=request.user,
                defaults={"value": value}
            )
            self.object.recalculate_rating()

        messages.success(request, "Your vote was saved.")
        return redirect("meme-detail", pk=self.object.pk)


class MemeSlideshowView(ListView):
    model = Meme
    template_name = "memes/meme_slideshow.html"
    context_object_name = "memes"

    def get_queryset(self):
        if self.request.GET.get("sort") == "top":
            return Meme.objects.popular()

        return Meme.objects.all()