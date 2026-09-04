from django.test import TestCase
from django.urls import reverse

from .models import Booking


class BookingViewTests(TestCase):
    """Regression tests for the public booking view."""

    def test_booking_get_returns_200(self):
        """GET /booking/ must render the form and not 500.

        Previously the view fell off the end of the function for GET requests
        and returned None, which Django converts into a 500 ValueError. The
        URL is also listed in sitemap.xml, so search engine crawlers were
        hitting the same crash.
        """
        response = self.client.get(reverse("main:booking"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "main/booking.html")
        self.assertIn("form", response.context)

    def test_booking_post_invalid_returns_200(self):
        """POST with an invalid (empty) payload must re-render the form, not 500."""
        response = self.client.post(reverse("main:booking"), data={})
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "main/booking.html")

    def test_booking_post_without_session_type_derives_personal_session(self):
        """Standalone /booking/ submissions should not fail when session_type is omitted."""
        response = self.client.post(
            reverse("main:booking"),
            data={
                "name": "Audit User",
                "email": "audit@example.com",
                "phone": "1234567890",
                "service": "personal",
                "booking_date": "2030-01-01",
            },
        )

        self.assertRedirects(response, reverse("main:success"))
        booking = Booking.objects.get(email="audit@example.com")
        self.assertEqual(booking.service, "personal")
        self.assertEqual(booking.session_type, "One to One")

    def test_api_booking_without_session_type_derives_group_session(self):
        """Public booking API should still save a group booking without session_type."""
        response = self.client.post(
            reverse("main:api_booking"),
            data={
                "name": "Group User",
                "email": "group@example.com",
                "phone": "1234567890",
                "service": "group",
                "booking_date": "2030-01-02",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(
            response.content,
            {"status": "success", "message": "Booking submitted successfully."},
        )
        booking = Booking.objects.get(email="group@example.com")
        self.assertEqual(booking.service, "group")
        self.assertEqual(booking.session_type, "Group Session")
