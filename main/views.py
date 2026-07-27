from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings

import json
import logging

from .forms import BookingForm
from .models import Inquiry, Booking, InstrumentCategory, Instrument
from services.email_service import EmailService, send_test_email

logger = logging.getLogger(__name__)


# ======================================================
# PAGE VIEWS
# ======================================================

def home(request):
    return render(request, "main/home.html")


def about(request):
    return render(request, "main/about.html")


def services(request):
    return render(request, "main/services.html")


def products(request):
    categories = InstrumentCategory.objects.prefetch_related(
        "subcategories__instruments__images"
    ).all()

    instruments = Instrument.objects.all()

    return render(request, "main/products_page.html", {
        "categories": categories,
        "instruments": instruments,
    })


def smiles(request):
    return render(request, "main/smiles.html")


def success(request):
    return render(request, "main/success.html")


# ======================================================
# BOOKING (HTML FORM)
# ======================================================

def booking(request):
    if request.method == "POST":
        form = BookingForm(request.POST)

        if form.is_valid():
            booking_obj = form.save()
            logger.info("Booking created. booking_id=%s", booking_obj.pk)

            # Async dual-email via Resend — never blocks the booking response.
            EmailService.send_booking_emails_async(booking_obj)

            messages.success(request, "Booking submitted successfully.")
            return redirect("main:success")

    else:
        form = BookingForm()

    # Render the page for GET requests and re-render with errors when a POST
    # submission fails validation. Without this, the view falls off the end
    # and returns None, which causes Django to raise a 500 ValueError on every
    # GET to /booking/ (the URL is also listed in sitemap.xml, so search
    # engine crawlers were hitting the same crash).
    return render(request, "main/booking.html", {"form": form})


# ======================================================
# BOOKING API (AJAX / FETCH)
# ======================================================

@csrf_exempt
def api_booking(request):

    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)

    try:
        data = (
            json.loads(request.body)
            if request.content_type == "application/json"
            else request.POST.dict()
        )

        form = BookingForm(data)

        if not form.is_valid():
            logger.warning("Booking validation failed")
            return JsonResponse({
                "status": "error",
                "errors": form.errors
            }, status=400)

        booking_obj = form.save()
        logger.info("Booking created. booking_id=%s", booking_obj.pk)

        # Async dual-email via Resend — never blocks the booking response.
        EmailService.send_booking_emails_async(booking_obj)

        return JsonResponse({
            "status": "success",
            "message": "Booking submitted successfully."
        })

    except Exception:
        logger.exception("API booking error")
        return JsonResponse({
            "status": "error",
            "message": "Server error"
        }, status=500)


def test_email(request):
    """HTTP smoke test for Resend (admin mailbox)."""
    recipient = settings.ADMIN_EMAIL or "healing@singingbowlandgonghouse.com"
    ok = send_test_email(recipient)
    if ok:
        return HttpResponse("Email sent successfully via Resend")
    return HttpResponse("Error: Resend test email failed (see server logs)", status=500)
