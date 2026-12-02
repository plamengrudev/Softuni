from django.urls import path

from . import views


urlpatterns = [
    path('memes/slideshow/', views.MemeSlideshowView.as_view(), name="meme-slideshow"),
    path("memes/create/", views.MemeCreateView.as_view(), name="meme-create"),
    path('memes/<int:pk>/edit/', views.MemeUpdateView.as_view(),name="meme-edit"),
    path('memes/<int:pk>/delete/', views.MemeDeleteView.as_view(),name="meme-delete"),
    path('memes/<int:pk>/', views.MemeDetailView.as_view(), name="meme-detail"),
]