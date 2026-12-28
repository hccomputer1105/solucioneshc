from datetime import timedelta
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.models import User
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.text import slugify
from .models import TarjetaDigital


def _campo_existe(modelo, nombre):
    return any(f.name == nombre for f in modelo._meta.get_fields())


def _generar_slug_unico(base_texto):
    base = slugify(base_texto)[:85] or "tarjeta"
    slug = base
    n = 1
    while TarjetaDigital.objects.filter(slug=slug).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


def registro_tarjeta_view(request):
    if request.user.is_authenticated and not request.user.is_staff:
        return redirect("/dashboard/")

    if request.method == "POST":
        nombre = request.POST.get("nombre", "").strip()
        email = request.POST.get("email", "").strip()
        username = slugify(request.POST.get("username", "").strip()).replace("-", "")
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")

        if not nombre or not email or not username or not password:
            messages.error(request, "Completa todos los campos obligatorios.")
            return render(request, "registro_tarjeta.html", {"form_data": request.POST})

        if len(password) < 6:
            messages.error(request, "La contrasena debe tener al menos 6 caracteres.")
            return render(request, "registro_tarjeta.html", {"form_data": request.POST})

        if password != password2:
            messages.error(request, "Las contrasenas no coinciden.")
            return render(request, "registro_tarjeta.html", {"form_data": request.POST})

        if User.objects.filter(username__iexact=username).exists():
            messages.error(request, f"El usuario '{username}' ya existe. Elige otro.")
            return render(request, "registro_tarjeta.html", {"form_data": request.POST})

        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, "Ya existe una cuenta registrada con ese correo.")
            return render(request, "registro_tarjeta.html", {"form_data": request.POST})

        # Crear usuario cliente (sin permisos de administrador)
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=nombre[:30],
            is_staff=False,
            is_superuser=False,
        )

        # Crear Tarjeta Digital con 15 dias de prueba
        hoy = timezone.localdate()
        kwargs = {
            "slug": _generar_slug_unico(username),
            "plan": "mensual",
            "fecha_vencimiento": hoy + timedelta(days=15),
        }

        for campo_user in ("usuario", "user", "cliente"):
            if _campo_existe(TarjetaDigital, campo_user):
                kwargs[campo_user] = user
                break

        for campo_nombre in ("nombre_completo", "nombre"):
            if _campo_existe(TarjetaDigital, campo_nombre):
                kwargs[campo_nombre] = nombre
                break

        for campo_correo in ("correo", "email", "correo_electronico"):
            if _campo_existe(TarjetaDigital, campo_correo):
                kwargs[campo_correo] = email
                break

        for campo_activo in ("activo", "habilitado", "habilitada"):
            if _campo_existe(TarjetaDigital, campo_activo):
                kwargs[campo_activo] = True

        if _campo_existe(TarjetaDigital, "cargo"):
            kwargs["cargo"] = "Consultor / Especialista"

        TarjetaDigital.objects.create(**kwargs)

        login(request, user)
        messages.success(
            request,
            "Cuenta creada con exito. Tienes 15 dias de prueba gratis para configurar tu Tarjeta Digital.",
        )
        return redirect("/dashboard/")

    return render(request, "registro_tarjeta.html", {"form_data": {}})
