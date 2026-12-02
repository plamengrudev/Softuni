from django.urls import reverse
from django.views.generic import TemplateView

from catalog.models import Category, Tag
from memes.models import Meme
from showcases.models import Showcase


def find_matches(query, limit=None):
    results = []
    searches = (
        (Meme.objects.filter(title__icontains=query).order_by("title"), "Meme", "match-meme", "meme-detail"),
        (Category.objects.filter(name__icontains=query).order_by("name"), "Category", "match-category", "category-detail"),
        (Showcase.objects.filter(title__icontains=query).order_by("title"), "Collection", "match-collection", "collection-detail"),
        (Tag.objects.filter(name__icontains=query).order_by("name"), "Tag", "match-tag", "tag-detail"),
    )

    for queryset, match_type, match_class, route_name in searches:
        if limit is not None:
            queryset = queryset[:limit]

        for item in queryset:
            results.append({
                "title": item.title if isinstance(item, (Meme, Showcase)) else item.name,
                "match_type": match_type,
                "match_class": match_class,
                "url": reverse(route_name, args=[item.pk]),
            })

    return results


class SearchSuggestionsView(TemplateView):
    template_name = "search/_suggestions.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        query = self.request.GET.get("q", "").strip()[:100]
        context["query"] = query
        context["results"] = (
            find_matches(query, limit=4)
            if len(query) >= 2
            else []
        )
        return context


class SearchResultsView(TemplateView):
    template_name = "search/results.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        query = self.request.GET.get("q", "").strip()[:100]
        context["query"] = query
        context["results"] = find_matches(query) if query else []
        return context
