from .models import AuditLog

def log_action(user, action, model_name, details="", object_id=None, request=None):
    ip = None
    if request:
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')

    AuditLog.objects.create(
        user=user if user and user.is_authenticated else None,
        action=action,
        model_affected=model_name,
        object_id=str(object_id) if object_id else None,
        details=details,
        ip_address=ip
    )