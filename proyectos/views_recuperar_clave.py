import secrets
from datetime import timedelta
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .models import CodigoRecuperacion


def _es_admin(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def _crear_codigo_temporal(user):
    # Invalida codigos previos sin usar de este usuario
    CodigoRecuperacion.objects.filter(usuario=user, usado=False).update(usado=True)
    while True:
        raw = secrets.token_hex(3).upper()  # 6 caracteres hexadecimales
        codigo = f"TMP-{raw}"
        if not CodigoRecuperacion.objects.filter(codigo=codigo).exists():
            break
    expira = timezone.now() + timedelta(hours=24)
    return CodigoRecuperacion.objects.create(
        usuario=user,
        codigo=codigo,
        expira_en=expira,
    )


def recuperar_clave_view(request):
    paso = request.GET.get("paso", "solicitar")

    if request.method == "POST":
        accion = request.POST.get("accion")

        if accion == "solicitar":
            identificador = request.POST.get("identificador", "").strip()
            user = (
                User.objects.filter(username__iexact=identificador).first()
                or User.objects.filter(email__iexact=identificador).first()
            )
            if not user:
                messages.error(request, "No encontramos un usuario con ese nombre o correo.")
                return render(request, "recuperar_clave.html", {"paso": "solicitar"})

            if not user.email:
                messages.warning(
                    request,
                    "Esta cuenta no tiene un correo registrado. Pide al administrador un codigo temporal.",
                )
                return render(request, "recuperar_clave.html", {"paso": "cambiar", "identificador": user.username})

            obj = _crear_codigo_temporal(user)
            try:
                send_mail(
                    subject="Codigo temporal para restablecer tu clave - Soluciones Tecnologicas",
                    message=(
                        f"Hola {user.first_name or user.username},\n\n"
                        f"Tu codigo temporal para cambiar tu contrasena es:\n\n"
                        f"{obj.codigo}\n\n"
                        f"Este codigo es valido por 24 horas y de un solo uso.\n"
                        f"Si no solicitaste este cambio, ignora este correo."
                    ),
                    from_email=getattr(settings, "DEFAULT_FROM_EMAIL", settings.EMAIL_HOST_USER),
                    recipient_list=[user.email],
                    fail_silently=False,
                )
                messages.success(
                    request,
                    f"Enviamos un codigo temporal a tu correo registrado. Ingresalo abajo para crear tu nueva clave.",
                )
            except Exception as e:
                messages.warning(
                    request,
                    f"No se pudo enviar el correo en este momento ({e}). Solicita un codigo temporal al administrador.",
                )

            return render(request, "recuperar_clave.html", {"paso": "cambiar", "identificador": user.username})

        elif accion == "cambiar":
            identificador = request.POST.get("identificador", "").strip()
            codigo = request.POST.get("codigo", "").strip().upper()
            clave1 = request.POST.get("clave1", "")
            clave2 = request.POST.get("clave2", "")

            if len(clave1) < 6:
                messages.error(request, "La nueva contrasena debe tener al menos 6 caracteres.")
                return render(request, "recuperar_clave.html", {"paso": "cambiar", "identificador": identificador})
            if clave1 != clave2:
                messages.error(request, "Las contrasenas no coinciden.")
                return render(request, "recuperar_clave.html", {"paso": "cambiar", "identificador": identificador})

            user = (
                User.objects.filter(username__iexact=identificador).first()
                or User.objects.filter(email__iexact=identificador).first()
            )
            if not user:
                messages.error(request, "Usuario o correo no valido.")
                return render(request, "recuperar_clave.html", {"paso": "cambiar", "identificador": identificador})

            reg = CodigoRecuperacion.objects.filter(
                usuario=user,
                codigo=codigo,
                usado=False,
                expira_en__gte=timezone.now(),
            ).first()

            if not reg:
                messages.error(request, "El codigo temporal es invalido, ya fue usado o expiro.")
                return render(request, "recuperar_clave.html", {"paso": "cambiar", "identificador": identificador})

            user.set_password(clave1)
            user.save(update_fields=["password"])
            reg.usado = True
            reg.save(update_fields=["usado"])

            messages.success(request, "Contrasena actualizada con exito. Ya puedes iniciar sesion.")
            return redirect("/login/")

    return render(request, "recuperar_clave.html", {"paso": paso})


@login_required
@user_passes_test(_es_admin)
def admin_generar_codigo_clave_view(request, user_id):
    cliente = get_object_or_404(User, pk=user_id, is_superuser=False)
    obj = _crear_codigo_temporal(cliente)
    messages.success(
        request,
        f"Codigo temporal para '{cliente.username}': {obj.codigo} (valido por 24 horas, un solo uso). "
        f"El cliente puede usarlo en /recuperar-clave/?paso=cambiar",
    )
    return redirect("/dashboard/")


@login_required
@user_passes_test(_es_admin)
def admin_correo_cliente_view(request, user_id):
    cliente = get_object_or_404(User, pk=user_id, is_superuser=False)
    if request.method == "POST":
        correo = request.POST.get("email", "").strip()
        if not correo or "@" not in correo:
            messages.error(request, "Ingresa un correo electronico valido.")
        elif User.objects.filter(email__iexact=correo).exclude(pk=cliente.pk).exists():
            messages.error(request, "Ese correo ya esta registrado en otro usuario.")
        else:
            cliente.email = correo
            cliente.save(update_fields=["email"])
            messages.success(request, f"Correo actualizado para '{cliente.username}': {correo}")
            return redirect("/dashboard/")
    return render(request, "admin_correo_cliente.html", {"cliente": cliente})
