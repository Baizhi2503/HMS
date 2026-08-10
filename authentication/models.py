from decimal import Decimal

from django.contrib.auth.models import User
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Department(models.Model):
    name = models.CharField(max_length=80, unique=True)
    floor = models.CharField(max_length=40, blank=True)
    phone_extension = models.CharField(max_length=12, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class UserProfile(models.Model):
    ROLE_CHOICES = [
        ("Admin", "Admin"),
        ("Doctor", "Doctor"),
        ("LabTech", "Lab Technician"),
        ("Staff", "Desk Staff"),
        ("Patient", "Patient"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="userprofile")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="Admin")
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)

    can_manage_appointments = models.BooleanField(default=True)
    can_manage_patients = models.BooleanField(default=True)
    can_manage_prescriptions = models.BooleanField(default=False)
    can_manage_lab = models.BooleanField(default=False)
    can_manage_billing = models.BooleanField(default=False)
    can_manage_inventory = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username} - {self.role} ({self.department or 'Global'})"


class Doctor(models.Model):
    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="doctor_profile")
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    name = models.CharField(max_length=120)
    specialization = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    is_available = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"Dr. {self.name}"


class Patient(models.Model):
    BLOOD_GROUPS = [
        ("A+", "A+"),
        ("A-", "A-"),
        ("B+", "B+"),
        ("B-", "B-"),
        ("AB+", "AB+"),
        ("AB-", "AB-"),
        ("O+", "O+"),
        ("O-", "O-"),
    ]

    GENDERS = [
        ("Female", "Female"),
        ("Male", "Male"),
        ("Other", "Other"),
    ]

    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="patient_profile")
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="patients")
    patient_id = models.CharField(max_length=20, unique=True, editable=False)
    full_name = models.CharField(max_length=120)
    age = models.PositiveIntegerField()
    gender = models.CharField(max_length=20, choices=GENDERS)
    blood_group = models.CharField(max_length=4, choices=BLOOD_GROUPS)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    emergency_contact = models.CharField(max_length=120, blank=True)
    allergies = models.CharField(max_length=255, blank=True)
    diagnosis = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.patient_id:
            next_id = Patient.objects.count() + 1
            candidate = f"HMS-{next_id:05d}"
            while Patient.objects.filter(patient_id=candidate).exists():
                next_id += 1
                candidate = f"HMS-{next_id:05d}"
            self.patient_id = candidate
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("patient_detail", kwargs={"pk": self.pk})

    def __str__(self):
        return self.full_name


class Appointment(models.Model):
    STATUS_CHOICES = [
        ("Scheduled", "Scheduled"),
        ("Checked In", "Checked In"),
        ("Completed", "Completed"),
        ("Cancelled", "Cancelled"),
    ]

    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="appointments")
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="appointments")
    doctor = models.ForeignKey(Doctor, on_delete=models.SET_NULL, null=True, related_name="appointments")
    scheduled_for = models.DateTimeField()
    symptoms = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Scheduled")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["scheduled_for"]

    @property
    def is_today(self):
        return self.scheduled_for.date() == timezone.localdate()

    def __str__(self):
        return f"{self.patient} with {self.doctor}"


class LabReport(models.Model):
    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("In Review", "In Review"),
        ("Ready", "Ready"),
    ]

    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="lab_reports")
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="lab_reports")
    test_name = models.CharField(max_length=120)
    sample_collected_on = models.DateField(default=timezone.localdate)
    result_summary = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Pending")
    priority = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["status", "-created_at"]

    def __str__(self):
        return f"{self.test_name} - {self.patient}"


class Invoice(models.Model):
    STATUS_CHOICES = [
        ("Unpaid", "Unpaid"),
        ("Part Paid", "Part Paid"),
        ("Paid", "Paid"),
    ]

    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="invoices")
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="invoices")
    description = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    due_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Unpaid")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["status", "due_date"]

    @property
    def balance(self):
        return self.amount - self.paid_amount

    def __str__(self):
        return f"Invoice {self.pk} - {self.patient}"


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="items")
    service_name = models.CharField(max_length=140)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    @property
    def total_price(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f"{self.service_name} x{self.quantity}"


class Prescription(models.Model):
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="prescriptions")
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="prescriptions")
    doctor = models.ForeignKey(Doctor, on_delete=models.SET_NULL, null=True, blank=True, related_name="prescriptions")
    medication = models.CharField(max_length=140)
    dosage = models.CharField(max_length=100)
    frequency = models.CharField(max_length=100)
    duration = models.CharField(max_length=80)
    instructions = models.TextField(blank=True)
    issued_on = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ["-issued_on", "patient__full_name"]

    def __str__(self):
        return f"{self.medication} for {self.patient}"


class WardBed(models.Model):
    WARD_CHOICES = [
        ("Emergency", "Emergency"),
        ("General", "General"),
        ("ICU", "ICU"),
        ("Maternity", "Maternity"),
        ("Pediatrics", "Pediatrics"),
    ]

    bed_code = models.CharField(max_length=20, unique=True)
    ward = models.CharField(max_length=40, choices=WARD_CHOICES)
    floor = models.CharField(max_length=40)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["ward", "bed_code"]

    @property
    def is_occupied(self):
        return self.admissions.filter(status="Admitted").exists()

    def __str__(self):
        return f"{self.ward} - {self.bed_code}"


class Admission(models.Model):
    STATUS_CHOICES = [
        ("Admitted", "Admitted"),
        ("Observation", "Observation"),
        ("Discharged", "Discharged"),
    ]

    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="admissions")
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="admissions")
    bed = models.ForeignKey(WardBed, on_delete=models.SET_NULL, null=True, blank=True, related_name="admissions")
    admitting_doctor = models.ForeignKey(Doctor, on_delete=models.SET_NULL, null=True, blank=True, related_name="admissions")
    reason = models.CharField(max_length=255)
    admitted_on = models.DateTimeField(default=timezone.now)
    discharge_on = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Admitted")
    care_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["status", "-admitted_on"]

    def __str__(self):
        return f"{self.patient} - {self.status}"


class InventoryItem(models.Model):
    CATEGORY_CHOICES = [
        ("Medicine", "Medicine"),
        ("Equipment", "Equipment"),
        ("Consumable", "Consumable"),
        ("Lab Supply", "Lab Supply"),
    ]

    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="inventory_items")
    name = models.CharField(max_length=140)
    category = models.CharField(max_length=40, choices=CATEGORY_CHOICES)
    sku = models.CharField(max_length=40)
    quantity = models.PositiveIntegerField(default=0)
    reorder_level = models.PositiveIntegerField(default=10)
    supplier = models.CharField(max_length=140, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "name"]
        unique_together = ["created_by", "sku"]

    @property
    def needs_reorder(self):
        return self.quantity <= self.reorder_level

    def __str__(self):
        return self.name


class AuditLog(models.Model):
    ACTION_CHOICES = [
        ("CREATE", "Create"),
        ("UPDATE", "Update"),
        ("DELETE", "Delete"),
        ("READ", "Read Access"),
        ("LOGIN", "User Login"),
    ]

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    model_affected = models.CharField(max_length=100)
    object_id = models.CharField(max_length=50, blank=True, null=True)
    details = models.TextField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M')}] {self.user} - {self.action} - {self.model_affected}"