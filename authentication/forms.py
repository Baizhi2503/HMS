from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import (
    Admission,
    Appointment,
    Department,
    Doctor,
    InventoryItem,
    Invoice,
    LabReport,
    Patient,
    Prescription,
    UserProfile,
)


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=False)

    class Meta:
        model = User
        fields = ["username", "email"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": "form-control"})


class BootstrapFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.update({"class": "form-check-input"})
            elif isinstance(widget, forms.Select):
                widget.attrs.update({"class": "form-select"})
            else:
                widget.attrs.update({"class": "form-control"})


class AdminStaffOnboardingForm(BootstrapFormMixin, forms.Form):
    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput, initial="password123")
    full_name = forms.CharField(max_length=200)
    email = forms.EmailField(required=False)
    phone = forms.CharField(max_length=20, required=False)

    role = forms.ChoiceField(choices=UserProfile.ROLE_CHOICES)
    department = forms.ModelChoiceField(queryset=Department.objects.all(), required=False)
    specialization = forms.CharField(max_length=100, required=False)

    can_manage_appointments = forms.BooleanField(required=False, initial=True)
    can_manage_patients = forms.BooleanField(required=False, initial=True)
    can_manage_prescriptions = forms.BooleanField(required=False)
    can_manage_lab = forms.BooleanField(required=False)
    can_manage_billing = forms.BooleanField(required=False)
    can_manage_inventory = forms.BooleanField(required=False)


class PatientForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Patient
        fields = [
            "full_name",
            "age",
            "gender",
            "blood_group",
            "phone",
            "email",
            "address",
            "emergency_contact",
            "allergies",
            "diagnosis",
        ]
        widgets = {
            "address": forms.Textarea(attrs={"rows": 3}),
        }


class AppointmentForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ["patient", "doctor", "scheduled_for", "symptoms", "status", "notes"]
        widgets = {
            "scheduled_for": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["patient"].queryset = Patient.objects.all()

        if user and hasattr(user, "userprofile") and user.userprofile.role == "Doctor":
            doctor_profile = getattr(user, "doctor_profile", None)
            if doctor_profile:
                self.fields["doctor"].queryset = Doctor.objects.filter(pk=doctor_profile.pk)
                self.fields["doctor"].initial = doctor_profile
        else:
            self.fields["doctor"].queryset = Doctor.objects.all()


class LabReportForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = LabReport
        fields = ["patient", "test_name", "sample_collected_on", "result_summary", "status", "priority"]
        widgets = {
            "sample_collected_on": forms.DateInput(attrs={"type": "date"}),
            "result_summary": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["patient"].queryset = Patient.objects.all()


class InvoiceForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Invoice
        fields = ["patient", "description", "amount", "paid_amount", "due_date", "status"]
        widgets = {
            "due_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["patient"].queryset = Patient.objects.all()


class DepartmentForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Department
        fields = ["name", "floor", "phone_extension"]


class DoctorForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Doctor
        fields = ["name", "specialization", "department", "email", "phone", "is_available"]


class PrescriptionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Prescription
        fields = ["patient", "doctor", "medication", "dosage", "frequency", "duration", "instructions", "issued_on"]
        widgets = {
            "issued_on": forms.DateInput(attrs={"type": "date"}),
            "instructions": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["patient"].queryset = Patient.objects.all()

        if user and hasattr(user, "userprofile") and user.userprofile.role == "Doctor":
            doctor_profile = getattr(user, "doctor_profile", None)
            if doctor_profile:
                self.fields["doctor"].queryset = Doctor.objects.filter(pk=doctor_profile.pk)
                self.fields["doctor"].initial = doctor_profile
        else:
            self.fields["doctor"].queryset = Doctor.objects.all()


class AdmissionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Admission
        fields = ["patient", "bed", "admitting_doctor", "reason", "admitted_on", "discharge_on", "status", "care_notes"]
        widgets = {
            "admitted_on": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "discharge_on": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "care_notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["patient"].queryset = Patient.objects.all()

        if user and hasattr(user, "userprofile") and user.userprofile.role == "Doctor":
            doctor_profile = getattr(user, "doctor_profile", None)
            if doctor_profile:
                self.fields["admitting_doctor"].queryset = Doctor.objects.filter(pk=doctor_profile.pk)
                self.fields["admitting_doctor"].initial = doctor_profile
        else:
            self.fields["admitting_doctor"].queryset = Doctor.objects.all()


class InventoryItemForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = InventoryItem
        fields = ["name", "category", "sku", "quantity", "reorder_level", "supplier", "expiry_date"]
        widgets = {
            "expiry_date": forms.DateInput(attrs={"type": "date"}),
        }