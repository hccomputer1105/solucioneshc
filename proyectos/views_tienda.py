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


import re
from urllib.parse import quote
from django.conf import settings
from django.core.mail import EmailMultiAlternatives


def _normalizar_wa(telefono):
    digitos = re.sub(r"\D", "", telefono or "")
    if not digitos:
        return ""
    # Venezuela: 04141234567 -> 584141234567
    if len(digitos) == 11 and digitos.startswith("0"):
        digitos = "58" + digitos[1:]
    elif len(digitos) == 10 and digitos.startswith("4"):
        digitos = "58" + digitos
    return digitos


def _construir_wa_urls(orden, request):
    url_orden = request.build_absolute_uri(f"/descargas/orden/{orden.token}/")
    tel = _normalizar_wa(orden.whatsapp_cliente)
    if not tel:
        return "", ""
    msg_rev = (
        f"Hola {orden.nombre_cliente}, tu solicitud en Soluciones HC esta siendo procesada.\n"
        f"Codigo: {orden.codigo}\n"
        f"Recurso: {orden.recurso.titulo}\n"
        f"Metodo: {orden.get_metodo_pago_display()}\n"
        f"Referencia: {orden.referencia_pago}\n"
        f"Puedes seguir el estado aqui: {url_orden}"
    )
    msg_ok = (
        f"Hola {orden.nombre_cliente}, tu pago ha sido APROBADO!\n"
        f"Codigo: {orden.codigo}\n"
        f"Recurso: {orden.recurso.titulo}\n"
        f"Abre tu pantalla de descarga aqui: {url_orden}\n"
        f"Enlace directo MEGA: {orden.recurso.url_descarga_mega}"
    )
    if orden.nota_admin:
        msg_ok += f"\nNota: {orden.nota_admin}"
    return (
        f"https://wa.me/{tel}?text={quote(msg_rev)}",
        f"https://wa.me/{tel}?text={quote(msg_ok)}",
    )


def _enviar_correo_aprobacion(orden, request):
    if not orden.email_cliente:
        return False, "El cliente no registro correo."
    if not getattr(settings, "EMAIL_HOST_USER", "") or not getattr(settings, "EMAIL_HOST_PASSWORD", ""):
        return False, "SMTP no configurado en Render (EMAIL_HOST_USER / EMAIL_HOST_PASSWORD)."
    url_orden = request.build_absolute_uri(f"/descargas/orden/{orden.token}/")
    asunto = f"Descarga lista: {orden.recurso.titulo} ({orden.codigo})"
    texto = (
        f"Hola {orden.nombre_cliente},\n\n"
        f"Tu pago ha sido validado.\n"
        f"Codigo: {orden.codigo}\n"
        f"Recurso: {orden.recurso.titulo}\n\n"
        f"Descarga desde MEGA: {orden.recurso.url_descarga_mega}\n"
        f"Pantalla de tu orden: {url_orden}\n"
    )
    nota_html = f"<p style='color:#94a3b8;font-size:13px;'>Nota: {orden.nota_admin}</p>" if orden.nota_admin else ""
    html = f"""
    <div style="background:#060b16;padding:24px;font-family:Arial,sans-serif;color:#f1f5f9;">
      <div style="max-width:520px;margin:0 auto;background:#0f172a;border:1px solid #1e293b;border-radius:14px;padding:24px;text-align:center;">
        <span style="display:inline-block;padding:4px 12px;border-radius:999px;background:#14532d;color:#86efac;font-size:12px;font-weight:bold;">PAGO VALIDADO</span>
        <h2 style="margin:12px 0 6px;color:#ffffff;">Tu descarga esta lista!</h2>
        <div style="font-size:19px;font-weight:bold;color:#38bdf8;letter-spacing:1px;margin:8px 0;">{orden.codigo}</div>
        <p style="color:#cbd5e1;font-size:14px;">Recurso: <strong>{orden.recurso.titulo}</strong></p>
        <a href="{orden.recurso.url_descarga_mega}" style="display:inline-block;margin:14px 6px;padding:12px 20px;border-radius:8px;background:#16a34a;color:#ffffff;text-decoration:none;font-weight:bold;">Descargar desde MEGA</a>
        <a href="{url_orden}" style="display:inline-block;margin:14px 6px;padding:12px 18px;border-radius:8px;background:#0284c7;color:#ffffff;text-decoration:none;font-weight:bold;">Ver pantalla de orden</a>
        {nota_html}
      </div>
    </div>
    """
    try:
        correo = EmailMultiAlternatives(asunto, texto, settings.DEFAULT_FROM_EMAIL, [orden.email_cliente])
        correo.attach_alternative(html, "text/html")
        correo.send(fail_silently=False)
        return True, "Correo enviado."
    except Exception as e:
        return False, f"Error enviando correo: {e}"


def _enmascarar(valor, visibles=4):
    s = (valor or "").strip()
    if not s:
        return "No configurado"
    if len(s) <= visibles:
        return "*" * len(s)
    return ("*" * (len(s) - visibles)) + s[-visibles:]


def _enmascarar_correo(valor):
    s = (valor or "").strip()
    if not s or "@" not in s:
        return _enmascarar(s, 3)
    usuario, dominio = s.split("@", 1)
    pref = usuario[:2] if len(usuario) >= 2 else usuario[:1]
    return f"{pref}***@{dominio}"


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
            enviado, info_correo = _enviar_correo_aprobacion(orden, request)
            if enviado:
                messages.success(request, f"Orden {orden.codigo} aprobada. Enlace MEGA liberado y correo enviado.")
            else:
                messages.success(request, f"Orden {orden.codigo} aprobada. Enlace MEGA liberado. ({info_correo})")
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

        elif accion == "reenviar_correo":
            orden = get_object_or_404(OrdenDescarga, pk=request.POST.get("orden_id"))
            enviado, info_correo = _enviar_correo_aprobacion(orden, request)
            if enviado:
                messages.success(request, f"Correo reenviado a {orden.email_cliente} ({orden.codigo}).")
            else:
                messages.warning(request, f"No se pudo reenviar el correo: {info_correo}")
            return redirect("/tienda-admin/?tab=ordenes")

        elif accion == "desbloquear_pagos":
            clave = request.POST.get("clave_admin", "")
            if request.user.check_password(clave):
                request.session["pagos_desbloqueado"] = True
                messages.success(request, "Configuracion de pagos desbloqueada para edicion.")
            else:
                messages.error(request, "Contrasena incorrecta. No se desbloqueo la configuracion.")
            return redirect("/tienda-admin/?tab=pagos")

        elif accion == "bloquear_pagos":
            request.session.pop("pagos_desbloqueado", None)
            messages.success(request, "Configuracion de pagos bloqueada nuevamente.")
            return redirect("/tienda-admin/?tab=pagos")

        elif accion == "guardar_config":
            if not request.session.get("pagos_desbloqueado"):
                messages.error(request, "Debes desbloquear la configuracion con tu contrasena para guardar cambios.")
                return redirect("/tienda-admin/?tab=pagos")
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
    ordenes = list(OrdenDescarga.objects.select_related("recurso").all())
    for o in ordenes:
        o.wa_revision_url, o.wa_aprobado_url = _construir_wa_urls(o, request)
    pendientes_count = sum(1 for o in ordenes if o.estado == "pendiente")

    pagos_desbloqueado = bool(request.session.get("pagos_desbloqueado"))
    config_masked = {
        "binance_id": _enmascarar(config.binance_id, 3),
        "binance_correo": _enmascarar_correo(config.binance_correo),
        "paypal_url": _enmascarar(config.paypal_url, 10),
        "paypal_correo": _enmascarar_correo(config.paypal_correo),
        "pago_movil_banco": config.pago_movil_banco or "No configurado",
        "pago_movil_cedula": _enmascarar(config.pago_movil_cedula, 3),
        "pago_movil_telefono": _enmascarar(config.pago_movil_telefono, 4),
        "whatsapp_admin": _enmascarar(config.whatsapp_admin, 4),
    }

    return render(request, "tienda_admin.html", {
        "tab": tab,
        "config": config,
        "config_masked": config_masked,
        "pagos_desbloqueado": pagos_desbloqueado,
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
        comprobante_b64 = _archivo_a_base64(request.FILES.get("comprobante"))
        ref_duplicada = OrdenDescarga.objects.filter(
            referencia_pago__iexact=referencia
        ).exclude(estado="rechazado").exists() if referencia else False
        comp_duplicado = OrdenDescarga.objects.filter(
            comprobante_base64=comprobante_b64
        ).exclude(estado="rechazado").exists() if comprobante_b64 else False

        if not nombre or not referencia:
            messages.error(request, "Debes indicar tu nombre y el n\u00famero de referencia del pago.")
        elif ref_duplicada:
            messages.error(request, f"El n\u00famero de referencia '{referencia}' ya fue registrado en otra orden.")
        elif comp_duplicado:
            messages.error(request, "Esta captura de comprobante ya fue utilizada en otra orden.")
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
                comprobante_base64=comprobante_b64,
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
