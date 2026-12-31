from . import views_recuperar_clave
from . import views_pagos_tarjeta
from . import views_registro_tarjeta
from . import views_publicidad_web
from . import views_tienda
from .views import creador_publicidad_view, api_mejorar_copy
from django.urls import path
from . import views

urlpatterns = [
    path("sw.js", views.tarjeta_sw_view, name="tarjeta_sw"),
    path("tarjeta/<str:slug>/manifest.json", views.tarjeta_manifest_view, name="tarjeta_manifest"),
    path("tarjeta/<str:slug>/icon-<int:size>.png", views.tarjeta_icon_view, name="tarjeta_icon"),
    path("centro-actividades/", views.centro_actividades_view, name="centro_actividades"),
    path("centro-actividades/cliente/<int:cliente_id>/", views.centro_actividades_view, name="centro_actividades_cliente"),
    path("centro-actividades/guardar/", views.guardar_actividad_cliente, name="crear_actividad_cliente"),
    path("centro-actividades/guardar/<int:pk>/", views.guardar_actividad_cliente, name="editar_actividad_cliente"),
    path("centro-actividades/mover/<int:pk>/", views.mover_actividad_estado, name="mover_actividad_estado"),
    path("centro-actividades/eliminar/<int:pk>/", views.eliminar_actividad_cliente, name="eliminar_actividad_cliente"),
    path("centro-actividades/proyecto/guardar/", views.guardar_iniciativa_proyecto, name="crear_iniciativa_proyecto"),
    path("centro-actividades/proyecto/guardar/<int:pk>/", views.guardar_iniciativa_proyecto, name="editar_iniciativa_proyecto"),
    path("centro-actividades/proyecto/eliminar/<int:pk>/", views.eliminar_iniciativa_proyecto, name="eliminar_iniciativa_proyecto"),
    path("", views.home_view, name="home"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("dashboard/publicidad-portal/", views.admin_publicidad_portal, name="admin_publicidad_portal"),
    path("clientes-portafolio/crear/", views.crear_cliente_portafolio, name="crear_cliente_portafolio"),
    path("clientes-portafolio/toggle/<int:cliente_id>/", views.toggle_cliente_portafolio_web, name="toggle_cliente_portafolio_web"),
    path("clientes-portafolio/eliminar/<int:cliente_id>/", views.eliminar_cliente_portafolio, name="eliminar_cliente_portafolio"),
    path("clientes-portafolio/editar/<int:cliente_id>/", views.editar_cliente_portafolio, name="editar_cliente_portafolio"),
    path("api/clientes/", views.api_clientes_portafolio, name="api_clientes_portafolio"),
    path("publicidad-estudio/", views.creador_publicidad_view, name="creador_publicidad"),
    path("marketing/", views.marketing_panel_view, name="marketing_panel"),
    path("api/marketing/guardar/", views.api_guardar_publicacion_marketing, name="api_guardar_marketing"),
    path("marketing/eliminar/<int:pub_id>/", views.eliminar_publicacion_marketing, name="eliminar_publicacion_marketing"),
    path("marketing/estado/<int:pub_id>/", views.cambiar_estado_publicacion, name="cambiar_estado_publicacion"),
    path("api/mejorar-copy/", views.api_mejorar_copy, name="api_mejorar_copy"),
    path("editar/<int:pk>/", views.editar_proyecto, name="editar_proyecto"),
    path("eliminar/<int:pk>/", views.eliminar_proyecto, name="eliminar_proyecto"),
    path("tarjeta/", views.tarjeta_view, name="tarjeta"),
    path("api/proyectos/", views.api_proyectos, name="api_proyectos"),
    path("card/<slug:slug>/", views.ver_tarjeta_publica, name="ver_tarjeta_publica"),
    path("admin-tarjeta/<int:user_id>/", views.admin_gestionar_tarjeta, name="admin_gestionar_tarjeta"),
    path("mi-tarjeta/", views.cliente_editar_tarjeta, name="cliente_editar_tarjeta"),
    path("validar-pago/<int:pago_id>/<str:accion>/", views.admin_validar_pago, name="admin_validar_pago"),
    path("reportar-pago/", views.cliente_reportar_pago, name="cliente_reportar_pago"),
    path("api/publicidad/", views.api_publicidad, name="api_publicidad"),
    path("admin-publicidad/<int:user_id>/", views.admin_gestionar_publicidad, name="admin_gestionar_publicidad"),
    path("validar-pago-pub/<int:pago_id>/<str:accion>/", views.admin_validar_pago_pub, name="admin_validar_pago_pub"),
    path("mi-publicidad/", views.cliente_editar_publicidad, name="cliente_editar_publicidad"),
    path("reportar-pago-pub/", views.cliente_reportar_pago_pub, name="cliente_reportar_pago_pub"),
    path("eliminar-app-demo/<int:pk>/", views.eliminar_app_demo, name="eliminar_app_demo"),
    path("api/apps/", views.api_apps_publicas, name="api_apps_publicas"),
    path("toggle-app-demo/<int:pk>/", views.toggle_app_demo_web, name="toggle_app_demo_web"),
    path("editar-app-demo/<int:pk>/", views.editar_app_demo, name="editar_app_demo"),
    path("mover-app-demo/<int:pk>/<str:direccion>/", views.mover_app_demo, name="mover_app_demo"),
    path("evaluacion-proyectos/", views.evaluacion_proyectos_view, name="evaluacion_proyectos"),
    path("evaluacion-proyectos/<int:eval_id>/", views.evaluacion_proyectos_view, name="evaluacion_proyecto_detalle"),
]
urlpatterns += [
    path('tienda-admin/', views_tienda.tienda_admin_view, name='tienda_admin'),
    path('descargas/', views_tienda.descargas_landing_view, name='descargas_landing'),
    path('descargas/orden/<uuid:token>/', views_tienda.descargas_orden_view, name='descargas_orden'),
    path('descargas/<slug:slug>/', views_tienda.descargas_detalle_view, name='descargas_detalle'),
]

urlpatterns += [
    path('publicidad-web-admin/', views_publicidad_web.publicidad_web_admin_view, name='publicidad_web_admin'),
    path('api/publicidad-web/', views_publicidad_web.api_publicidad_web, name='api_publicidad_web'),
    path('api/novedades-web/', views_publicidad_web.api_publicidad_web, name='api_novedades_web'),
]

urlpatterns += [
    path('registro-tarjeta/', views_registro_tarjeta.registro_tarjeta_view, name='registro_tarjeta'),
]

urlpatterns += [
    path('mi-tarjeta/pagar/', views_pagos_tarjeta.notificar_pago_tarjeta_view, name='notificar_pago_tarjeta'),
    path('pagos-tarjetas-admin/', views_pagos_tarjeta.pagos_tarjetas_admin_view, name='pagos_tarjetas_admin'),
]

urlpatterns += [
    path('recuperar-clave/', views_recuperar_clave.recuperar_clave_view, name='recuperar_clave'),
    path('admin-codigo-clave/<int:user_id>/', views_recuperar_clave.admin_generar_codigo_clave_view, name='admin_codigo_clave'),
    path('admin-correo-cliente/<int:user_id>/', views_recuperar_clave.admin_correo_cliente_view, name='admin_correo_cliente'),
]
