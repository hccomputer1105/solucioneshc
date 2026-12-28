from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import get_object_or_404, redirect, render
from .models import ReportePagoTarjeta, TarjetaDigital
from .views_tienda import _obtener_config_pagos


def _es_admin(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def _obtener_tarjeta_usuario(user):
    campos_modelo = {f.name for f in TarjetaDigital._meta.get_fields()}
    for campo in ("usuario", "user", "cliente"):
        if campo in campos_modelo:
            return TarjetaDigital.objects.filter(**{campo: user}).first()
    return None


@login_required
def notificar_pago_tarjeta_view(request):
    tarjeta = _obtener_tarjeta_usuario(request.user)
    if not tarjeta:
        messages.error(request, "No tienes una Tarjeta Digital asociada a tu cuenta.")
        return redirect("/dashboard/")

    config = _obtener_config_pagos()

    if request.method == "POST":
        plan_solicitado = request.POST.get("plan_solicitado", "mensual").strip()
        if plan_solicitado not in ("mensual", "anual"):
            plan_solicitado = "mensual"
        metodo_pago = request.POST.get("metodo_pago", "").strip()
        monto = request.POST.get("monto", "").strip()
        referencia = request.POST.get("referencia", "").strip()
        comprobante = request.FILES.get("comprobante")

        ref_duplicada = (
            ReportePagoTarjeta.objects.filter(referencia__iexact=referencia)
            .exclude(estado="rechazado")
            .exists()
            if referencia
            else False
        )

        if not metodo_pago or not referencia or not monto:
            messages.error(request, "Completa el metodo de pago, el monto y el numero de referencia.")
        elif ref_duplicada:
            messages.error(request, f"El numero de referencia '{referencia}' ya fue registrado en otro pago.")
        else:
            ReportePagoTarjeta.objects.create(
                tarjeta=tarjeta,
                plan_solicitado=plan_solicitado,
                metodo_pago=metodo_pago,
                referencia=referencia,
                monto=monto,
                comprobante=comprobante,
                estado="pendiente",
            )
            messages.success(
                request,
                f"Pago reportado (Ref: {referencia}). Lo validaremos pronto y renovaremos tu Tarjeta Digital.",
            )
            return redirect("/mi-tarjeta/pagar/")

    mis_pagos = ReportePagoTarjeta.objects.filter(tarjeta=tarjeta).order_by("-fecha_reporte")
    return render(
        request,
        "cliente_pagar_tarjeta.html",
        {
            "tarjeta": tarjeta,
            "config": config,
            "mis_pagos": mis_pagos,
        },
    )


@login_required
@user_passes_test(_es_admin)
def pagos_tarjetas_admin_view(request):
    if request.method == "POST":
        accion = request.POST.get("accion")
        pago = get_object_or_404(ReportePagoTarjeta, pk=request.POST.get("pago_id"))

        if accion == "aprobar":
            if pago.estado != "aprobado":
                pago.estado = "aprobado"
                pago.save(update_fields=["estado"])
                pago.tarjeta.renovar_plan(pago.plan_solicitado)
                messages.success(
                    request,
                    f"Pago aprobado. Tarjeta {pago.tarjeta.codigo_suscripcion} renovada ({pago.get_plan_solicitado_display()}).",
                )
            else:
                messages.info(request, "Este pago ya estaba aprobado.")
        elif accion == "rechazar":
            pago.estado = "rechazado"
            pago.save(update_fields=["estado"])
            messages.warning(request, f"Pago Ref {pago.referencia} marcado como rechazado.")

        return redirect("/pagos-tarjetas-admin/")

    pagos = ReportePagoTarjeta.objects.select_related("tarjeta").order_by("-fecha_reporte")
    pendientes_count = pagos.filter(estado="pendiente").count()
    return render(
        request,
        "admin_pagos_tarjetas.html",
        {
            "pagos": pagos,
            "pendientes_count": pendientes_count,
        },
    )
