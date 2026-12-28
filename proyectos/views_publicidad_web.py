import base64
from datetime import datetime
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.utils import timezone
from .models import PublicidadWeb


def _es_admin(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def _archivo_a_base64(archivo):
    if not archivo:
        return ""
    mime = archivo.content_type or "image/png"
    data = base64.b64encode(archivo.read()).decode("utf-8")
    return f"data:{mime};base64,{data}"


def _parse_fecha(valor):
    try:
        return datetime.strptime((valor or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def _estado_publicidad(pub, hoy):
    if not pub.activo:
        return "oculta", "Oculta"
    if hoy < pub.fecha_inicio:
        return "programada", "Programada"
    if hoy > pub.fecha_fin:
        return "vencida", "Vencida"
    return "activa", "Activa"


@login_required
@user_passes_test(_es_admin)
def publicidad_web_admin_view(request):
    hoy = timezone.localdate()
    editar_id = request.GET.get("editar")
    editar = PublicidadWeb.objects.filter(pk=editar_id).first() if editar_id else None

    if request.method == "POST":
        accion = request.POST.get("accion")

        if accion == "guardar":
            pid = request.POST.get("pub_id")
            pub = get_object_or_404(PublicidadWeb, pk=pid) if pid else PublicidadWeb()

            titulo = request.POST.get("titulo", "").strip()
            f_ini = _parse_fecha(request.POST.get("fecha_inicio"))
            f_fin = _parse_fecha(request.POST.get("fecha_fin"))

            if not titulo or not f_ini or not f_fin:
                messages.error(request, "Completa el titulo, la fecha de inicio y la fecha de fin.")
                return redirect("/publicidad-web-admin/")
            if f_fin < f_ini:
                messages.error(request, "La fecha de fin no puede ser anterior a la fecha de inicio.")
                return redirect("/publicidad-web-admin/")

            pub.titulo = titulo
            pub.tipo_media = request.POST.get("tipo_media", "imagen")
            pub.video_url = request.POST.get("video_url", "").strip()
            pub.url_destino = request.POST.get("url_destino", "").strip()
            pub.texto_boton = request.POST.get("texto_boton", "Ver mas").strip() or "Ver mas"
            pub.fecha_inicio = f_ini
            pub.fecha_fin = f_fin
            try:
                pub.orden = int(request.POST.get("orden", "0") or "0")
            except ValueError:
                pub.orden = 0
            pub.mostrar_banner_inicio = request.POST.get("mostrar_banner_inicio") == "on"
            pub.mostrar_en_franja = request.POST.get("mostrar_en_franja") == "on"
            pub.activo = request.POST.get("activo") == "on"

            img = _archivo_a_base64(request.FILES.get("imagen"))
            if img:
                pub.imagen_base64 = img

            pub.save()
            messages.success(request, f"Publicidad '{pub.titulo}' guardada correctamente.")
            return redirect("/publicidad-web-admin/")

        elif accion == "toggle_activo":
            pub = get_object_or_404(PublicidadWeb, pk=request.POST.get("pub_id"))
            pub.activo = not pub.activo
            pub.save(update_fields=["activo"])
            messages.success(request, f"Estado actualizado para '{pub.titulo}'.")
            return redirect("/publicidad-web-admin/")

        elif accion == "eliminar":
            pub = get_object_or_404(PublicidadWeb, pk=request.POST.get("pub_id"))
            pub.delete()
            messages.success(request, "Publicidad eliminada.")
            return redirect("/publicidad-web-admin/")

    publicidades = list(PublicidadWeb.objects.all())
    for p in publicidades:
        p.estado_clave, p.estado_texto = _estado_publicidad(p, hoy)

    return render(request, "publicidad_web_admin.html", {
        "publicidades": publicidades,
        "editar": editar,
        "hoy": hoy.strftime("%Y-%m-%d"),
    })


def api_publicidad_web(request):
    hoy = timezone.localdate()
    qs = PublicidadWeb.objects.filter(
        activo=True,
        fecha_inicio__lte=hoy,
        fecha_fin__gte=hoy,
    ).order_by("orden", "-creado_en")

    data = [
        {
            "id": p.id,
            "titulo": p.titulo,
            "tipo_media": p.tipo_media,
            "imagen": p.imagen_base64 if p.tipo_media == "imagen" else "",
            "video_url": p.video_url if p.tipo_media == "video" else "",
            "url_destino": p.url_destino,
            "texto_boton": p.texto_boton,
            "fecha_inicio": p.fecha_inicio.isoformat(),
            "fecha_fin": p.fecha_fin.isoformat(),
            "mostrar_banner_inicio": p.mostrar_banner_inicio,
            "mostrar_en_franja": p.mostrar_en_franja,
            "orden": p.orden,
        }
        for p in qs
    ]
    resp = JsonResponse({"fecha_consulta": hoy.isoformat(), "publicidades": data})
    resp["Access-Control-Allow-Origin"] = "*"
    resp["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    return resp
