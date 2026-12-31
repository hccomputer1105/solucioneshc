from django.views.decorators.clickjacking import xframe_options_sameorigin
def _guardar_imagen_b64(archivo):
    if not archivo:
        return ""
    import base64
    mime = archivo.content_type or "image/png"
    return f"data:{mime};base64,{base64.b64encode(archivo.read()).decode('utf-8')}"

from datetime import datetime, timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.utils.text import slugify
from .models import (
    Proyecto,
    TarjetaDigital,
    ReportePagoTarjeta,
    PublicidadBanner,
    ReportePagoPublicidad,
    AppDemoRender,
    EvaluacionFactibilidad,
)


# 1. PÁGINA PRINCIPAL Y TARJETA DE DEMOSTRACIÓN
def home_view(request):
    return render(request, "index.html")


def tarjeta_view(request):
    return render(request, "tarjeta.html")


# 2. APIS PÚBLICAS PARA LA WEB / WORDPRESS
def api_proyectos(request):
    proyectos = Proyecto.objects.filter(visible_en_web=True)
    data = [
        {
            "id": p.id,
            "titulo": p.titulo,
            "cliente": p.cliente,
            "descripcion": p.descripcion,
            "problema_detectado": p.problema_detectado,
            "resultado_obtenido": p.resultado_obtenido,
            "estado": p.estado,
            "progreso": p.progreso,
            "tecnologias": p.tecnologias,
        }
        for p in proyectos
    ]
    response = JsonResponse(data, safe=False)
    response["Access-Control-Allow-Origin"] = "*"
    return response


def api_publicidad(request):
    anuncios = [b for b in PublicidadBanner.objects.all() if b.esta_activa]
    data = [
        {
            "id": b.id,
            "ubicacion": b.ubicacion,
            "titulo": b.titulo,
            "texto": b.texto,
            "texto_boton": b.texto_boton,
            "enlace_destino": b.enlace_destino,
            "imagen_url": request.build_absolute_uri(b.imagen.url) if b.imagen else "",
            "usar_html": b.usar_html_personalizado,
            "html": b.codigo_html_personalizado if b.usar_html_personalizado else "",
        }
        for b in anuncios
    ]
    response = JsonResponse(data, safe=False)
    response["Access-Control-Allow-Origin"] = "*"
    return response


def api_apps_publicas(request):
    apps = AppDemoRender.objects.filter(visible_en_web=True).order_by("orden", "id")
    data = [
        {
            "nombre": a.nombre,
            "categoria": a.categoria,
            "descripcion": a.descripcion,
            "url": a.url if a.mostrar_url_en_web else "",
            "mostrar_url_en_web": a.mostrar_url_en_web,
            "imagen_url": a.imagen_url,
            "video_url": a.video_url,
        }
        for a in apps
    ]
    response = JsonResponse(data, safe=False)
    response["Access-Control-Allow-Origin"] = "*"
    return response


# 3. AUTENTICACIÓN (LOGIN / LOGOUT)
def login_view(request):
    error = None
    if request.method == "POST":
        user = authenticate(
            request,
            username=request.POST.get("username"),
            password=request.POST.get("password"),
        )
        if user:
            login(request, user)
            return redirect("dashboard")
        error = "Usuario o contraseña incorrectos"
    return render(request, "login.html", {"error": error})


def logout_view(request):
    logout(request)
    return redirect("login")


# 4. DASHBOARD PRINCIPAL (ADMIN VS CLIENTE)
@login_required(login_url="/login/")
def dashboard_view(request):
    # Portal del Cliente
    if not request.user.is_staff:
        mis_proyectos = Proyecto.objects.filter(cliente_usuario=request.user)
        tarjeta = TarjetaDigital.objects.filter(usuario=request.user).first()
        publicidad = PublicidadBanner.objects.filter(usuario=request.user).first()
        _hoy_pub = timezone.now().date()
        _anuncios_act = PublicidadPortal.objects.filter(activo=True).filter(
            Q(fecha_vencimiento__isnull=True) | Q(fecha_vencimiento__gte=_hoy_pub)
        ).order_by('-creado_en')
        anuncios_portal_sup = [a for a in _anuncios_act if a.ubicacion == 'superior']
        anuncios_portal_inf = [a for a in _anuncios_act if a.ubicacion == 'inferior']
        return render(request, "cliente_portal.html", {
            "anuncios_portal_sup": anuncios_portal_sup,
            "anuncios_portal_inf": anuncios_portal_inf,

            "proyectos": mis_proyectos,
            "tarjeta": tarjeta,
            "publicidad": publicidad,
        })

    # Panel del Administrador
    mensaje = None
    if request.method == "POST":
        accion = request.POST.get("accion")

        if accion == "crear_cliente":
            nuevo_user = request.POST.get("nuevo_username", "").strip()
            nueva_pass = request.POST.get("nuevo_password", "").strip()
            email_cliente = request.POST.get("nuevo_email", "").strip()
            if nuevo_user and nueva_pass:
                if not User.objects.filter(username=nuevo_user).exists():
                    User.objects.create_user(
                        username=nuevo_user,
                        password=nueva_pass,
                        email=email_cliente,
                        is_staff=False,
                    )
                    mensaje = f"Acceso creado para el cliente '{nuevo_user}'."
                else:
                    mensaje = f"El usuario '{nuevo_user}' ya existe."

        elif accion == "crear_app_demo":
            try:
                AppDemoRender.objects.create(
                    nombre=request.POST.get("app_nombre", "").strip(),
                    url=request.POST.get("app_url", "").strip() or "",
                    imagen_url=request.POST.get("app_imagen_url", "").strip() or "",
                    video_url=request.POST.get("app_video_url", "").strip() or "",
                    descripcion=request.POST.get("app_descripcion", "").strip(),
                    credenciales_demo=request.POST.get("app_credenciales", "").strip(),
                    categoria=request.POST.get("app_categoria", "SaaS / Render").strip(),
                    visible_en_web=bool(request.POST.get("app_visible_en_web")),
                )
                return redirect("dashboard")
            except Exception as e:
                mensaje = f"Error al guardar App: {e}"

        elif accion == "crear_proyecto" or not accion:
            cliente_id = request.POST.get("cliente_usuario")
            usuario_asignado = User.objects.filter(id=cliente_id).first() if cliente_id else None

            Proyecto.objects.create(
                titulo=request.POST.get("titulo", "").strip(),
                cliente=request.POST.get("cliente", "").strip(),
                cliente_usuario=usuario_asignado,
                descripcion=request.POST.get("descripcion", "").strip(),
                problema_detectado=request.POST.get("problema_detectado", "").strip(),
                resultado_obtenido=request.POST.get("resultado_obtenido", "").strip(),
                estado=request.POST.get("estado", "En progreso"),
                progreso=int(request.POST.get("progreso") or 0),
                tecnologias=request.POST.get("tecnologias", "").strip(),
                visible_en_web=bool(request.POST.get("visible_en_web")),
            )
            return redirect("dashboard")

    proyectos = Proyecto.objects.all()
    clientes = User.objects.filter(is_staff=False)
    pagos_pendientes = ReportePagoTarjeta.objects.filter(estado="pendiente")
    pagos_pub_pendientes = ReportePagoPublicidad.objects.filter(estado="pendiente")

    if not AppDemoRender.objects.exists():
        AppDemoRender.objects.create(
            nombre="AuditTech · Plataforma de Auditoría",
            url="https://audittech.onrender.com/cuentas/login/",
            descripcion="Sistema web desplegado en Render para gestión y control de auditorías.",
            categoria="Auditoría / SaaS",
            orden=1,
        )

    apps_demo = AppDemoRender.objects.all().order_by("orden", "id")

    return render(request, "dashboard.html", {
        "proyectos": proyectos,
        "clientes": clientes,
        "pagos_pendientes": pagos_pendientes,
        "pagos_pub_pendientes": pagos_pub_pendientes,
        "clientes_portafolio": __import__("proyectos.models", fromlist=["ClientePortafolio"]).ClientePortafolio.objects.all(),
        "apps_demo": apps_demo,
        "mensaje": mensaje,
    })


# 5. CRUD DE PROYECTOS Y APPS DEMO (SOLO ADMIN)
@login_required(login_url="/login/")
def editar_proyecto(request, pk):
    if not request.user.is_staff:
        return redirect("dashboard")
    proyecto = get_object_or_404(Proyecto, pk=pk)
    if request.method == "POST":
        cliente_id = request.POST.get("cliente_usuario")
        proyecto.cliente_usuario = User.objects.filter(id=cliente_id).first() if cliente_id else None
        proyecto.titulo = request.POST.get("titulo", "").strip()
        proyecto.cliente = request.POST.get("cliente", "").strip()
        proyecto.descripcion = request.POST.get("descripcion", "").strip()
        proyecto.problema_detectado = request.POST.get("problema_detectado", "").strip()
        proyecto.resultado_obtenido = request.POST.get("resultado_obtenido", "").strip()
        proyecto.estado = request.POST.get("estado", "En progreso")
        proyecto.progreso = int(request.POST.get("progreso") or 0)
        proyecto.tecnologias = request.POST.get("tecnologias", "").strip()
        proyecto.visible_en_web = bool(request.POST.get("visible_en_web"))
        proyecto.save()
    return redirect("dashboard")


@login_required(login_url="/login/")
def eliminar_proyecto(request, pk):
    if not request.user.is_staff:
        return redirect("dashboard")
    proyecto = get_object_or_404(Proyecto, pk=pk)
    proyecto.delete()
    return redirect("dashboard")


@login_required(login_url="/login/")
def eliminar_app_demo(request, pk):
    if not request.user.is_staff:
        return redirect("dashboard")
    app_demo = get_object_or_404(AppDemoRender, pk=pk)
    app_demo.delete()
    return redirect("dashboard")


# 6. TARJETAS DIGITALES: VISTA PÚBLICA
@xframe_options_sameorigin
def ver_tarjeta_publica(request, slug):
    tarjeta = get_object_or_404(TarjetaDigital, slug=slug)

    if not tarjeta.esta_activa:
        return render(request, "tarjeta_suspendida.html", {"t": tarjeta})

    if tarjeta.usar_html_personalizado and tarjeta.codigo_html_personalizado.strip():
        return HttpResponse(tarjeta.codigo_html_personalizado)

    return render(request, "tarjeta_publica.html", {"t": tarjeta})


# 7. TARJETAS DIGITALES: ADMIN Y CLIENTE
@login_required(login_url="/login/")
def admin_gestionar_tarjeta(request, user_id):
    if not request.user.is_staff:
        return redirect("dashboard")

    cliente = get_object_or_404(User, id=user_id, is_staff=False)
    tarjeta, _ = TarjetaDigital.objects.get_or_create(
        usuario=cliente,
        defaults={
            "slug": slugify(cliente.username),
            "nombre_completo": cliente.username,
            "cargo": "Consultor / Especialista",
            "telefono": "+58",
            "whatsapp": "58",
            "correo": cliente.email or "contacto@empresa.com",
            "fecha_vencimiento": timezone.localdate() + timedelta(days=30),
        },
    )

    if request.method == "POST":
        tarjeta.habilitada = bool(request.POST.get("habilitada"))
        tarjeta.plan = request.POST.get("plan", "mensual")

        fecha_str = request.POST.get("fecha_vencimiento")
        if fecha_str:
            tarjeta.fecha_vencimiento = datetime.strptime(fecha_str, "%Y-%m-%d").date()

        tarjeta.slug = slugify(request.POST.get("slug") or cliente.username)

        tarjeta.plantilla = request.POST.get("plantilla", "cyber_dark")
        tarjeta.nombre_completo = request.POST.get("nombre_completo", "").strip()
        tarjeta.cargo = request.POST.get("cargo", "").strip()
        tarjeta.empresa = request.POST.get("empresa", "").strip()
        tarjeta.lema_especialidades = request.POST.get("lema_especialidades", "").strip()
        tarjeta.telefono = request.POST.get("telefono", "").strip()
        tarjeta.whatsapp = request.POST.get("whatsapp", "").strip()
        tarjeta.correo = request.POST.get("correo", "").strip()
        tarjeta.sitio_web = request.POST.get("sitio_web", "").strip()
        tarjeta.link_agenda = request.POST.get("link_agenda", "").strip()
        tarjeta.linkedin = request.POST.get("linkedin", "").strip()
        tarjeta.instagram = request.POST.get("instagram", "").strip()
        tarjeta.youtube = request.POST.get("youtube", "").strip()
        tarjeta.facebook = request.POST.get("facebook", "").strip()

        # URLs de medios alojados en WordPress
        tarjeta.logo_empresa_url = request.POST.get("logo_empresa_url", "").strip()
        tarjeta.foto_url = (request.POST.get("foto_url") or request.POST.get("foto") or "").strip()
        tarjeta.avatar_imagen_url = request.POST.get("avatar_imagen_url", "").strip()
        tarjeta.video_avatar_url = request.POST.get("video_avatar_url", "").strip()
        tarjeta.google_maps_url = (request.POST.get("google_maps_url") or "").strip()
        tarjeta.youtube_url = (request.POST.get("youtube_url") or "").strip()
        if request.POST.get("reset_colores"):
            tarjeta.color_fondo_exterior = ""
            tarjeta.color_fondo_tarjeta = ""
            tarjeta.color_banner = ""
            tarjeta.color_fondo_inferior = ""
        else:
            c_ext = (request.POST.get("color_fondo_exterior") or "").strip()
            c_card = (request.POST.get("color_fondo_tarjeta") or "").strip()
            if c_ext:
                tarjeta.color_fondo_exterior = c_ext
            if c_card:
                tarjeta.color_fondo_tarjeta = c_card
            c_ban = (request.POST.get("color_banner") or "").strip()
            c_inf = (request.POST.get("color_fondo_inferior") or "").strip()
            if c_ban:
                tarjeta.color_banner = c_ban
            if c_inf:
                tarjeta.color_fondo_inferior = c_inf
        if request.POST.get("quitar_logo_base64"):
            tarjeta.logo_empresa_base64 = ""
        if request.POST.get("quitar_foto_base64"):
            tarjeta.foto_base64 = ""
        if request.POST.get("quitar_avatar_base64"):
            tarjeta.avatar_imagen_base64 = ""
        if request.FILES.get("logo_empresa_file"):
            tarjeta.logo_empresa_base64 = _guardar_imagen_b64(request.FILES.get("logo_empresa_file"))
        if request.FILES.get("foto_file"):
            tarjeta.foto_base64 = _guardar_imagen_b64(request.FILES.get("foto_file"))
        if request.FILES.get("avatar_imagen_file"):
            tarjeta.avatar_imagen_base64 = _guardar_imagen_b64(request.FILES.get("avatar_imagen_file"))
        tarjeta.avatar_dialogo = request.POST.get("avatar_dialogo", "").strip()

        tarjeta.usar_html_personalizado = bool(request.POST.get("usar_html_personalizado"))
        tarjeta.codigo_html_personalizado = request.POST.get("codigo_html_personalizado", "")
        # Propuesta de valor, métricas y servicios comerciales
        tarjeta.propuesta_valor = request.POST.get("propuesta_valor", "").strip()
        tarjeta.metrica_1 = request.POST.get("metrica_1", "").strip()
        tarjeta.metrica_2 = request.POST.get("metrica_2", "").strip()
        tarjeta.metrica_3 = request.POST.get("metrica_3", "").strip()

        tarjeta.servicio_1_titulo = request.POST.get("servicio_1_titulo", "").strip()
        tarjeta.servicio_1_desc = request.POST.get("servicio_1_desc", "").strip()
        tarjeta.servicio_2_titulo = request.POST.get("servicio_2_titulo", "").strip()
        tarjeta.servicio_2_desc = request.POST.get("servicio_2_desc", "").strip()
        tarjeta.servicio_3_titulo = request.POST.get("servicio_3_titulo", "").strip()
        tarjeta.servicio_3_desc = request.POST.get("servicio_3_desc", "").strip()

        from decimal import Decimal, InvalidOperation
        _raw_precio = (request.POST.get("precio_usd") or "").strip().replace(",", ".")
        if _raw_precio != "":
            try:
                tarjeta.precio_usd = Decimal(_raw_precio)
            except InvalidOperation:
                pass
        tarjeta.save()
        return redirect("dashboard")

    return render(request, "admin_tarjeta_form.html", {"cliente": cliente, "t": tarjeta})


@login_required(login_url="/login/")
def admin_validar_pago(request, pago_id, accion):
    if not request.user.is_staff:
        return redirect("dashboard")

    pago = get_object_or_404(ReportePagoTarjeta, id=pago_id)
    if accion == "aprobar" and pago.estado == "pendiente":
        pago.estado = "aprobado"
        pago.save()
        pago.tarjeta.renovar_plan(pago.plan_solicitado)
    elif accion == "rechazar" and pago.estado == "pendiente":
        pago.estado = "rechazado"
        pago.save()

    return redirect("dashboard")


@login_required(login_url="/login/")
def cliente_reportar_pago(request):
    tarjeta = get_object_or_404(TarjetaDigital, usuario=request.user)
    if request.method == "POST":
        ReportePagoTarjeta.objects.create(
            tarjeta=tarjeta,
            plan_solicitado=request.POST.get("plan_solicitado", "mensual"),
            metodo_pago=request.POST.get("metodo_pago", ""),
            referencia=request.POST.get("referencia", ""),
            monto=request.POST.get("monto", ""),
            comprobante=request.FILES.get("comprobante"),
        )
    return redirect("dashboard")


@login_required(login_url="/login/")
def cliente_editar_tarjeta(request):
    tarjeta = get_object_or_404(TarjetaDigital, usuario=request.user)
    if not tarjeta.esta_activa or tarjeta.usar_html_personalizado:
        return redirect("dashboard")

    guardado = False
    if request.method == "POST":
        tarjeta.plantilla = request.POST.get("plantilla", tarjeta.plantilla)
        tarjeta.nombre_completo = request.POST.get("nombre_completo", tarjeta.nombre_completo).strip()
        tarjeta.cargo = request.POST.get("cargo", tarjeta.cargo).strip()
        tarjeta.empresa = request.POST.get("empresa", tarjeta.empresa).strip()
        tarjeta.lema_especialidades = request.POST.get("lema_especialidades", tarjeta.lema_especialidades).strip()
        tarjeta.telefono = request.POST.get("telefono", tarjeta.telefono).strip()
        tarjeta.whatsapp = request.POST.get("whatsapp", tarjeta.whatsapp).strip()
        tarjeta.correo = request.POST.get("correo", tarjeta.correo).strip()
        tarjeta.sitio_web = request.POST.get("sitio_web", tarjeta.sitio_web).strip()
        tarjeta.link_agenda = request.POST.get("link_agenda", tarjeta.link_agenda).strip()
        tarjeta.linkedin = request.POST.get("linkedin", tarjeta.linkedin).strip()
        tarjeta.instagram = request.POST.get("instagram", tarjeta.instagram).strip()
        tarjeta.youtube = request.POST.get("youtube", tarjeta.youtube).strip()
        tarjeta.facebook = request.POST.get("facebook", tarjeta.facebook).strip()

        # URLs de medios alojados en WordPress
        tarjeta.logo_empresa_url = request.POST.get("logo_empresa_url", "").strip()
        tarjeta.foto_url = (request.POST.get("foto_url") or request.POST.get("foto") or "").strip()
        tarjeta.avatar_imagen_url = request.POST.get("avatar_imagen_url", "").strip()
        tarjeta.video_avatar_url = request.POST.get("video_avatar_url", "").strip()
        tarjeta.google_maps_url = (request.POST.get("google_maps_url") or "").strip()
        tarjeta.youtube_url = (request.POST.get("youtube_url") or "").strip()
        if request.POST.get("reset_colores"):
            tarjeta.color_fondo_exterior = ""
            tarjeta.color_fondo_tarjeta = ""
            tarjeta.color_banner = ""
            tarjeta.color_fondo_inferior = ""
        else:
            c_ext = (request.POST.get("color_fondo_exterior") or "").strip()
            c_card = (request.POST.get("color_fondo_tarjeta") or "").strip()
            if c_ext:
                tarjeta.color_fondo_exterior = c_ext
            if c_card:
                tarjeta.color_fondo_tarjeta = c_card
            c_ban = (request.POST.get("color_banner") or "").strip()
            c_inf = (request.POST.get("color_fondo_inferior") or "").strip()
            if c_ban:
                tarjeta.color_banner = c_ban
            if c_inf:
                tarjeta.color_fondo_inferior = c_inf
        if request.POST.get("quitar_logo_base64"):
            tarjeta.logo_empresa_base64 = ""
        if request.POST.get("quitar_foto_base64"):
            tarjeta.foto_base64 = ""
        if request.POST.get("quitar_avatar_base64"):
            tarjeta.avatar_imagen_base64 = ""
        if request.FILES.get("logo_empresa_file"):
            tarjeta.logo_empresa_base64 = _guardar_imagen_b64(request.FILES.get("logo_empresa_file"))
        if request.FILES.get("foto_file"):
            tarjeta.foto_base64 = _guardar_imagen_b64(request.FILES.get("foto_file"))
        if request.FILES.get("avatar_imagen_file"):
            tarjeta.avatar_imagen_base64 = _guardar_imagen_b64(request.FILES.get("avatar_imagen_file"))
        tarjeta.avatar_dialogo = request.POST.get("avatar_dialogo", "").strip()
        # Propuesta de valor, métricas y servicios comerciales
        tarjeta.propuesta_valor = request.POST.get("propuesta_valor", "").strip()
        tarjeta.metrica_1 = request.POST.get("metrica_1", "").strip()
        tarjeta.metrica_2 = request.POST.get("metrica_2", "").strip()
        tarjeta.metrica_3 = request.POST.get("metrica_3", "").strip()

        tarjeta.servicio_1_titulo = request.POST.get("servicio_1_titulo", "").strip()
        tarjeta.servicio_1_desc = request.POST.get("servicio_1_desc", "").strip()
        tarjeta.servicio_2_titulo = request.POST.get("servicio_2_titulo", "").strip()
        tarjeta.servicio_2_desc = request.POST.get("servicio_2_desc", "").strip()
        tarjeta.servicio_3_titulo = request.POST.get("servicio_3_titulo", "").strip()
        tarjeta.servicio_3_desc = request.POST.get("servicio_3_desc", "").strip()

        tarjeta.save()
        guardado = True

    return render(request, "cliente_editar_tarjeta.html", {"t": tarjeta, "guardado": guardado})


# 8. PUBLICIDAD B2B: ADMIN Y CLIENTE
@login_required(login_url="/login/")
def admin_gestionar_publicidad(request, user_id):
    if not request.user.is_staff:
        return redirect("dashboard")

    cliente = get_object_or_404(User, id=user_id, is_staff=False)
    banner, _ = PublicidadBanner.objects.get_or_create(
        usuario=cliente,
        defaults={
            "titulo": f"Servicios de {cliente.username}",
            "fecha_vencimiento": timezone.localdate() + timedelta(days=30),
        },
    )

    if request.method == "POST":
        banner.habilitada = bool(request.POST.get("habilitada"))
        banner.ubicacion = request.POST.get("ubicacion", "estandar")
        banner.plan = request.POST.get("plan", "mensual")

        fecha_str = request.POST.get("fecha_vencimiento")
        if fecha_str:
            banner.fecha_vencimiento = datetime.strptime(fecha_str, "%Y-%m-%d").date()

        banner.titulo = request.POST.get("titulo", "")
        banner.texto = request.POST.get("texto", "")
        banner.texto_boton = request.POST.get("texto_boton", "Conocer más →")
        banner.enlace_destino = request.POST.get("enlace_destino", "")
        banner.usar_html_personalizado = bool(request.POST.get("usar_html_personalizado"))
        banner.codigo_html_personalizado = request.POST.get("codigo_html_personalizado", "")

        if request.FILES.get("imagen"):
            banner.imagen = request.FILES["imagen"]

        banner.save()
        return redirect("dashboard")

    return render(request, "admin_publicidad_form.html", {"cliente": cliente, "b": banner})


@login_required(login_url="/login/")
def admin_validar_pago_pub(request, pago_id, accion):
    if not request.user.is_staff:
        return redirect("dashboard")

    pago = get_object_or_404(ReportePagoPublicidad, id=pago_id)
    if accion == "aprobar" and pago.estado == "pendiente":
        pago.estado = "aprobado"
        pago.save()
        pago.publicidad.renovar_plan(pago.plan_solicitado)
    elif accion == "rechazar" and pago.estado == "pendiente":
        pago.estado = "rechazado"
        pago.save()

    return redirect("dashboard")


@login_required(login_url="/login/")
def cliente_editar_publicidad(request):
    banner = get_object_or_404(PublicidadBanner, usuario=request.user)
    if not banner.esta_activa or banner.usar_html_personalizado:
        return redirect("dashboard")

    guardado = False
    if request.method == "POST":
        banner.titulo = request.POST.get("titulo", banner.titulo)
        banner.texto = request.POST.get("texto", banner.texto)
        banner.texto_boton = request.POST.get("texto_boton", banner.texto_boton)
        banner.enlace_destino = request.POST.get("enlace_destino", banner.enlace_destino)
        if request.FILES.get("imagen"):
            banner.imagen = request.FILES["imagen"]
        banner.save()
        guardado = True

    return render(request, "cliente_editar_publicidad.html", {"b": banner, "guardado": guardado})


@login_required(login_url="/login/")
def cliente_reportar_pago_pub(request):
    banner = get_object_or_404(PublicidadBanner, usuario=request.user)
    if request.method == "POST":
        ReportePagoPublicidad.objects.create(
            publicidad=banner,
            plan_solicitado=request.POST.get("plan_solicitado", "mensual"),
            metodo_pago=request.POST.get("metodo_pago", ""),
            referencia=request.POST.get("referencia", ""),
            monto=request.POST.get("monto", ""),
            comprobante=request.FILES.get("comprobante"),
        )
    return redirect("dashboard")


@login_required(login_url="/login/")
def toggle_app_demo_web(request, pk):
    if not request.user.is_staff:
        return redirect("dashboard")
    app_demo = get_object_or_404(AppDemoRender, pk=pk)
    app_demo.visible_en_web = not app_demo.visible_en_web
    app_demo.save()
    return redirect("dashboard")


@login_required(login_url="/login/")
def evaluacion_proyectos_view(request, eval_id=None):
    if not request.user.is_staff:
        return redirect("dashboard")

    clientes = User.objects.filter(is_staff=False)
    evaluaciones = EvaluacionFactibilidad.objects.select_related("cliente").all()
    evaluacion_activa = (
        get_object_or_404(EvaluacionFactibilidad, id=eval_id)
        if eval_id
        else evaluaciones.first()
    )

    if request.method == "POST":
        accion = request.POST.get("accion")

        if accion == "guardar_evaluacion":
            cliente_obj = get_object_or_404(User, id=request.POST.get("cliente_id"))
            ev = EvaluacionFactibilidad.objects.create(
                cliente=cliente_obj,
                nombre_proyecto_propuesto=request.POST.get("nombre_proyecto_propuesto", "").strip(),
                notas_consultor=request.POST.get("notas_consultor", "").strip(),
                # Tecnología
                tec_red_estructurada=bool(request.POST.get("tec_red_estructurada")),
                tec_dominio_correos=bool(request.POST.get("tec_dominio_correos")),
                tec_seguridad_perimetral=bool(request.POST.get("tec_seguridad_perimetral")),
                tec_seguridad_logica=bool(request.POST.get("tec_seguridad_logica")),
                tec_servidores=bool(request.POST.get("tec_servidores")),
                tec_camaras_cctv=bool(request.POST.get("tec_camaras_cctv")),
                # Marketing
                mkt_sitio_web=bool(request.POST.get("mkt_sitio_web")),
                mkt_redes_identidad=bool(request.POST.get("mkt_redes_identidad")),
                mkt_crm_automatizacion=bool(request.POST.get("mkt_crm_automatizacion")),
                mkt_analitica_metricas=bool(request.POST.get("mkt_analitica_metricas")),
                # Organizacional
                org_roles_organigrama=bool(request.POST.get("org_roles_organigrama")),
                org_manuales_procesos=bool(request.POST.get("org_manuales_procesos")),
                org_continuidad_riesgos=bool(request.POST.get("org_continuidad_riesgos")),
                org_kpis_gestion=bool(request.POST.get("org_kpis_gestion")),
            )
            return redirect("evaluacion_proyecto_detalle", eval_id=ev.id)

        elif accion == "convertir_a_proyecto" and evaluacion_activa:
            diag = evaluacion_activa.diagnostico_ia
            todas_brechas = diag["fase1"] + diag["fase2"] + diag["fase3"]
            Proyecto.objects.create(
                titulo=evaluacion_activa.nombre_proyecto_propuesto,
                cliente=evaluacion_activa.cliente.username,
                cliente_usuario=evaluacion_activa.cliente,
                problema_detectado=diag["resumen"],
                resultado_obtenido=f"Proyección de madurez: de {evaluacion_activa.madurez_global}% a {diag['proyeccion_objetivo']}%. Fases: {len(todas_brechas)} mejoras clave.",
                descripcion=" | ".join(todas_brechas[:5]) or "Optimización integral de infraestructura y procesos.",
                estado="En progreso",
                progreso=15,
                tecnologias="Infraestructura, Ciberseguridad, Procesos, Marketing Digital",
                visible_en_web=False,
            )
            return redirect("dashboard")

    return render(request, "evaluacion_factibilidad.html", {
        "clientes": clientes,
        "evaluaciones": evaluaciones,
        "ev": evaluacion_activa,
    })


@login_required(login_url="/login/")
def creador_publicidad_view(request):
    if not request.user.is_staff:
        return redirect("dashboard")
    from .models import PublicacionMarketing
    pub = None
    pub_id = request.GET.get("pub_id")
    if pub_id and str(pub_id).isdigit():
        pub = PublicacionMarketing.objects.filter(id=int(pub_id)).first()
    return render(request, "creador_publicidad.html", {"pub": pub})


@login_required(login_url="/login/")
def api_mejorar_copy(request):
    import json
    if request.method != "POST":
        return JsonResponse({"error": "M?todo no permitido"}, status=405)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        payload = {}

    titulo = (payload.get("titulo") or "Soluciones tecnol?gicas a tu medida").strip()
    texto = (payload.get("texto") or "Optimizamos tus procesos y protegemos tu operaci?n.").strip()
    cta = (payload.get("cta") or "Escr?benos por WhatsApp").strip()
    tono = payload.get("tono", "venta")

    if tono == "urgencia":
        new_titulo = f"?Aprovecha hoy! {titulo}" if not titulo.startswith("?") else titulo
        new_texto = f"Cupos limitados esta semana. {texto}"
        new_cta = "Solicitar ahora por WhatsApp"
        caption = (
            f"?? {new_titulo}\n\n"
            f"{new_texto}\n\n"
            f"? No dejes pasar esta oportunidad. Da el siguiente paso hoy mismo.\n"
            f"?? {new_cta}\n\n"
            f"#Tecnologia #Oferta #Negocios #SolucionesHC #WhatsApp"
        )
    elif tono == "autoridad":
        new_titulo = f"{titulo.rstrip('.')}: est?ndar profesional"
        new_texto = f"Respaldo t?cnico real para empresas exigentes. {texto}"
        new_cta = "Agendar asesor?a ejecutiva"
        caption = (
            f"?? {new_titulo}\n\n"
            f"{new_texto}\n\n"
            f"Trabajamos con metodolog?a comprobada para garantizar continuidad, seguridad y resultados medibles.\n"
            f"?? {new_cta}\n\n"
            f"#Innovacion #Empresas #Consultoria #Ciberseguridad #SolucionesHC"
        )
    elif tono == "whatsapp":
        new_titulo = f"?Listo para mejorar? {titulo}"
        new_texto = f"Te ayudamos paso a paso, sin complicaciones. {texto}"
        new_cta = "Resp?ndenos este estado"
        caption = (
            f"?? ?Hola! {titulo}\n\n"
            f"{texto}\n\n"
            f"?? Si te interesa conocer m?s, resp?ndenos este mensaje y te asesoramos en minutos.\n"
            f"#SolucionesHC #AtencionDirecta #Servicios"
        )
    else:
        new_titulo = f"Impulsa tus resultados: {titulo}" if len(titulo) < 42 else titulo
        new_texto = f"Ahorra tiempo y vende m?s. {texto}"
        new_cta = "Cotiza gratis por WhatsApp"
        caption = (
            f"? {new_titulo}\n\n"
            f"{new_texto}\n\n"
            f"? Atenci?n personalizada\n"
            f"? Soluciones adaptadas a tu presupuesto\n\n"
            f"?? {new_cta}\n\n"
            f"#Emprendimiento #Negocios #Tecnologia #SolucionesHC #MarketingDigital"
        )

    return JsonResponse({
        "titulo": new_titulo[:90],
        "texto": new_texto[:220],
        "cta": new_cta[:40],
        "caption": caption,
    })


@login_required(login_url="/login/")
def marketing_panel_view(request):
    if not request.user.is_staff:
        return redirect("dashboard")

    from .models import PublicacionMarketing
    mensaje = ""

    if request.method == "POST":
        accion = request.POST.get("accion", "")
        if accion == "crear_publicacion":
            PublicacionMarketing.objects.create(
                titulo=request.POST.get("titulo", "Nueva publicaci?n").strip(),
                pilar=request.POST.get("pilar", "Venta"),
                red_social=request.POST.get("red_social", "Instagram"),
                fecha_publicacion=request.POST.get("fecha_publicacion") or None,
                hora_publicacion=request.POST.get("hora_publicacion") or None,
                copy_texto=request.POST.get("copy_texto", "").strip(),
                formato=request.POST.get("formato", "1080x1080").strip(),
                estado=request.POST.get("estado", "Idea"),
                notas_seguimiento=request.POST.get("notas_seguimiento", "").strip(),
            )
            return redirect("marketing_panel")

        elif accion == "actualizar_seguimiento":
            pub = PublicacionMarketing.objects.filter(id=request.POST.get("pub_id")).first()
            if pub:
                pub.estado = request.POST.get("estado", pub.estado)
                pub.red_social = request.POST.get("red_social", pub.red_social)
                pub.fecha_publicacion = request.POST.get("fecha_publicacion") or None
                pub.hora_publicacion = request.POST.get("hora_publicacion") or None
                pub.copy_texto = request.POST.get("copy_texto", pub.copy_texto).strip()
                pub.alcance = int(request.POST.get("alcance") or 0)
                pub.interacciones = int(request.POST.get("interacciones") or 0)
                pub.clics_whatsapp = int(request.POST.get("clics_whatsapp") or 0)
                pub.notas_seguimiento = request.POST.get("notas_seguimiento", "").strip()
                pub.save()
                mensaje = "Seguimiento actualizado correctamente."

    estado_filtro = request.GET.get("estado", "").strip()
    red_filtro = request.GET.get("red", "").strip()
    pubs = PublicacionMarketing.objects.all()
    if estado_filtro:
        pubs = pubs.filter(estado=estado_filtro)
    if red_filtro:
        pubs = pubs.filter(red_social=red_filtro)

    todas = PublicacionMarketing.objects.all()
    resumen = {
        "total": todas.count(),
        "programadas": todas.filter(estado="Programada").count(),
        "publicadas": todas.filter(estado="Publicada").count(),
        "alcance_total": sum(x.alcance for x in todas),
        "interacciones_total": sum(x.interacciones for x in todas),
        "leads_wa": sum(x.clics_whatsapp for x in todas),
    }

    return render(request, "marketing_panel.html", {
        "publicaciones": pubs,
        "resumen": resumen,
        "estado_filtro": estado_filtro,
        "red_filtro": red_filtro,
        "mensaje": mensaje,
    })


@login_required(login_url="/login/")
def api_guardar_publicacion_marketing(request):
    import json
    from .models import PublicacionMarketing

    if not request.user.is_staff or request.method != "POST":
        return JsonResponse({"error": "No autorizado"}, status=403)

    try:
        data = json.loads(request.body.decode("utf-8"))
        pub_id = data.get("pub_id")
        if pub_id and str(pub_id).isdigit():
            pub = PublicacionMarketing.objects.filter(id=int(pub_id)).first()
            if pub:
                pub.titulo = (data.get("titulo") or pub.titulo).strip()[:160]
                pub.pilar = data.get("pilar") or pub.pilar
                pub.red_social = data.get("red_social") or pub.red_social
                pub.fecha_publicacion = data.get("fecha_publicacion") or pub.fecha_publicacion
                pub.hora_publicacion = data.get("hora_publicacion") or pub.hora_publicacion
                pub.copy_texto = (data.get("copy_texto") or pub.copy_texto).strip()
                pub.formato = (data.get("formato") or pub.formato).strip()
                if data.get("imagen_base64"):
                    pub.imagen_base64 = data.get("imagen_base64").strip()
                pub.save()
                return JsonResponse({"ok": True, "id": pub.id, "updated": True})

        pub = PublicacionMarketing.objects.create(
            titulo=(data.get("titulo") or "Dise?o desde Estudio").strip()[:160],
            pilar=data.get("pilar", "Venta"),
            red_social=data.get("red_social", "Instagram"),
            fecha_publicacion=data.get("fecha_publicacion") or None,
            hora_publicacion=data.get("hora_publicacion") or None,
            copy_texto=(data.get("copy_texto") or "").strip(),
            formato=(data.get("formato") or "1080x1080").strip(),
            imagen_base64=(data.get("imagen_base64") or "").strip(),
            estado=data.get("estado", "Programada"),
        )
        return JsonResponse({"ok": True, "id": pub.id, "updated": False})
    except Exception as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)


@login_required(login_url="/login/")
def eliminar_publicacion_marketing(request, pub_id):
    if not request.user.is_staff:
        return redirect("dashboard")
    from .models import PublicacionMarketing
    PublicacionMarketing.objects.filter(id=pub_id).delete()
    return redirect("marketing_panel")


@login_required(login_url="/login/")
def cambiar_estado_publicacion(request, pub_id):
    if not request.user.is_staff:
        return redirect("dashboard")
    from .models import PublicacionMarketing
    pub = PublicacionMarketing.objects.filter(id=pub_id).first()
    if pub:
        pub.estado = "Programada" if pub.estado == "Publicada" else "Publicada"
        pub.save(update_fields=["estado"])
    return redirect("marketing_panel")


@login_required(login_url="/login/")
def crear_cliente_portafolio(request):
    if not request.user.is_staff or request.method != "POST":
        return redirect("dashboard")
    import base64
    from .models import ClientePortafolio

    nombre = (request.POST.get("cliente_nombre") or "").strip()
    url_web = (request.POST.get("cliente_url") or "").strip()
    if url_web and not url_web.startswith(("http://", "https://")):
        url_web = "https://" + url_web
    visible = bool(request.POST.get("cliente_visible_en_web"))
    logo_b64 = ""
    archivo = request.FILES.get("cliente_logo")
    if archivo:
        contenido = archivo.read()
        mime = archivo.content_type or "image/png"
        logo_b64 = f"data:{mime};base64,{base64.b64encode(contenido).decode('utf-8')}"

    if nombre:
        ClientePortafolio.objects.create(
            nombre=nombre,
            url=url_web,
            logo_base64=logo_b64,
            visible_en_web=visible,
        )
    return redirect("dashboard")


@login_required(login_url="/login/")
def toggle_cliente_portafolio_web(request, cliente_id):
    if not request.user.is_staff:
        return redirect("dashboard")
    from .models import ClientePortafolio
    c = ClientePortafolio.objects.filter(id=cliente_id).first()
    if c:
        c.visible_en_web = not c.visible_en_web
        c.save(update_fields=["visible_en_web"])
    return redirect("dashboard")


@login_required(login_url="/login/")
def eliminar_cliente_portafolio(request, cliente_id):
    if not request.user.is_staff:
        return redirect("dashboard")
    from .models import ClientePortafolio
    ClientePortafolio.objects.filter(id=cliente_id).delete()
    return redirect("dashboard")


def api_clientes_portafolio(request):
    from .models import ClientePortafolio
    clientes = ClientePortafolio.objects.filter(visible_en_web=True)
    data = [
        {
            "id": c.id,
            "nombre": c.nombre,
            "logo": c.logo_base64,
            "url": c.url or "",
        }
        for c in clientes
    ]
    response = JsonResponse(data, safe=False)
    response["Access-Control-Allow-Origin"] = "*"
    response["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    response["Access-Control-Allow-Headers"] = "Content-Type"
    return response


@login_required(login_url="/login/")
def editar_cliente_portafolio(request, cliente_id):
    if not request.user.is_staff or request.method != "POST":
        return redirect("dashboard")
    import base64
    from .models import ClientePortafolio

    c = ClientePortafolio.objects.filter(id=cliente_id).first()
    if c:
        nombre = (request.POST.get("cliente_nombre") or "").strip()
        if nombre:
            c.nombre = nombre
        url_web = (request.POST.get("cliente_url") or "").strip()
        if url_web and not url_web.startswith(("http://", "https://")):
            url_web = "https://" + url_web
        c.url = url_web
        c.visible_en_web = bool(request.POST.get("cliente_visible_en_web"))
        archivo = request.FILES.get("cliente_logo")
        if archivo:
            contenido = archivo.read()
            mime = archivo.content_type or "image/png"
            c.logo_base64 = f"data:{mime};base64,{base64.b64encode(contenido).decode('utf-8')}"
        c.save()
    return redirect("dashboard")


from django.contrib.auth.decorators import login_required, user_passes_test
from django.utils import timezone
from django.db.models import Q
from .models import PublicidadPortal

def _es_admin_portal(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)

@login_required
@user_passes_test(_es_admin_portal)
def admin_publicidad_portal(request):
    edit_id = request.GET.get("editar") or request.POST.get("anuncio_id")
    anuncio_edit = PublicidadPortal.objects.filter(id=edit_id).first() if (edit_id and str(edit_id).isdigit()) else None

    if request.method == "POST":
        accion = request.POST.get("accion", "guardar")

        if accion == "eliminar":
            del_id = request.POST.get("anuncio_id")
            if del_id and str(del_id).isdigit():
                PublicidadPortal.objects.filter(id=del_id).delete()
            return redirect("admin_publicidad_portal")

        if accion == "toggle":
            tog_id = request.POST.get("anuncio_id")
            obj = PublicidadPortal.objects.filter(id=tog_id).first() if (tog_id and str(tog_id).isdigit()) else None
            if obj:
                obj.activo = not obj.activo
                obj.save()
            return redirect("admin_publicidad_portal")

        # Crear nuevo o actualizar existente
        anuncio = anuncio_edit if anuncio_edit else PublicidadPortal()
        anuncio.activo = bool(request.POST.get("activo"))
        anuncio.ubicacion = (request.POST.get("ubicacion") or "superior").strip()
        anuncio.titulo = (request.POST.get("titulo") or "").strip()
        anuncio.texto_promocional = (request.POST.get("texto_promocional") or "").strip()
        anuncio.texto_boton = (request.POST.get("texto_boton") or "Conocer m?s ?").strip()

        enlace = (request.POST.get("enlace_destino") or "").strip()
        if enlace and not enlace.startswith(("http://", "https://")):
            enlace = "https://" + enlace
        anuncio.enlace_destino = enlace

        fecha_str = (request.POST.get("fecha_vencimiento") or "").strip()
        anuncio.fecha_vencimiento = fecha_str if fecha_str else None

        anuncio.usar_html_personalizado = bool(request.POST.get("usar_html_personalizado"))
        anuncio.codigo_html_personalizado = (request.POST.get("codigo_html_personalizado") or "").strip()

        if request.POST.get("quitar_imagen"):
            anuncio.imagen_base64 = ""
        if request.FILES.get("imagen_banner"):
            archivo = request.FILES["imagen_banner"]
            import base64
            mime = archivo.content_type or "image/png"
            anuncio.imagen_base64 = f"data:{mime};base64,{base64.b64encode(archivo.read()).decode('utf-8')}"

        anuncio.save()
        return redirect("admin_publicidad_portal")

    anuncios = list(PublicidadPortal.objects.all().order_by("-creado_en"))
    hoy = timezone.now().date()
    for a in anuncios:
        a.dias_restantes = (a.fecha_vencimiento - hoy).days if a.fecha_vencimiento else None

    return render(request, "admin_publicidad_portal.html", {
        "anuncio": anuncio_edit,
        "anuncios": anuncios,
        "hoy": hoy,
    })


def editar_app_demo(request, pk):
    if not request.user.is_staff:
        return redirect("dashboard")
    app_demo = get_object_or_404(AppDemoRender, pk=pk)
    if request.method == "POST":
        app_demo.nombre = request.POST.get("app_nombre", app_demo.nombre).strip()
        app_demo.url = request.POST.get("app_url", "").strip()
        app_demo.video_url = request.POST.get("app_video_url", "").strip()
        app_demo.imagen_url = request.POST.get("app_imagen_url", "").strip()
        app_demo.categoria = request.POST.get("app_categoria", "SaaS / Software").strip() or "SaaS / Software"
        app_demo.descripcion = request.POST.get("app_descripcion", "").strip()
        app_demo.credenciales_demo = request.POST.get("app_credenciales", "").strip()
        app_demo.visible_en_web = request.POST.get("app_visible") == "on"
        app_demo.mostrar_url_en_web = request.POST.get("app_mostrar_url") == "on"
        orden_raw = request.POST.get("app_orden", "").strip()
        if orden_raw.isdigit():
            app_demo.orden = max(1, int(orden_raw))
        app_demo.save()
    return redirect("dashboard")


def mover_app_demo(request, pk, direccion):
    if not request.user.is_staff:
        return redirect("dashboard")
    apps = list(AppDemoRender.objects.all().order_by("orden", "id"))
    # Normalizar orden secuencial 1..N
    for i, a in enumerate(apps, start=1):
        if a.orden != i:
            a.orden = i
            a.save(update_fields=["orden"])

    idx = next((i for i, a in enumerate(apps) if a.pk == pk), None)
    if idx is None:
        return redirect("dashboard")

    if direccion == "izq" and idx > 0:
        apps[idx], apps[idx - 1] = apps[idx - 1], apps[idx]
    elif direccion == "der" and idx < len(apps) - 1:
        apps[idx], apps[idx + 1] = apps[idx + 1], apps[idx]
    elif direccion == "primero" and idx > 0:
        item = apps.pop(idx)
        apps.insert(0, item)

    for i, a in enumerate(apps, start=1):
        if a.orden != i:
            a.orden = i
            a.save(update_fields=["orden"])
    return redirect("dashboard")


@xframe_options_sameorigin
def centro_actividades_view(request, cliente_id=None):
    if not request.user.is_staff:
        return redirect("dashboard")

    import json
    from datetime import date
    from decimal import Decimal, InvalidOperation
    from django.contrib.auth.models import User
    from .models import ActividadCliente, IniciativaProyecto

    clientes = User.objects.all().order_by("-is_staff", "username")
    cliente_sel = None
    if cliente_id:
        cliente_sel = get_object_or_404(User, pk=cliente_id)

    qs = ActividadCliente.objects.select_related("cliente", "proyecto").all()
    iniciativas_qs = IniciativaProyecto.objects.select_related("cliente").all()
    if cliente_sel:
        iniciativas_qs = iniciativas_qs.filter(cliente=cliente_sel)
    iniciativas = list(iniciativas_qs)
    if cliente_sel:
        qs = qs.filter(cliente=cliente_sel)

    actividades = list(qs.order_by("orden", "-creado"))
    hoy = date.today()

    abiertas = sum(1 for a in actividades if a.estado != "completado")
    completadas = sum(1 for a in actividades if a.estado == "completado")
    vencidas = sum(1 for a in actividades if a.estado != "completado" and a.fecha_limite and a.fecha_limite < hoy)
    con_proveedor = sum(1 for a in actividades if (a.proveedor or "").strip())
    pct_completadas = round((completadas / len(actividades)) * 100) if actividades else 0
    presupuesto_total = sum((a.presupuesto_usd or Decimal("0")) for a in actividades)

    etiquetas = sorted({(a.etiqueta or "General").strip() for a in actividades})

    data_json = []
    for a in actividades:
        hechos, total = a.checklist_resumen()
        data_json.append({
            "id": a.pk,
            "cliente_id": a.cliente_id,
            "cliente": a.cliente.username,
            "proyecto_id": a.proyecto_id or "",
            "proyecto_nombre": a.proyecto.nombre if a.proyecto else "",
            "codigo": a.codigo,
            "titulo": a.titulo,
            "descripcion": a.descripcion,
            "tipo": a.tipo,
            "etiqueta": a.etiqueta or "General",
            "prioridad": a.prioridad,
            "estado": a.estado,
            "responsable": a.responsable,
            "proveedor": a.proveedor,
            "estatus_cotizacion": a.estatus_cotizacion,
            "presupuesto_usd": float(a.presupuesto_usd or 0),
            "fecha_inicio": a.fecha_inicio.isoformat() if a.fecha_inicio else "",
            "fecha_limite": a.fecha_limite.isoformat() if a.fecha_limite else "",
            "asignado_a": a.asignado_a,
            "bloqueada_por": a.bloqueada_por,
            "motivo_bloqueo": a.motivo_bloqueo,
            "ubicacion_sala": a.ubicacion_sala,
            "equipo_ti": a.equipo_ti,
            "requiere_proveedor": bool(a.requiere_proveedor or (a.proveedor or "").strip()),
            "bitacora_texto": a.bitacora_texto,
            "evidencias_texto": a.evidencias_texto,
            "vencida": bool(a.estado != "completado" and a.fecha_limite and a.fecha_limite < hoy),
            "checklist_texto": a.checklist_texto,
            "checklist_done": hechos,
            "checklist_total": total,
            "comentarios_texto": a.comentarios_texto,
            "comentarios_count": len(a.comentarios_lista()),
        })

    return render(request, "centro_actividades.html", {
        "clientes": clientes,
        "cliente_sel": cliente_sel,
        "actividades": actividades,
        "actividades_json": json.dumps(data_json),
        "iniciativas": iniciativas,
        "iniciativas_json": json.dumps([
            {
                "id": p.pk,
                "nombre": p.nombre,
                "cliente_id": p.cliente_id,
                "cliente": p.cliente.username,
                "cliente_is_staff": p.cliente.is_staff,
                "estado_general": p.estado_general,
                "color": p.color or "#0ea5e9",
                "descripcion": p.descripcion or "",
            }
            for p in iniciativas
        ]),
        "etiquetas": etiquetas,
        "kpis": {
            "abiertas": abiertas,
            "vencidas": vencidas,
            "con_proveedor": con_proveedor,
            "pct_completadas": pct_completadas,
            "presupuesto_total": presupuesto_total,
        },
        "usuario_actual": request.user.username,
    })


def guardar_actividad_cliente(request, pk=None):
    if not request.user.is_staff:
        return redirect("dashboard")

    from decimal import Decimal, InvalidOperation
    from django.contrib.auth.models import User
    from .models import ActividadCliente

    if request.method == "POST":
        if pk:
            act = get_object_or_404(ActividadCliente, pk=pk)
        else:
            act = ActividadCliente()

        cid = request.POST.get("cliente_id")
        if cid:
            act.cliente = get_object_or_404(User, pk=int(cid))
        pid = (request.POST.get("proyecto_id") or "").strip()
        act.proyecto_id = int(pid) if pid.isdigit() else None
        act.titulo = request.POST.get("titulo", "").strip()
        act.descripcion = request.POST.get("descripcion", "").strip()
        act.tipo = request.POST.get("tipo", "REQ").strip() or "REQ"
        act.etiqueta = request.POST.get("etiqueta", "General").strip() or "General"
        act.prioridad = request.POST.get("prioridad", "media").strip() or "media"
        act.estado = request.POST.get("estado", "pendiente").strip() or "pendiente"
        act.responsable = request.POST.get("responsable", "sistemas").strip()
        act.proveedor = request.POST.get("proveedor", "").strip()
        act.estatus_cotizacion = request.POST.get("estatus_cotizacion", "Por cotizar").strip()
        raw_p = (request.POST.get("presupuesto_usd") or "0").strip().replace(",", ".")
        try:
            act.presupuesto_usd = Decimal(raw_p)
        except InvalidOperation:
            act.presupuesto_usd = Decimal("0")
        fi = request.POST.get("fecha_inicio", "").strip()
        act.fecha_inicio = fi if fi else None
        fl = request.POST.get("fecha_limite", "").strip()
        act.fecha_limite = fl if fl else None
        act.asignado_a = request.POST.get("asignado_a", "").strip()
        act.bloqueada_por = request.POST.get("bloqueada_por", "").strip()
        act.motivo_bloqueo = request.POST.get("motivo_bloqueo", "").strip()
        act.ubicacion_sala = request.POST.get("ubicacion_sala", "").strip()
        act.equipo_ti = request.POST.get("equipo_ti", "").strip()
        act.requiere_proveedor = request.POST.get("requiere_proveedor") == "on"
        act.evidencias_texto = request.POST.get("evidencias_texto", "")
        from datetime import datetime
        sello = datetime.now().strftime("%d/%m/%Y %H:%M")
        accion = "Actualiz? la tarjeta" if pk else "Cre? la tarjeta"
        linea_bit = f"{sello} ? {request.user.username} ? {accion} ({act.estado})"
        prev_bit = (act.bitacora_texto or "").strip()
        act.bitacora_texto = (linea_bit + chr(10) + prev_bit).strip()
        act.checklist_texto = request.POST.get("checklist_texto", "")
        act.comentarios_texto = request.POST.get("comentarios_texto", "")
        act.save()

        next_url = request.POST.get("next", "")
        if next_url:
            return redirect(next_url)
    return redirect("centro_actividades")


def mover_actividad_estado(request, pk):
    if not request.user.is_staff:
        return JsonResponse({"ok": False}, status=403)
    from .models import ActividadCliente
    import json
    if request.method == "POST":
        act = get_object_or_404(ActividadCliente, pk=pk)
        body = json.loads(request.body.decode("utf-8") or "{}")
        nuevo_estado = body.get("estado", "")
        if nuevo_estado in {"pendiente", "en_proceso", "en_revision", "bloqueado", "completado"}:
            act.estado = nuevo_estado
            act.save(update_fields=["estado", "actualizado"])
            return JsonResponse({"ok": True, "estado": act.estado})
    return JsonResponse({"ok": False}, status=400)


def eliminar_actividad_cliente(request, pk):
    if not request.user.is_staff:
        return redirect("dashboard")
    from .models import ActividadCliente
    act = get_object_or_404(ActividadCliente, pk=pk)
    cid = act.cliente_id
    act.delete()
    if request.GET.get("scope") == "cliente":
        return redirect("centro_actividades_cliente", cliente_id=cid)
    return redirect("centro_actividades")


def guardar_iniciativa_proyecto(request, pk=None):
    if not request.user.is_staff:
        return redirect("dashboard")
    from django.contrib.auth.models import User
    from .models import IniciativaProyecto
    if request.method == "POST":
        ini = get_object_or_404(IniciativaProyecto, pk=pk) if pk else IniciativaProyecto()
        cid = request.POST.get("cliente_id")
        if cid:
            ini.cliente = get_object_or_404(User, pk=int(cid))
        ini.nombre = request.POST.get("nombre", "").strip()
        ini.estado_general = request.POST.get("estado_general", "en_proceso").strip() or "en_proceso"
        ini.color = request.POST.get("color", "#0ea5e9").strip() or "#0ea5e9"
        ini.descripcion = request.POST.get("descripcion", "").strip()
        if ini.nombre:
            ini.save()
        next_url = request.POST.get("next", "")
        if next_url:
            return redirect(next_url)
    return redirect("centro_actividades")


def eliminar_iniciativa_proyecto(request, pk):
    if not request.user.is_staff:
        return redirect("dashboard")
    from .models import IniciativaProyecto
    ini = get_object_or_404(IniciativaProyecto, pk=pk)
    ini.delete()
    return redirect(request.GET.get("next") or "centro_actividades")


def _obtener_nombre_tarjeta(t):
    for campo in (
        "nombre_completo", "nombre", "nombre_mostrar", "titulo",
        "razon_social", "empresa", "alias", "slug",
    ):
        val = getattr(t, campo, None)
        if isinstance(val, str) and val.strip():
            return val.strip()
    user = getattr(t, "user", None) or getattr(t, "usuario", None) or getattr(t, "cliente", None)
    if user:
        full = (getattr(user, "get_full_name", lambda: "")() or "").strip()
        if full:
            return full
        if getattr(user, "username", ""):
            return user.username.strip()
    return "Tarjeta Digital"


def _obtener_iniciales(nombre):
    partes = [p for p in (nombre or "").split() if p]
    if len(partes) >= 2:
        return (partes[0][0] + partes[1][0]).upper()
    if partes:
        return partes[0][:2].upper()
    return "TD"


def _buscar_tarjeta_pwa(slug):
    from django.shortcuts import get_object_or_404
    from .models import TarjetaDigital
    if hasattr(TarjetaDigital, "slug") and not str(slug).isdigit():
        return get_object_or_404(TarjetaDigital, slug=slug)
    return get_object_or_404(TarjetaDigital, pk=slug)


def tarjeta_manifest_view(request, slug):
    from django.http import JsonResponse
    t = _buscar_tarjeta_pwa(slug)

    nombre = _obtener_nombre_tarjeta(t)
    # Nombre corto legible sin cortar a mitad de "Tarjeta Digital"
    partes = nombre.split()
    nombre_corto = nombre if len(nombre) <= 15 else (partes[0][:15] if partes else nombre[:15])

    icon_192 = request.build_absolute_uri(f"/tarjeta/{slug}/icon-192.png")
    icon_512 = request.build_absolute_uri(f"/tarjeta/{slug}/icon-512.png")
    icons = [
        {"src": icon_192, "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": icon_512, "sizes": "512x512", "type": "image/png", "purpose": "any"},
    ]

    start_url = request.GET.get("start") or request.META.get("HTTP_REFERER") or f"/card/{slug}/"

    data = {
        "name": nombre,
        "short_name": nombre_corto,
        "description": f"Tarjeta digital de {nombre}",
        "start_url": start_url,
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#060d1a",
        "theme_color": "#0ea5e9",
        "icons": icons,
    }
    resp = JsonResponse(data, content_type="application/manifest+json")
    resp["Cache-Control"] = "no-cache"
    return resp


def tarjeta_sw_view(request):
    from django.http import HttpResponse
    js = """
self.addEventListener('install', (e) => { self.skipWaiting(); });
self.addEventListener('activate', (e) => { e.waitUntil(clients.claim()); });
self.addEventListener('fetch', (e) => { e.respondWith(fetch(e.request)); });
"""
    return HttpResponse(js.strip(), content_type="application/javascript")


def tarjeta_icon_view(request, slug, size=192):
    from io import BytesIO
    from urllib.request import urlopen
    from django.http import HttpResponse
    from PIL import Image, ImageDraw, ImageFont, ImageOps

    size = 512 if int(size) >= 512 else 192
    t = _buscar_tarjeta_pwa(slug)

    # 1. Intentar cargar la imagen real (ImageField/FileField o URL)
    for campo in ("avatar_imagen", "foto", "imagen", "logo", "avatar", "foto_url", "avatar_url", "logo_url"):
        val = getattr(t, campo, None)
        if not val:
            continue
        # Archivo local
        try:
            if hasattr(val, "path"):
                img = Image.open(val.path).convert("RGBA")
                img = ImageOps.fit(img, (size, size), method=Image.Resampling.LANCZOS)
                buf = BytesIO()
                img.save(buf, format="PNG")
                return HttpResponse(buf.getvalue(), content_type="image/png")
        except Exception:
            pass
        # URL remota (Cloudinary, media externa, etc.)
        try:
            url = val.url if hasattr(val, "url") else (str(val) if str(val).startswith("http") else "")
            if url:
                if url.startswith("/"):
                    url = request.build_absolute_uri(url)
                with urlopen(url, timeout=6) as r:
                    img = Image.open(BytesIO(r.read())).convert("RGBA")
                    img = ImageOps.fit(img, (size, size), method=Image.Resampling.LANCZOS)
                    buf = BytesIO()
                    img.save(buf, format="PNG")
                    return HttpResponse(buf.getvalue(), content_type="image/png")
        except Exception:
            pass

    # 2. Si no hay foto, generar icono con las iniciales reales de la persona
    nombre = _obtener_nombre_tarjeta(t)
    iniciales = _obtener_iniciales(nombre)

    img = Image.new("RGBA", (size, size), (6, 13, 26, 255))
    draw = ImageDraw.Draw(img)
    pad = int(size * 0.06)
    draw.ellipse([pad, pad, size - pad, size - pad], fill=(245, 158, 11, 255))
    inner = int(size * 0.12)
    draw.ellipse([inner, inner, size - inner, size - inner], fill=(15, 23, 42, 255))

    font_size = int(size * 0.38)
    font = None
    for ruta_fuente in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ):
        try:
            font = ImageFont.truetype(ruta_fuente, font_size)
            break
        except Exception:
            pass
    if font is None:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), iniciales, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (size - tw) / 2 - bbox[0]
    ty = (size - th) / 2 - bbox[1]
    draw.text((tx, ty), iniciales, fill=(56, 189, 248, 255), font=font)

    buf = BytesIO()
    img.save(buf, format="PNG")
    return HttpResponse(buf.getvalue(), content_type="image/png")
