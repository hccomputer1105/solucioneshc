import base64
from decimal import Decimal, InvalidOperation
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.utils import timezone
from .models import RecursoDigital, OrdenDescarga, ConfiguracionPagos


def _es_admin(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def _archivo_a_base64(archivo):
    if not archivo:
        return ""
    mime = archivo.content_type or "image/png"
    data = base64.b64encode(archivo.read()).decode("utf-8")
    return f"data:{mime};base64,{data}"


def _obtener_config_pagos():
    config, _ = ConfiguracionPagos.objects.get_or_create(pk=1)
    return config

import json
import urllib.request
from datetime import timedelta


def _consultar_tasa_bcv():
    url = "https://ve.dolarapi.com/v1/dolares/oficial"
    req = urllib.request.Request(url, headers={"User-Agent": "SolucionesHC/1.0"})
    with urllib.request.urlopen(req, timeout=5) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    promedio = data.get("promedio")
    if promedio is None:
        return None
    tasa = Decimal(str(promedio)).quantize(Decimal("0.01"))
    return tasa if tasa > 0 else None


def _actualizar_tasa_bcv(config, forzar=False):
    ahora = timezone.now()
    necesita_update = (
        forzar
        or not config.tasa_bs_usd
        or config.tasa_bs_usd <= 0
        or not config.actualizado_en
        or (ahora - config.actualizado_en) > timedelta(hours=1)
    )
    if not necesita_update:
        return False, config.tasa_bs_usd
    try:
        nueva = _consultar_tasa_bcv()
        if nueva:
            config.tasa_bs_usd = nueva
            config.save(update_fields=["tasa_bs_usd", "actualizado_en"])
            return True, nueva
    except Exception:
        pass
    return False, config.tasa_bs_usd



@login_required
@user_passes_test(_es_admin)
def tienda_admin_view(request):
    config = _obtener_config_pagos()
    tab = request.GET.get("tab", "catalogo")
    editar_id = request.GET.get("editar")
    recurso_editar = RecursoDigital.objects.filter(pk=editar_id).first() if editar_id else None

    if request.method == "POST":
        accion = request.POST.get("accion")

        if accion == "guardar_recurso":
            rid = request.POST.get("recurso_id")
            if rid:
                rec = get_object_or_404(RecursoDigital, pk=rid)
            else:
                rec = RecursoDigital()
            rec.titulo = request.POST.get("titulo", "").strip()
            rec.categoria = request.POST.get("categoria", "partituras")
            rec.descripcion = request.POST.get("descripcion", "").strip()
            rec.tipo_cobro = request.POST.get("tipo_cobro", "venta")
            try:
                rec.precio_usd = Decimal(request.POST.get("precio_usd", "0") or "0")
            except InvalidOperation:
                rec.precio_usd = Decimal("0")
            rec.url_descarga_mega = request.POST.get("url_descarga_mega", "").strip()
            rec.mostrar_en_landing = request.POST.get("mostrar_en_landing") == "on"
            rec.activo = request.POST.get("activo") == "on"
            img = _archivo_a_base64(request.FILES.get("imagen"))
            if img:
                rec.imagen_base64 = img
            rec.save()
            messages.success(request, f"Recurso '{rec.titulo}' guardado correctamente.")
            return redirect("/tienda-admin/?tab=catalogo")

        elif accion == "toggle_landing":
            rec = get_object_or_404(RecursoDigital, pk=request.POST.get("recurso_id"))
            rec.mostrar_en_landing = not rec.mostrar_en_landing
            rec.save(update_fields=["mostrar_en_landing"])
            messages.success(request, f"Visibilidad actualizada para '{rec.titulo}'.")
            return redirect("/tienda-admin/?tab=catalogo")

        elif accion == "eliminar_recurso":
            rec = get_object_or_404(RecursoDigital, pk=request.POST.get("recurso_id"))
            rec.delete()
            messages.success(request, "Recurso eliminado.")
            return redirect("/tienda-admin/?tab=catalogo")

        elif accion == "aprobar_orden":
            orden = get_object_or_404(OrdenDescarga, pk=request.POST.get("orden_id"))
            orden.estado = "aprobado"
            orden.aprobado_en = timezone.now()
            orden.nota_admin = request.POST.get("nota_admin", "").strip()
            orden.save(update_fields=["estado", "aprobado_en", "nota_admin"])
            messages.success(request, f"Orden {orden.codigo} aprobada. Enlace MEGA liberado.")
            return redirect("/tienda-admin/?tab=ordenes")

        elif accion == "rechazar_orden":
            orden = get_object_or_404(OrdenDescarga, pk=request.POST.get("orden_id"))
            orden.estado = "rechazado"
            orden.nota_admin = request.POST.get("nota_admin", "").strip()
            orden.save(update_fields=["estado", "nota_admin"])
            messages.warning(request, f"Orden {orden.codigo} rechazada.")
            return redirect("/tienda-admin/?tab=ordenes")

        elif accion == "sincronizar_bcv":
            ok, tasa = _actualizar_tasa_bcv(config, forzar=True)
            if ok:
                messages.success(request, f"Tasa actualizada con el BCV: Bs. {tasa} por 1 USD.")
            else:
                messages.warning(request, "No se pudo consultar la API del BCV en este momento. Se mantiene la tasa actual.")
            return redirect("/tienda-admin/?tab=pagos")

        elif accion == "guardar_config":
            config.binance_id = request.POST.get("binance_id", "").strip()
            config.binance_correo = request.POST.get("binance_correo", "").strip()
            qr = _archivo_a_base64(request.FILES.get("binance_qr"))
            if qr:
                config.binance_qr_base64 = qr
            config.paypal_url = request.POST.get("paypal_url", "").strip()
            config.paypal_correo = request.POST.get("paypal_correo", "").strip()
            config.pago_movil_banco = request.POST.get("pago_movil_banco", "").strip()
            config.pago_movil_cedula = request.POST.get("pago_movil_cedula", "").strip()
            config.pago_movil_telefono = request.POST.get("pago_movil_telefono", "").strip()
            qr_pm = _archivo_a_base64(request.FILES.get("pago_movil_qr"))
            if qr_pm:
                config.pago_movil_qr_base64 = qr_pm
            config.whatsapp_admin = request.POST.get("whatsapp_admin", "").strip()
            try:
                config.tasa_bs_usd = Decimal(request.POST.get("tasa_bs_usd", "0") or "0")
            except InvalidOperation:
                config.tasa_bs_usd = Decimal("0")
            config.save()
            messages.success(request, "Datos de pago actualizados.")
            return redirect("/tienda-admin/?tab=pagos")

    recursos = RecursoDigital.objects.all()
    ordenes = OrdenDescarga.objects.select_related("recurso").all()
    pendientes_count = ordenes.filter(estado="pendiente").count()

    return render(request, "tienda_admin.html", {
        "tab": tab,
        "config": config,
        "recursos": recursos,
        "recurso_editar": recurso_editar,
        "ordenes": ordenes,
        "pendientes_count": pendientes_count,
    })


def descargas_landing_view(request):
    categoria = request.GET.get("cat", "").strip()
    recursos = RecursoDigital.objects.filter(activo=True, mostrar_en_landing=True)
    if categoria:
        recursos = recursos.filter(categoria=categoria)
    return render(request, "descargas_landing.html", {
        "recursos": recursos,
        "categoria_activa": categoria,
        "categorias": RecursoDigital.CATEGORIAS,
    })


def descargas_detalle_view(request, slug):
    recurso = get_object_or_404(RecursoDigital, slug=slug, activo=True)
    config = _obtener_config_pagos()
    _actualizar_tasa_bcv(config)
    monto_bs = None
    if config.tasa_bs_usd and recurso.precio_usd:
        monto_bs = (config.tasa_bs_usd * recurso.precio_usd).quantize(Decimal("0.01"))

    if request.method == "POST":
        nombre = request.POST.get("nombre_cliente", "").strip()
        referencia = request.POST.get("referencia_pago", "").strip()
        metodo = request.POST.get("metodo_pago", "pago_movil")
        if not nombre or not referencia:
            messages.error(request, "Debes indicar tu nombre y el número de referencia del pago.")
        else:
            orden = OrdenDescarga.objects.create(
                recurso=recurso,
                nombre_cliente=nombre,
                email_cliente=request.POST.get("email_cliente", "").strip(),
                whatsapp_cliente=request.POST.get("whatsapp_cliente", "").strip(),
                metodo_pago=metodo,
                monto_pagado=request.POST.get("monto_pagado", "").strip(),
                referencia_pago=referencia,
                banco_emisor=request.POST.get("banco_emisor", "").strip(),
                comprobante_base64=_archivo_a_base64(request.FILES.get("comprobante")),
            )
            return redirect("descargas_orden", token=orden.token)

    return render(request, "descargas_detalle.html", {
        "recurso": recurso,
        "config": config,
        "monto_bs": monto_bs,
    })


def descargas_orden_view(request, token):
    orden = get_object_or_404(OrdenDescarga.objects.select_related("recurso"), token=token)
    config = _obtener_config_pagos()
    return render(request, "descargas_orden.html", {
        "orden": orden,
        "config": config,
    })
