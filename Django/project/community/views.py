from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin

from django.shortcuts import get_object_or_404
from django.views.generic import CreateView, DeleteView, UpdateView, ListView
from django.urls import reverse_lazy
from django.utils import timezone

from memes.mixins import OwnerRequiredMixin, ModeratorRequiredMixin
from memes.models import Meme

from .forms import CommentForm, ReportForm
from .models import Comment, Report


class CommentCreateView(LoginRequiredMixin, CreateView):
    model = Comment
    form_class = CommentForm
    template_name = "community/comment_form.html"

    def dispatch(self, request, *args, **kwargs):
        self.meme = get_object_or_404(Meme, pk=kwargs["meme_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["meme"] = self.meme
        return context

    def form_valid(self, form):
        form.instance.meme = self.meme
        form.instance.author = self.request.user
        return super().form_valid(form)


class CommentUpdateView(
    OwnerRequiredMixin,
    UpdateView
):
    model = Comment
    form_class=CommentForm
    owner_field = "author"
    template_name= "community/comment_form.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["meme"] = self.object.meme
        return context


class CommentDeleteView(
    OwnerRequiredMixin,
    DeleteView
):
    model = Comment
    owner_field = "author"
    template_name = "community/comment_confirm_delete.html"
    success_url= reverse_lazy("home")

    def get_success_url(self):
        return self.object.meme.get_absolute_url()
    
class ReportCreateView(LoginRequiredMixin, CreateView):
    model = Report
    form_class = ReportForm
    template_name = "community/report_form.html"

    def dispatch(self, request, *args, **kwargs):
        self.meme = get_object_or_404(Meme, pk=kwargs["meme_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["meme"] = self.meme
        return context

    def form_valid(self, form):
        if Report.objects.filter(
            meme=self.meme,
            reporter=self.request.user
        ).exists():
            form.add_error(
                None,
                "You have already reported this meme."
            )
            return self.form_invalid(form)

        form.instance.meme = self.meme
        form.instance.reporter = self.request.user
        return super().form_valid(form)
    
    
class ReportListView(
    ModeratorRequiredMixin,
    ListView
):
    model = Report
    template_name = "community/report_list.html"
    context_object_name = "reports"

    def get_queryset(self):
        queryset = super().get_queryset().select_related(
            "meme",
            "reporter",
            "reviewed_by"
        )
        status = self.request.GET.get("status")

        if status in Report.Status.values:
            queryset = queryset.filter(status=status)

        return queryset


class ReportReviewView(
    ModeratorRequiredMixin,
    SuccessMessageMixin,
    UpdateView
):
    model = Report
    fields = ["status"]
    template_name = "community/report_review.html"
    success_url = reverse_lazy("community:report-list")
    success_message = "Report review was saved."

    def form_valid(self, form):
        form.instance.reviewed_by = self.request.user
        form.instance.reviewed_at = timezone.now()
        return super().form_valid(form)