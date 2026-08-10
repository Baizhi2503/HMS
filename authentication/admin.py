from django.contrib import admin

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
    WardBed,
)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "floor", "phone_extension")
    search_fields = ("name", "floor")


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("name", "specialization", "department", "is_available")
    list_filter = ("department", "is_available")
    search_fields = ("name", "specialization")


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("patient_id", "full_name", "age", "gender", "blood_group", "phone", "created_by")
    list_filter = ("gender", "blood_group", "created_at")
    search_fields = ("patient_id", "full_name", "phone", "email")


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("patient", "doctor", "scheduled_for", "status", "created_by")
    list_filter = ("status", "scheduled_for", "doctor")
    search_fields = ("patient__full_name", "doctor__name", "symptoms")


@admin.register(LabReport)
class LabReportAdmin(admin.ModelAdmin):
    list_display = ("test_name", "patient", "status", "priority", "sample_collected_on")
    list_filter = ("status", "priority", "sample_collected_on")
    search_fields = ("test_name", "patient__full_name")


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("patient", "description", "amount", "paid_amount", "status", "due_date")
    list_filter = ("status", "due_date")
    search_fields = ("patient__full_name", "description")


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ("patient", "doctor", "medication", "dosage", "issued_on")
    list_filter = ("issued_on", "doctor")
    search_fields = ("patient__full_name", "medication")


@admin.register(WardBed)
class WardBedAdmin(admin.ModelAdmin):
    list_display = ("bed_code", "ward", "floor", "is_active", "is_occupied")
    list_filter = ("ward", "is_active")
    search_fields = ("bed_code", "ward")


@admin.register(Admission)
class AdmissionAdmin(admin.ModelAdmin):
    list_display = ("patient", "bed", "admitting_doctor", "status", "admitted_on")
    list_filter = ("status", "admitted_on", "bed__ward")
    search_fields = ("patient__full_name", "reason")


@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "sku", "quantity", "reorder_level", "needs_reorder")
    list_filter = ("category", "expiry_date")
    search_fields = ("name", "sku", "supplier")

# Register your models here.
