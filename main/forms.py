from django import forms
from .models import Booking


class BookingForm(forms.ModelForm):

    class Meta:
        model = Booking
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()
        service = cleaned_data.get("service")
        session_type = cleaned_data.get("session_type")

        required_fields = [
            "name",
            "email",
            "phone",
            "service",
            "booking_date",
        ]

        missing = [f for f in required_fields if not cleaned_data.get(f)]

        if missing:
            raise forms.ValidationError(
                "Please fill all required fields before submitting the form."
            )

        if not session_type:
            if service == "personal":
                cleaned_data["session_type"] = "One to One"
            elif service == "group":
                cleaned_data["session_type"] = "Group Session"

        return cleaned_data
    
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['name'].required = True
        self.fields['email'].required = True
        self.fields['phone'].required = True
        self.fields['service'].required = True
        self.fields['booking_date'].required = True


   