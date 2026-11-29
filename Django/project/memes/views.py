import logging

from django.contrib import messages
from django.db import transaction

from django.urls import reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from community.models import Vote

from .forms import MemeForm
from .models import Meme

logger = logging.getLogger(__name__)


def remove_stored_file(storage, name):
    try:
        storage.delete(name)
    except OSError:
        logger.exception("Could not delete stored image %r", name)
    
def save_meme_form(form):
    try:
        return form.save()
    except OSError:
        form.add_error("image","The image could not be saved. Please try again")
        return None


def meme_detail(request, pk):
    meme = get_object_or_404(Meme, pk=pk)

    if request.method == "POST":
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
            return redirect("meme-detail", pk=meme.pk)

        with transaction.atomic():
            Vote.objects.update_or_create(
                meme=meme,
                voter=request.user,
                defaults={"value": value}
            )
            meme.recalculate_rating()

        messages.success(request, "Your vote was saved.")
        return redirect("meme-detail", pk=meme.pk)

    if request.user.is_authenticated:
        current_vote = Vote.objects.filter(
            meme=meme,
            voter=request.user
        ).first()
    else:
        current_vote = None

    context = {
        "meme": meme,
        "current_vote": current_vote
    }

    return render(request, "memes/meme_detail.html", context)

@login_required
def meme_create(request):
    if request.method == "POST":
        form = MemeForm(request.POST, request.FILES)

        if form.is_valid():
            form.instance.owner = request.user
            if save_meme_form(form):
                messages.success(request, "Meme created")
                return redirect("meme-slideshow")
    else:
        form = MemeForm()

    context = {
        "form": form
    }

    return render(request, "memes/meme_form.html", context)

def meme_slideshow(request):
    if request.GET.get("sort")=="top":
        memes= Meme.objects.popular()
    else:
        memes = Meme.objects.all()

    return render(request, "memes/meme_slideshow.html", {"memes": memes})

@login_required
def meme_edit(request, pk):
    meme = get_object_or_404(Meme, pk=pk)
    if meme.owner != request.user and not request.user.is_staff:
        raise PermissionDenied
    
    old_image = meme.image.name

    if request.method == "POST":
        form = MemeForm(request.POST, request.FILES, instance=meme)

        if form.is_valid():
            saved_meme= save_meme_form(form)
            
            if saved_meme:
                if old_image and old_image !=saved_meme.image.name:
                    remove_stored_file(saved_meme.image.storage, old_image)
                
                messages.success(request, "Meme updated")
                return redirect("meme-detail", pk=saved_meme.pk)
    else:
        form=MemeForm(instance=meme)
    
    return render(request,"memes/meme_edit.html",{"form":form, "meme":meme})

@login_required
def meme_delete(request, pk):
    meme = get_object_or_404(Meme, pk=pk)
    if meme.owner != request.user and not request.user.is_staff:
        raise PermissionDenied

    if request.method == "POST":
        storage, image_name = meme.image.storage, meme.image.name
        meme.delete()
        if image_name:
            remove_stored_file(storage, image_name)
        messages.success(request, "Meme deleted.")
        return redirect("meme-slideshow")
    
    return render(
        request,
        "memes/meme_confirm_delete.html",
        {"meme":meme}
    )