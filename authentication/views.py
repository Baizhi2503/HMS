from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import (
    AdminStaffOnboardingForm,
    AdmissionForm,
    AppointmentForm,
    DepartmentForm,
    DoctorForm,
    InventoryItemForm,
    InvoiceForm,
    LabReportForm,
    PatientForm,
    PrescriptionForm,
    RegisterForm,
)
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
    WardBed,
)
from .pdf_utils import generate_invoice_pdf, generate_prescription_pdf
from .utils import log_action


# --- PDF Export Controllers & Audit Tracking ---

@login_required
def download_prescription_pdf(request, pk):
    prescription = get_object_or_404(Prescription, pk=pk)
    
    log_action(
        user=request.user,
        action='READ',
        model_name='Prescription',
        object_id=prescription.pk,
        details=f"Exported PDF prescription for patient {prescription.patient.patient_id}",
        request=request
    )

    pdf_buffer = generate_prescription_pdf(prescription)
    
    response = HttpResponse(pdf_buffer, content_type='application/pdf')
    filename = f"Prescription_{prescription.patient.patient_id}_{prescription.pk}.pdf"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


@login_required
def download_invoice_pdf(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    
    log_action(
        user=request.user,
        action='READ',
        model_name='Invoice',
        object_id=invoice.pk,
        details=f"Exported billing PDF for Invoice #{invoice.pk} (Patient {invoice.patient.patient_id})",
        request=request
    )

    pdf_buffer = generate_invoice_pdf(invoice)
    
    response = HttpResponse(pdf_buffer, content_type='application/pdf')
    filename = f"Invoice_INV{invoice.pk:05d}_{invoice.patient.patient_id}.pdf"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


# --- Core System Controllers & Infrastructure ---

def is_admin(user):
    return user.is_authenticated and hasattr(user, "userprofile") and user.userprofile.role == "Admin"


def seed_demo_data():
    """Initializes standard hospital infrastructure and credentialed test accounts."""
    if User.objects.filter(username="admin").exists():
        return

    admin_user = User.objects.create_superuser("admin", "admin@carebridge.local", "password123")
    UserProfile.objects.create(
        user=admin_user,
        role="Admin",
        can_manage_appointments=True,
        can_manage_patients=True,
        can_manage_prescriptions=True,
        can_manage_lab=True,
        can_manage_billing=True,
        can_manage_inventory=True,
    )

    emergency, _ = Department.objects.get_or_create(name="Emergency Care", defaults={"floor": "Ground", "phone_extension": "101"})
    cardio, _ = Department.objects.get_or_create(name="Cardiology", defaults={"floor": "2nd", "phone_extension": "210"})
    pathology, _ = Department.objects.get_or_create(name="Pathology", defaults={"floor": "1st", "phone_extension": "118"})

    doc1_user = User.objects.create_user("dr_aarav", "aarav@carebridge.local", "password123")
    UserProfile.objects.create(user=doc1_user, role="Doctor", department=emergency, can_manage_appointments=True, can_manage_patients=True, can_manage_prescriptions=True)
    doc1 = Doctor.objects.create(name="Aarav Mehta", specialization="Emergency Physician", department=emergency, email="aarav@carebridge.local", user=doc1_user)

    doc2_user = User.objects.create_user("dr_naina", "naina@carebridge.local", "password123")
    UserProfile.objects.create(user=doc2_user, role="Doctor", department=cardio, can_manage_appointments=True, can_manage_patients=True, can_manage_prescriptions=True)
    doc2 = Doctor.objects.create(name="Naina Rao", specialization="Cardiologist", department=cardio, email="naina@carebridge.local", user=doc2_user)

    lab_user = User.objects.create_user("lab_kabir", "kabir@carebridge.local", "password123")
    UserProfile.objects.create(user=lab_user, role="LabTech", department=pathology, can_manage_patients=True, can_manage_lab=True)
    Doctor.objects.create(name="Kabir Sethi", specialization="Pathologist / Lab Tech", department=pathology, email="kabir@carebridge.local", user=lab_user)

    staff_er_user = User.objects.create_user("staff_er", "er_desk@carebridge.local", "password123")
    UserProfile.objects.create(user=staff_er_user, role="Staff", department=emergency, can_manage_appointments=True, can_manage_patients=True)

    staff_cardio_user = User.objects.create_user("staff_cardio", "cardio_desk@carebridge.local", "password123")
    UserProfile.objects.create(user=staff_cardio_user, role="Staff", department=cardio, can_manage_appointments=True, can_manage_patients=True)

    pat1_user = User.objects.create_user("riya_sharma", "riya@example.com", "password123")
    UserProfile.objects.create(user=pat1_user, role="Patient")
    pat1 = Patient.objects.create(
        user=pat1_user,
        created_by=admin_user,
        full_name="Riya Sharma",
        age=32,
        gender="Female",
        blood_group="B+",
        phone="9876543210",
        address="Sector 18, Noida",
        diagnosis="Seasonal asthma",
    )

    pat2_user = User.objects.create_user("vikram_nair", "vikram@example.com", "password123")
    UserProfile.objects.create(user=pat2_user, role="Patient")
    pat2 = Patient.objects.create(
        user=pat2_user,
        created_by=admin_user,
        full_name="Vikram Nair",
        age=45,
        gender="Male",
        blood_group="O+",
        phone="9988776655",
        address="Indiranagar, Bengaluru",
        diagnosis="Hypertension",
    )

    now = timezone.now()
    Appointment.objects.create(created_by=admin_user, patient=pat1, doctor=doc1, scheduled_for=now + timedelta(hours=2), symptoms="Wheezing and dry cough", status="Scheduled")
    Appointment.objects.create(created_by=admin_user, patient=pat2, doctor=doc2, scheduled_for=now + timedelta(days=1, hours=1), symptoms="Chest discomfort", status="Checked In")

    WardBed.objects.create(bed_code="ER-01", ward="Emergency", floor="Ground")
    icu_bed = WardBed.objects.create(bed_code="ICU-03", ward="ICU", floor="3rd")

    Admission.objects.create(
        created_by=admin_user,
        patient=pat2,
        bed=icu_bed,
        admitting_doctor=doc2,
        reason="Observation",
        status="Observation",
    )

    Prescription.objects.create(
        created_by=admin_user,
        patient=pat1,
        doctor=doc1,
        medication="Salbutamol inhaler",
        dosage="100 mcg",
        frequency="Two puffs when required",
        duration="7 days",
    )

    InventoryItem.objects.create(created_by=admin_user, name="Surgical Gloves", category="Consumable", sku="CON-GLV-001", quantity=120, reorder_level=50)


@never_cache
def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f"Welcome back, {user.username}.")
            return redirect("dashboard")
        messages.error(request, "Invalid username or password.")
    return render(request, "login.html")


@never_cache
@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "Logged out successfully.")
    return redirect("login")


@never_cache
def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        UserProfile.objects.create(user=user, role="Patient")
        login(request, user)
        messages.success(request, "Registration successful! Welcome to CareBridge.")
        return redirect("dashboard")
    return render(request, "register.html", {"form": form})


def public_home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "home.html")


@login_required
def dashboard(request):
    seed_demo_data()
    profile, _ = UserProfile.objects.get_or_create(user=request.user, defaults={"role": "Admin"})
    role = profile.role

    if role == "Staff":
        return redirect("staff_dashboard")

    context = {"role": role, "profile": profile}

    if role == "Doctor":
        doctor_obj = getattr(request.user, "doctor_profile", None)
        context["appointments"] = Appointment.objects.filter(doctor=doctor_obj) if doctor_obj else Appointment.objects.none()
        context["active_admissions"] = Admission.objects.filter(admitting_doctor=doctor_obj).exclude(status="Discharged") if doctor_obj else Admission.objects.none()

    elif role == "Patient":
        patient_obj = getattr(request.user, "patient_profile", None)
        context["appointments"] = Appointment.objects.filter(patient=patient_obj) if patient_obj else Appointment.objects.none()
        context["prescriptions"] = Prescription.objects.filter(patient=patient_obj) if patient_obj else Prescription.objects.none()
        context["lab_reports"] = LabReport.objects.filter(patient=patient_obj) if patient_obj else LabReport.objects.none()
        context["invoices"] = Invoice.objects.filter(patient=patient_obj) if patient_obj else Invoice.objects.none()

    else:
        today = timezone.localdate()
        context.update({
            "stats": {
                "patients": Patient.objects.count(),
                "appointments_today": Appointment.objects.filter(scheduled_for__date=today).count(),
                "pending_reports": LabReport.objects.exclude(status="Ready").count(),
                "revenue": Invoice.objects.aggregate(total=Sum("paid_amount"))["total"] or Decimal("0.00"),
            },
            "recent_patients": Patient.objects.all()[:5],
            "upcoming_appointments": Appointment.objects.filter(scheduled_for__gte=timezone.now())[:6],
        })

    return render(request, "dashboard.html", context)


@login_required
def staff_dashboard(request):
    profile = request.user.userprofile
    if profile.role not in ["Staff", "Admin"]:
        messages.error(request, "Access restricted to Department Staff.")
        return redirect("dashboard")

    dept = profile.department
    dept_appointments = Appointment.objects.filter(doctor__department=dept) if dept else Appointment.objects.all()

    today = timezone.localdate()
    context = {
        "department": dept,
        "queue_today": dept_appointments.filter(scheduled_for__date=today).order_by("scheduled_for"),
        "total_today": dept_appointments.filter(scheduled_for__date=today).count(),
        "checked_in_count": dept_appointments.filter(scheduled_for__date=today, status="Checked In").count(),
        "doctors": Doctor.objects.filter(department=dept) if dept else Doctor.objects.all(),
    }
    return render(request, "staff_dashboard.html", context)


@login_required
def admin_settings_controller(request):
    if not is_admin(request.user):
        messages.error(request, "Access restricted to Administrators.")
        return redirect("dashboard")

    form = AdminStaffOnboardingForm(request.POST or None)
    dept_form = DepartmentForm(request.POST or None, prefix="dept")

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "create_user" and form.is_valid():
            username = form.cleaned_data["username"]
            password = form.cleaned_data["password"]
            role = form.cleaned_data["role"]
            dept = form.cleaned_data["department"]

            if User.objects.filter(username=username).exists():
                messages.error(request, f"Username '{username}' is already taken.")
            else:
                user_obj = User.objects.create_user(username=username, password=password, email=form.cleaned_data["email"])

                UserProfile.objects.create(
                    user=user_obj,
                    role=role,
                    department=dept,
                    can_manage_appointments=form.cleaned_data["can_manage_appointments"],
                    can_manage_patients=form.cleaned_data["can_manage_patients"],
                    can_manage_prescriptions=form.cleaned_data["can_manage_prescriptions"],
                    can_manage_lab=form.cleaned_data["can_manage_lab"],
                    can_manage_billing=form.cleaned_data["can_manage_billing"],
                    can_manage_inventory=form.cleaned_data["can_manage_inventory"],
                )

                if role in ["Doctor", "LabTech"]:
                    clean_name = form.cleaned_data["full_name"]
                    if clean_name.lower().startswith("dr."):
                        clean_name = clean_name[3:].strip()
                    Doctor.objects.create(
                        user=user_obj,
                        name=clean_name,
                        specialization=form.cleaned_data["specialization"] or ("Pathologist" if role == "LabTech" else "General Practitioner"),
                        department=dept,
                        email=form.cleaned_data["email"],
                        phone=form.cleaned_data["phone"],
                    )

                messages.success(request, f"Account '{username}' ({role}) created successfully.")
                return redirect("admin_settings")

        elif action == "create_dept" and dept_form.is_valid():
            dept_form.save()
            messages.success(request, "Department created successfully.")
            return redirect("admin_settings")

    context = {
        "form": form,
        "dept_form": dept_form,
        "users": UserProfile.objects.select_related("user", "department").all(),
        "departments": Department.objects.annotate(staff_count=Count("userprofile")),
    }
    return render(request, "admin_settings.html", context)


@login_required
def patients(request):
    role = request.user.userprofile.role
    query = request.GET.get("q", "").strip()

    if role == "Patient":
        patient_obj = getattr(request.user, "patient_profile", None)
        records = Patient.objects.filter(pk=patient_obj.pk) if patient_obj else Patient.objects.none()
    elif role == "Doctor":
        doctor_obj = getattr(request.user, "doctor_profile", None)
        records = Patient.objects.filter(
            Q(appointments__doctor=doctor_obj) | Q(admissions__admitting_doctor=doctor_obj)
        ).distinct() if doctor_obj else Patient.objects.none()
    else:
        records = Patient.objects.all()

    if query and role != "Patient":
        records = records.filter(
            Q(full_name__icontains=query) | Q(patient_id__icontains=query) | Q(phone__icontains=query) | Q(diagnosis__icontains=query)
        )
    return render(request, "patients.html", {"patients": records, "query": query})


@login_required
def patient_detail(request, pk):
    role = request.user.userprofile.role
    if role == "Patient":
        patient_obj = getattr(request.user, "patient_profile", None)
        if not patient_obj or patient_obj.pk != pk:
            messages.error(request, "Access restricted.")
            return redirect("dashboard")
        patient = patient_obj
    else:
        patient = get_object_or_404(Patient, pk=pk)
    return render(request, "patient_detail.html", {"patient": patient})


@login_required
def patient_form(request, pk=None):
    if request.user.userprofile.role == "Patient":
        messages.error(request, "Permission denied.")
        return redirect("dashboard")

    patient = get_object_or_404(Patient, pk=pk) if pk else None
    form = PatientForm(request.POST or None, instance=patient)
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        saved.created_by = request.user
        saved.save()
        messages.success(request, "Patient record saved successfully.")
        return redirect(saved.get_absolute_url())
    return render(request, "form_page.html", {"form": form, "title": "Patient Record Manager", "back_url": "patients"})


@login_required
@require_POST
def patient_delete(request, pk):
    if not is_admin(request.user):
        messages.error(request, "Permission denied.")
        return redirect("patients")
    get_object_or_404(Patient, pk=pk).delete()
    messages.success(request, "Patient record deleted.")
    return redirect("patients")


@login_required
def appointments(request):
    role = request.user.userprofile.role

    if role == "Patient":
        patient_obj = getattr(request.user, "patient_profile", None)
        records = Appointment.objects.filter(patient=patient_obj).select_related("doctor") if patient_obj else Appointment.objects.none()
    elif role == "Doctor":
        doctor_obj = getattr(request.user, "doctor_profile", None)
        records = Appointment.objects.filter(doctor=doctor_obj).select_related("patient") if doctor_obj else Appointment.objects.none()
    else:
        records = Appointment.objects.select_related("patient", "doctor")

    form = AppointmentForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        appointment = form.save(commit=False)
        appointment.created_by = request.user
        if role == "Patient" and hasattr(request.user, "patient_profile"):
            appointment.patient = request.user.patient_profile
        elif role == "Doctor" and hasattr(request.user, "doctor_profile"):
            appointment.doctor = request.user.doctor_profile
        appointment.save()
        messages.success(request, "Appointment scheduled successfully.")
        return redirect("appointments")
    return render(request, "appointments.html", {"appointments": records, "form": form, "role": role})


@login_required
def appointment_edit(request, pk):
    if request.user.userprofile.role == "Patient":
        messages.error(request, "Action not allowed.")
        return redirect("appointments")

    appointment = get_object_or_404(Appointment, pk=pk)
    form = AppointmentForm(request.POST or None, instance=appointment, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Appointment updated.")
        return redirect("appointments")
    return render(request, "form_page.html", {"form": form, "title": "Update Appointment", "back_url": "appointments"})


@login_required
@require_POST
def appointment_delete(request, pk):
    get_object_or_404(Appointment, pk=pk).delete()
    messages.success(request, "Appointment cancelled and removed.")
    return redirect("appointments")


@login_required
def lab_reports(request):
    role = request.user.userprofile.role

    if role == "Patient":
        patient_obj = getattr(request.user, "patient_profile", None)
        records = LabReport.objects.filter(patient=patient_obj) if patient_obj else LabReport.objects.none()
    else:
        records = LabReport.objects.select_related("patient")

    form = LabReportForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        if role == "Patient":
            messages.error(request, "Patients cannot create lab reports.")
            return redirect("lab_reports")
        report = form.save(commit=False)
        report.created_by = request.user
        report.save()
        messages.success(request, "Lab report saved.")
        return redirect("lab_reports")
    return render(request, "lab_reports.html", {"reports": records, "form": form, "role": role})


@login_required
def lab_report_edit(request, pk):
    if request.user.userprofile.role == "Patient":
        messages.error(request, "Permission denied.")
        return redirect("lab_reports")
    report = get_object_or_404(LabReport, pk=pk)
    form = LabReportForm(request.POST or None, instance=report, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Lab report updated.")
        return redirect("lab_reports")
    return render(request, "form_page.html", {"form": form, "title": "Update Lab Report", "back_url": "lab_reports"})


@login_required
@require_POST
def lab_report_delete(request, pk):
    if not is_admin(request.user):
        messages.error(request, "Permission denied.")
        return redirect("lab_reports")
    get_object_or_404(LabReport, pk=pk).delete()
    messages.success(request, "Lab report deleted.")
    return redirect("lab_reports")


@login_required
def billing(request):
    role = request.user.userprofile.role

    if role == "Patient":
        patient_obj = getattr(request.user, "patient_profile", None)
        records = Invoice.objects.filter(patient=patient_obj) if patient_obj else Invoice.objects.none()
    elif role == "Doctor":
        messages.error(request, "Doctors do not have direct billing access.")
        return redirect("dashboard")
    else:
        records = Invoice.objects.select_related("patient")

    form = InvoiceForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        if role == "Patient":
            messages.error(request, "Patients cannot issue invoices.")
            return redirect("billing")
        invoice = form.save(commit=False)
        invoice.created_by = request.user
        invoice.save()
        messages.success(request, "Invoice saved.")
        return redirect("billing")

    totals = {
        "billed": records.aggregate(total=Sum("amount"))["total"] or Decimal("0.00"),
        "paid": records.aggregate(total=Sum("paid_amount"))["total"] or Decimal("0.00"),
        "due": sum((invoice.balance for invoice in records), Decimal("0.00")),
    }
    return render(request, "billing.html", {"invoices": records, "form": form, "totals": totals, "role": role})


@login_required
def invoice_edit(request, pk):
    if not is_admin(request.user):
        messages.error(request, "Permission denied.")
        return redirect("billing")
    invoice = get_object_or_404(Invoice, pk=pk)
    form = InvoiceForm(request.POST or None, instance=invoice, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Invoice updated.")
        return redirect("billing")
    return render(request, "form_page.html", {"form": form, "title": "Update Invoice", "back_url": "billing"})


@login_required
@require_POST
def invoice_delete(request, pk):
    if not is_admin(request.user):
        messages.error(request, "Permission denied.")
        return redirect("billing")
    get_object_or_404(Invoice, pk=pk).delete()
    messages.success(request, "Invoice deleted.")
    return redirect("billing")


@login_required
def doctors(request):
    if not is_admin(request.user):
        messages.error(request, "Access restricted to Administrators.")
        return redirect("dashboard")

    doctor_form = DoctorForm(request.POST or None, prefix="doctor")
    department_form = DepartmentForm(request.POST or None, prefix="department")

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "doctor" and doctor_form.is_valid():
            staff_member = doctor_form.save(commit=False)
            if staff_member.name.lower().startswith("dr.") or staff_member.name.lower().startswith("dr "):
                staff_member.name = staff_member.name[3:].strip()

            username = request.POST.get("username", "").strip()
            if username:
                user_obj, created = User.objects.get_or_create(username=username, defaults={"email": staff_member.email or f"{username}@carebridge.local"})
                if created:
                    user_obj.set_password("password123")
                    user_obj.save()
                UserProfile.objects.get_or_create(user=user_obj, defaults={"role": "Doctor"})
                staff_member.user = user_obj

            staff_member.save()
            messages.success(request, f"Staff member '{staff_member.name}' onboarded successfully.")
            return redirect("doctors")

        if action == "department" and department_form.is_valid():
            department_form.save()
            messages.success(request, "New department created successfully.")
            return redirect("doctors")

    all_staff = Doctor.objects.select_related("department")
    doctors_list = [s for s in all_staff if "lab" not in s.specialization.lower() and "patholog" not in s.specialization.lower()]
    lab_techs_list = [s for s in all_staff if s not in doctors_list]

    context = {
        "doctors": doctors_list,
        "lab_techs": lab_techs_list,
        "departments": Department.objects.annotate(doctor_count=Count("doctor")),
        "doctor_form": doctor_form,
        "department_form": department_form,
    }
    return render(request, "doctors.html", context)


@login_required
def doctor_edit(request, pk):
    if not is_admin(request.user):
        messages.error(request, "Permission denied.")
        return redirect("doctors")
    doctor = get_object_or_404(Doctor, pk=pk)
    form = DoctorForm(request.POST or None, instance=doctor)
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        if saved.name.lower().startswith("dr.") or saved.name.lower().startswith("dr "):
            saved.name = saved.name[3:].strip()
        saved.save()
        messages.success(request, "Staff profile updated.")
        return redirect("doctors")
    return render(request, "form_page.html", {"form": form, "title": "Update Staff Member", "back_url": "doctors"})


@login_required
@require_POST
def doctor_delete(request, pk):
    if not is_admin(request.user):
        messages.error(request, "Permission denied.")
        return redirect("doctors")
    get_object_or_404(Doctor, pk=pk).delete()
    messages.success(request, "Staff profile deleted.")
    return redirect("doctors")


@login_required
def admissions(request):
    role = request.user.userprofile.role
    if role == "Patient":
        messages.error(request, "Access restricted.")
        return redirect("dashboard")

    if role == "Doctor":
        doctor_obj = getattr(request.user, "doctor_profile", None)
        records = Admission.objects.filter(admitting_doctor=doctor_obj).select_related("patient", "bed") if doctor_obj else Admission.objects.none()
    else:
        records = Admission.objects.select_related("patient", "bed", "admitting_doctor")

    form = AdmissionForm(request.POST or None, user=request.user)
    beds = WardBed.objects.filter(is_active=True)
    if request.method == "POST" and form.is_valid():
        admission = form.save(commit=False)
        admission.created_by = request.user
        if role == "Doctor" and hasattr(request.user, "doctor_profile"):
            admission.admitting_doctor = request.user.doctor_profile
        admission.save()
        messages.success(request, "Admission record saved.")
        return redirect("admissions")

    context = {
        "admissions": records,
        "form": form,
        "beds": beds,
        "occupied_beds": beds.filter(admissions__status="Admitted").distinct().count(),
        "role": role,
    }
    return render(request, "admissions.html", context)


@login_required
def admission_edit(request, pk):
    if request.user.userprofile.role == "Patient":
        messages.error(request, "Permission denied.")
        return redirect("admissions")
    admission = get_object_or_404(Admission, pk=pk)
    form = AdmissionForm(request.POST or None, instance=admission, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Admission updated.")
        return redirect("admissions")
    return render(request, "form_page.html", {"form": form, "title": "Update Admission", "back_url": "admissions"})


@login_required
@require_POST
def admission_delete(request, pk):
    if not is_admin(request.user):
        messages.error(request, "Permission denied.")
        return redirect("admissions")
    get_object_or_404(Admission, pk=pk).delete()
    messages.success(request, "Admission deleted.")
    return redirect("admissions")


@login_required
def prescriptions(request):
    role = request.user.userprofile.role

    if role == "Patient":
        patient_obj = getattr(request.user, "patient_profile", None)
        records = Prescription.objects.filter(patient=patient_obj).select_related("doctor") if patient_obj else Prescription.objects.none()
    elif role == "Doctor":
        doctor_obj = getattr(request.user, "doctor_profile", None)
        records = Prescription.objects.filter(doctor=doctor_obj).select_related("patient") if doctor_obj else Prescription.objects.none()
    else:
        records = Prescription.objects.select_related("patient", "doctor")

    form = PrescriptionForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        if role == "Patient":
            messages.error(request, "Patients cannot issue prescriptions.")
            return redirect("prescriptions")
        prescription = form.save(commit=False)
        prescription.created_by = request.user
        if role == "Doctor" and hasattr(request.user, "doctor_profile"):
            prescription.doctor = request.user.doctor_profile
        prescription.save()
        messages.success(request, "Prescription issued successfully.")
        return redirect("prescriptions")
    return render(request, "prescriptions.html", {"prescriptions": records, "form": form, "role": role})


@login_required
def prescription_edit(request, pk):
    if request.user.userprofile.role == "Patient":
        messages.error(request, "Permission denied.")
        return redirect("prescriptions")
    prescription = get_object_or_404(Prescription, pk=pk)
    form = PrescriptionForm(request.POST or None, instance=prescription, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Prescription updated.")
        return redirect("prescriptions")
    return render(request, "form_page.html", {"form": form, "title": "Update Prescription", "back_url": "prescriptions"})


@login_required
@require_POST
def prescription_delete(request, pk):
    if not is_admin(request.user):
        messages.error(request, "Permission denied.")
        return redirect("prescriptions")
    get_object_or_404(Prescription, pk=pk).delete()
    messages.success(request, "Prescription deleted.")
    return redirect("prescriptions")


@login_required
def inventory(request):
    if not is_admin(request.user):
        messages.error(request, "Access restricted to Administrators.")
        return redirect("dashboard")

    records = InventoryItem.objects.all()
    form = InventoryItemForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.created_by = request.user
        item.save()
        messages.success(request, f"Inventory item '{item.name}' added to stock ledger.")
        return redirect("inventory")
    context = {
        "items": records,
        "form": form,
        "low_stock_count": sum(1 for item in records if item.needs_reorder),
        "total_stock": records.aggregate(total=Sum("quantity"))["total"] or 0,
    }
    return render(request, "inventory.html", context)


@login_required
def inventory_edit(request, pk):
    if not is_admin(request.user):
        messages.error(request, "Permission denied.")
        return redirect("inventory")
    item = get_object_or_404(InventoryItem, pk=pk)
    form = InventoryItemForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Inventory item updated.")
        return redirect("inventory")
    return render(request, "form_page.html", {"form": form, "title": "Update Inventory Item", "back_url": "inventory"})


@login_required
@require_POST
def inventory_delete(request, pk):
    if not is_admin(request.user):
        messages.error(request, "Permission denied.")
        return redirect("inventory")
    get_object_or_404(InventoryItem, pk=pk).delete()
    messages.success(request, "Inventory item deleted.")
    return redirect("inventory")


@login_required
def analytics(request):
    if not is_admin(request.user):
        messages.error(request, "Analytics restricted to Administrators.")
        return redirect("dashboard")

    patients = Patient.objects.all()
    appointments = Appointment.objects.all()
    invoices = Invoice.objects.all()
    admissions_qs = Admission.objects.all()
    inventory_items = InventoryItem.objects.all()

    context = {
        "patient_total": patients.count(),
        "appointment_statuses": appointments.values("status").annotate(total=Count("id")),
        "revenue": invoices.aggregate(total=Sum("paid_amount"))["total"] or Decimal("0.00"),
        "outstanding": sum((invoice.balance for invoice in invoices), Decimal("0.00")),
        "admission_statuses": admissions_qs.values("status").annotate(total=Count("id")),
        "inventory_categories": inventory_items.values("category").annotate(total=Count("id"), stock=Sum("quantity")),
        "doctor_load": Doctor.objects.annotate(appointment_total=Count("appointments")).order_by("-appointment_total")[:6],
    }
    return render(request, "analytics.html", context)