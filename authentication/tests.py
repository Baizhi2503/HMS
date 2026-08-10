import io
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    Admission,
    Appointment,
    AuditLog,
    Department,
    Doctor,
    InventoryItem,
    Invoice,
    InvoiceItem,
    LabReport,
    Patient,
    Prescription,
    UserProfile,
    WardBed,
)


class HMSMasterTestSuite(TestCase):
    def setUp(self):
        self.client = Client()

        self.emergency_dept = Department.objects.create(name="Emergency Care", floor="Ground", phone_extension="101")
        self.cardio_dept = Department.objects.create(name="Cardiology", floor="2nd", phone_extension="210")

        self.admin_user = User.objects.create_superuser("admin_test", "admin@test.com", "password123")
        UserProfile.objects.create(
            user=self.admin_user,
            role="Admin",
            can_manage_appointments=True,
            can_manage_patients=True,
            can_manage_prescriptions=True,
            can_manage_lab=True,
            can_manage_billing=True,
            can_manage_inventory=True,
        )

        self.doc_user = User.objects.create_user("doc_test", "doc@test.com", "password123")
        UserProfile.objects.create(user=self.doc_user, role="Doctor", department=self.emergency_dept)
        self.doctor = Doctor.objects.create(user=self.doc_user, name="Aarav Mehta", specialization="Emergency", department=self.emergency_dept)

        self.staff_user = User.objects.create_user("staff_test", "staff@test.com", "password123")
        UserProfile.objects.create(user=self.staff_user, role="Staff", department=self.emergency_dept)

        self.patient_user = User.objects.create_user("patient_test", "patient@test.com", "password123")
        UserProfile.objects.create(user=self.patient_user, role="Patient")
        self.patient = Patient.objects.create(
            user=self.patient_user,
            created_by=self.admin_user,
            full_name="Riya Sharma",
            age=30,
            gender="Female",
            blood_group="O+",
            phone="9876543210",
        )

        self.patient2_user = User.objects.create_user("patient2_test", "patient2@test.com", "password123")
        UserProfile.objects.create(user=self.patient2_user, role="Patient")
        self.patient2 = Patient.objects.create(
            user=self.patient2_user,
            created_by=self.admin_user,
            full_name="Vikram Nair",
            age=40,
            gender="Male",
            blood_group="A+",
            phone="9123456789",
        )


    def test_login_logout_flow(self):
        """Verify login succeeds with correct credentials and clears on logout."""
        response = self.client.post(reverse("login"), {"username": "admin_test", "password": "password123"})
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("dashboard"))

        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"))

    def test_patient_registration(self):
        """Verify public registration creates a Patient role user profile."""
        payload = {
            "username": "new_patient",
            "password": "ComplexPass123!",
            "confirm_password": "ComplexPass123!",
            "password1": "ComplexPass123!",      
            "password2": "ComplexPass123!",      
            "email": "new@test.com",
            "full_name": "New Test Patient",     
            "phone": "9876543210",             
        }
        response = self.client.post(reverse("register"), payload)
        
        if response.status_code != 302 and 'form' in response.context:
            print("\n--- FORM VALIDATION ERRORS ---")
            print(response.context['form'].errors)
            print("------------------------------\n")

        self.assertEqual(response.status_code, 302)
        new_user = User.objects.get(username="new_patient")
        self.assertEqual(new_user.userprofile.role, "Patient")


    def test_staff_dashboard_redirection(self):
        """Verify Desk Staff gets redirected to department staff dashboard upon login."""
        self.client.login(username="staff_test", password="password123")
        response = self.client.get(reverse("dashboard"))
        self.assertRedirects(response, reverse("staff_dashboard"))

    def test_admin_settings_access_control(self):
        """Ensure non-admins are blocked from onboarding/admin settings."""
        self.client.login(username="patient_test", password="password123")
        response = self.client.get(reverse("admin_settings"))
        self.assertRedirects(response, reverse("dashboard"))

        self.client.login(username="admin_test", password="password123")
        response = self.client.get(reverse("admin_settings"))
        self.assertEqual(response.status_code, 200)


    def test_patient_data_isolation(self):
        """Ensure patients cannot access other patients' records."""
        self.client.login(username="patient_test", password="password123")
        
        response = self.client.get(reverse("patient_detail", kwargs={"pk": self.patient.pk}))
        self.assertEqual(response.status_code, 200)

        response = self.client.get(reverse("patient_detail", kwargs={"pk": self.patient2.pk}))
        self.assertRedirects(response, reverse("dashboard"))


    def test_appointment_lifecycle(self):
        """Test scheduling an appointment and status tracking."""
        self.client.login(username="admin_test", password="password123")
        appt = Appointment.objects.create(
            created_by=self.admin_user,
            patient=self.patient,
            doctor=self.doctor,
            scheduled_for=timezone.now() + timedelta(days=1),
            symptoms="Fever and Cough",
            status="Scheduled"
        )
        response = self.client.get(reverse("appointments"))
        self.assertContains(response, "Fever and Cough")
        self.assertEqual(appt.is_today, False)


    def test_prescription_pdf_generation_and_audit(self):
        """Test issuing a prescription, PDF export, and automatic audit log generation."""
        prescription = Prescription.objects.create(
            created_by=self.admin_user,
            patient=self.patient,
            doctor=self.doctor,
            medication="Paracetamol",
            dosage="500mg",
            frequency="Twice a day",
            duration="5 days",
        )

        self.client.login(username="doc_test", password="password123")
        response = self.client.get(reverse("download_prescription_pdf", kwargs={"pk": prescription.pk}))
        
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        
        audit_entry = AuditLog.objects.filter(model_affected="Prescription", object_id=str(prescription.pk)).first()
        self.assertIsNotNone(audit_entry)
        self.assertEqual(audit_entry.action, "READ")


    def test_billing_and_invoice_pdf_export(self):
        """Test invoice creation, line items calculation, and billing PDF generation."""
        invoice = Invoice.objects.create(
            created_by=self.admin_user,
            patient=self.patient,
            description="ER Consultation and Blood Test",
            amount=Decimal("1500.00"),
            paid_amount=Decimal("500.00"),
            due_date=timezone.localdate(),
            status="Part Paid"
        )
        InvoiceItem.objects.create(invoice=invoice, service_name="ER Fee", unit_price=Decimal("1000.00"), quantity=1)
        InvoiceItem.objects.create(invoice=invoice, service_name="Blood Test", unit_price=Decimal("500.00"), quantity=1)

        self.assertEqual(invoice.balance, Decimal("1000.00"))

        self.client.login(username="admin_test", password="password123")
        response = self.client.get(reverse("download_invoice_pdf", kwargs={"pk": invoice.pk}))
        
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")

        audit_entry = AuditLog.objects.filter(model_affected="Invoice", object_id=str(invoice.pk)).first()
        self.assertIsNotNone(audit_entry)


    def test_ward_bed_and_admission_status(self):
        """Test bed allocation and admission status tracking."""
        bed = WardBed.objects.create(bed_code="ER-01", ward="Emergency", floor="Ground")
        self.assertEqual(bed.is_occupied, False)

        admission = Admission.objects.create(
            created_by=self.admin_user,
            patient=self.patient,
            bed=bed,
            admitting_doctor=self.doctor,
            reason="Acute asthma attack",
            status="Admitted"
        )
        self.assertEqual(bed.is_occupied, True)


    def test_inventory_reorder_trigger(self):
        """Verify stock levels correctly flag low stock reorders."""
        item = InventoryItem.objects.create(
            created_by=self.admin_user,
            name="Syringes 5ml",
            category="Consumable",
            sku="CON-SYR-001",
            quantity=5,
            reorder_level=10
        )
        self.assertEqual(item.needs_reorder, True)