import uuid
from datetime import timedelta
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

class Proyecto(models.Model):
    ESTADOS = [
        ('En progreso', 'En progreso'),
        ('En auditoría', 'En auditoría'),
        ('Completado', 'Completado'),
    ]
    titulo = models.CharField(max_length=200)
    cliente = models.CharField(max_length=150, help_text="Ej. Sector Salud / Empresa Privada")
    cliente_usuario = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="proyectos_asignados",
        help_text="Opcional: Usuario del cliente para que vea su avance en el portal"
    )
    descripcion = models.TextField()
    problema_detectado = models.TextField(blank=True, default="", help_text="Brecha o riesgo inicial encontrado")
    resultado_obtenido = models.TextField(blank=True, default="", help_text="Impacto o mejora lograda")
    estado = models.CharField(max_length=30, choices=ESTADOS, default='En progreso')
    progreso = models.PositiveIntegerField(default=50, help_text="Porcentaje de 0 a 100")
    tecnologias = models.CharField(max_length=200, help_text="Separadas por coma: Django, Firewall, WordPress")
    visible_en_web = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creado']

    def __str__(self):
        return f"{self.titulo} ({self.progreso}%)"


def generar_codigo_tarjeta():
    return f"TD-{uuid.uuid4().hex[:6].upper()}"


class TarjetaDigital(models.Model):
    precio_usd = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    PLANTILLAS = [
        ('cyber_dark', '1. Cyber-Executive (Oscuro & Cian)'),
        ('corp_light', '2. Corporativo Ejecutivo (Blanco & Azul Marino)'),
        ('emerald_pro', '3. Consultor Estratégico (Oscuro & Esmeralda)'),
        ('graphite_gold', '4. Directivo Premium (Grafito & Dorado)'),
        ('salud_modern', '5. Salud & Servicios (Clínico Moderno · Listas, QR y Mapa)'),
        ('artista_violeta', '6. Artista & Marca Personal (Editorial Violeta & Coral)'),
    ]

    PLANES = [
        ('mensual', 'Plan Mensual (30 días)'),
        ('anual', 'Plan Anual (365 días)'),
    ]

    usuario = models.OneToOneField(User, on_delete=models.CASCADE, related_name="tarjeta_digital")
    codigo_suscripcion = models.CharField(max_length=15, unique=True, default=generar_codigo_tarjeta)
    habilitada = models.BooleanField(default=False, help_text="Permiso otorgado por el administrador")
    plan = models.CharField(max_length=20, choices=PLANES, default='mensual')
    fecha_vencimiento = models.DateField(default=timezone.now)

    slug = models.SlugField(max_length=100, unique=True, help_text="URL pública: /card/este-nombre/")
    plantilla = models.CharField(max_length=30, choices=PLANTILLAS, default='cyber_dark')

    # Datos de la tarjeta
    foto = models.ImageField(upload_to="tarjetas/fotos/", blank=True, null=True)
    avatar_imagen = models.ImageField(
        upload_to="tarjetas/avatares/",
        blank=True,
        null=True,
        help_text="Opcional: Imagen PNG/JPG del avatar inferior"
    )
    video_avatar = models.FileField(
        upload_to="tarjetas/avatares_video/",
        blank=True,
        null=True,
        help_text="Opcional: Video MP4/WebM en movimiento del avatar inferior"
    )
    
    nombre_completo = models.CharField(max_length=150)
    cargo = models.CharField(max_length=150)
    empresa = models.CharField(max_length=150, blank=True, default="")
    lema_especialidades = models.CharField(max_length=250, blank=True, default="")
    telefono = models.CharField(max_length=30)
    whatsapp = models.CharField(max_length=30)
    correo = models.EmailField()
    sitio_web = models.URLField(blank=True, default="")
    link_agenda = models.URLField(blank=True, default="")
    linkedin = models.URLField(blank=True, default="")
    instagram = models.URLField(blank=True, default="")
    youtube = models.URLField(blank=True, default="")
    facebook = models.URLField(blank=True, default="")

    # Modo VIP Administrador
    usar_html_personalizado = models.BooleanField(default=False)
    codigo_html_personalizado = models.TextField(blank=True, default="")
    actualizada = models.DateTimeField(auto_now=True)

    empresa = models.CharField(max_length=120, blank=True, default="")
    logo_empresa_url = models.URLField(
        max_length=500,
        blank=True,
        default="",
        help_text="URL del logo de la empresa en WordPress"
    )
    foto_url = models.URLField(
        max_length=500,
        blank=True,
        default="",
        help_text="URL de la foto de perfil en WordPress"
    )
    avatar_imagen_url = models.URLField(
        max_length=500,
        blank=True,
        default="",
        help_text="URL de la imagen del avatar en WordPress (opcional)"
    )
    video_avatar_url = models.URLField(
        max_length=500,
        blank=True,
        default="",
        help_text="URL del video MP4/WebM del avatar en WordPress (opcional)"
    )
    logo_empresa_base64 = models.TextField(blank=True, default="")
    foto_base64 = models.TextField(blank=True, default="")
    avatar_imagen_base64 = models.TextField(blank=True, default="")

    google_maps_url = models.TextField(blank=True, default="", help_text="Enlace de Google Maps o direccion fisica")
    youtube_url = models.URLField(blank=True, default="", help_text="Enlace de video de YouTube (opcional)")
    color_fondo_exterior = models.CharField(max_length=20, blank=True, default="")
    color_fondo_tarjeta = models.CharField(max_length=20, blank=True, default="")
    color_banner = models.CharField(max_length=20, blank=True, default="")
    color_fondo_inferior = models.CharField(max_length=20, blank=True, default="")

    avatar_dialogo = models.TextField(
        blank=True,
        default="",
        help_text="Escribe hasta 3 frases (una por línea) que dirá el avatar"
    )

    @property
    def dias_restantes(self):
        hoy = timezone.localdate()
        return (self.fecha_vencimiento - hoy).days

    @property
    def esta_activa(self):
        return self.habilitada and self.dias_restantes >= 0

    def renovar_plan(self, tipo_plan=None):
        plan_a_aplicar = tipo_plan or self.plan
        dias = 365 if plan_a_aplicar == 'anual' else 30
        hoy = timezone.localdate()
        base = self.fecha_vencimiento if self.fecha_vencimiento > hoy else hoy
        self.fecha_vencimiento = base + timedelta(days=dias)
        self.plan = plan_a_aplicar
        self.habilitada = True
        self.save()

    def __str__(self):
        return f"{self.codigo_suscripcion} - {self.nombre_completo} ({self.dias_restantes} días)"

    # CONVERSIÓN COMERCIAL Y AUTORIDAD
    propuesta_valor = models.CharField(
        max_length=220,
        blank=True,
        default="",
        help_text="Frase corta enfocada en el problema que resuelves para el cliente"
    )
    metrica_1 = models.CharField(max_length=45, blank=True, default="", help_text="Ej. +10 Años Exp.")
    metrica_2 = models.CharField(max_length=45, blank=True, default="", help_text="Ej. +40 Empresas")
    metrica_3 = models.CharField(max_length=45, blank=True, default="", help_text="Ej. Atención VIP")

    # CATÁLOGO RÁPIDO DE 3 SERVICIOS (CON BOTÓN DIRECTO A WHATSAPP)
    servicio_1_titulo = models.CharField(max_length=90, blank=True, default="")
    servicio_1_desc = models.CharField(max_length=160, blank=True, default="")
    servicio_2_titulo = models.CharField(max_length=90, blank=True, default="")
    servicio_2_desc = models.CharField(max_length=160, blank=True, default="")
    servicio_3_titulo = models.CharField(max_length=90, blank=True, default="")
    servicio_3_desc = models.CharField(max_length=160, blank=True, default="")

    


class ReportePagoTarjeta(models.Model):
    ESTADOS_PAGO = [
        ('pendiente', 'Pendiente por Validar'),
        ('aprobado', 'Aprobado y Renovado'),
        ('rechazado', 'Rechazado'),
    ]

    tarjeta = models.ForeignKey(TarjetaDigital, on_delete=models.CASCADE, related_name="pagos")
    plan_solicitado = models.CharField(max_length=20, choices=TarjetaDigital.PLANES, default='mensual')
    metodo_pago = models.CharField(max_length=100, help_text="Ej. Pago Móvil, Zelle, Transferencia, Binance")
    referencia = models.CharField(max_length=100)
    monto = models.CharField(max_length=50)
    comprobante = models.FileField(upload_to='comprobantes/', blank=True, null=True)
    estado = models.CharField(max_length=20, choices=ESTADOS_PAGO, default='pendiente')
    fecha_reporte = models.DateTimeField(auto_now_add=True)

class Meta:
    ordering = ['-fecha_reporte']

def __str__(self):
        return f"Pago {self.tarjeta.codigo_suscripcion} - Ref: {self.referencia} ({self.estado})"

def generar_codigo_banner():
        return f"PUB-{uuid.uuid4().hex[:6].upper()}"


class PublicidadBanner(models.Model):
    UBICACIONES = [
        ('destacado', 'Banner Destacado (Ancho Completo)'),
        ('estandar', 'Tarjeta Aliado (Cuadrícula B2B)'),
    ]

    PLANES = [
        ('mensual', 'Plan Mensual (30 días)'),
        ('trimestral', 'Plan Trimestral (90 días)'),
        ('anual', 'Plan Anual (365 días)'),
    ]

    usuario = models.OneToOneField(User, on_delete=models.CASCADE, related_name="publicidad")
    codigo_anuncio = models.CharField(max_length=15, unique=True, default=generar_codigo_banner)
    habilitada = models.BooleanField(default=False, help_text="Permiso otorgado por el administrador")
    ubicacion = models.CharField(max_length=20, choices=UBICACIONES, default='estandar')
    plan = models.CharField(max_length=20, choices=PLANES, default='mensual')
    fecha_vencimiento = models.DateField(default=timezone.now)

    # Campos editables por el cliente (Sin código)
    imagen = models.FileField(upload_to='publicidad/', blank=True, null=True)
    titulo = models.CharField(max_length=120, default="Nombre de la Empresa Aliada")
    texto = models.CharField(max_length=260, default="Descripción breve del servicio o promoción corporativa.")
    texto_boton = models.CharField(max_length=40, default="Conocer más →")
    enlace_destino = models.URLField(blank=True, default="https://")

    # Modo exclusivo Administrador
    usar_html_personalizado = models.BooleanField(default=False)
    codigo_html_personalizado = models.TextField(blank=True, default="")
    actualizada = models.DateTimeField(auto_now=True)

    @property
    def dias_restantes(self):
        return (self.fecha_vencimiento - timezone.localdate()).days

    @property
    def esta_activa(self):
        return self.habilitada and self.dias_restantes >= 0

    def renovar_plan(self, tipo_plan=None):
        plan_a_aplicar = tipo_plan or self.plan
        dias = 365 if plan_a_aplicar == 'anual' else (90 if plan_a_aplicar == 'trimestral' else 30)
        hoy = timezone.localdate()
        base = self.fecha_vencimiento if self.fecha_vencimiento > hoy else hoy
        self.fecha_vencimiento = base + timedelta(days=dias)
        self.plan = plan_a_aplicar
        self.habilitada = True
        self.save()

    def __str__(self):
        return f"{self.codigo_anuncio} - {self.titulo} ({self.dias_restantes} días)"


class ReportePagoPublicidad(models.Model):
    ESTADOS_PAGO = [
        ('pendiente', 'Pendiente por Validar'),
        ('aprobado', 'Aprobado y Renovado'),
        ('rechazado', 'Rechazado'),
    ]

    publicidad = models.ForeignKey(PublicidadBanner, on_delete=models.CASCADE, related_name="pagos")
    plan_solicitado = models.CharField(max_length=20, choices=PublicidadBanner.PLANES, default='mensual')
    metodo_pago = models.CharField(max_length=100)
    referencia = models.CharField(max_length=100)
    monto = models.CharField(max_length=50)
    comprobante = models.FileField(upload_to='comprobantes_pub/', blank=True, null=True)
    estado = models.CharField(max_length=20, choices=ESTADOS_PAGO, default='pendiente')
    fecha_reporte = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha_reporte']

class AppDemoRender(models.Model):
    nombre = models.CharField(max_length=120, help_text="Ej: AuditTech - Sistema de Auditoría")
    url = models.URLField(help_text="Ej: https://audittech.onrender.com/cuentas/login/")
    descripcion = models.TextField(blank=True, default="")
    credenciales_demo = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Opcional: Usuario/clave de prueba para tus demos en vivo"
    )
    categoria = models.CharField(max_length=80, default="SaaS / Web App")
    imagen_url = models.URLField(max_length=500, blank=True, default="", help_text="URL de captura en WordPress - opcional")
    video_url = models.URLField(max_length=500, blank=True, default="", help_text="URL de video demo MP4 en WordPress - opcional")
    visible_en_web = models.BooleanField(default=True)
    mostrar_url_en_web = models.BooleanField(default=False)
    orden = models.PositiveIntegerField(default=1)
    creado = models.DateTimeField(auto_now_add=True)

class EvaluacionFactibilidad(models.Model):
    cliente = models.ForeignKey(User, on_delete=models.CASCADE, related_name="evaluaciones")
    nombre_proyecto_propuesto = models.CharField(max_length=160)
    notas_consultor = models.TextField(blank=True, default="")

    # 1. TECNOLOGÍA E INFRAESTRUCTURA
    tec_red_estructurada = models.BooleanField(default=False)
    tec_dominio_correos = models.BooleanField(default=False)
    tec_seguridad_perimetral = models.BooleanField(default=False)
    tec_seguridad_logica = models.BooleanField(default=False)
    tec_servidores = models.BooleanField(default=False)
    tec_camaras_cctv = models.BooleanField(default=False)

    # 2. MARKETING Y PRESENCIA DIGITAL
    mkt_sitio_web = models.BooleanField(default=False)
    mkt_redes_identidad = models.BooleanField(default=False)
    mkt_crm_automatizacion = models.BooleanField(default=False)
    mkt_analitica_metricas = models.BooleanField(default=False)

    # 3. EVALUACIÓN ORGANIZACIONAL
    org_roles_organigrama = models.BooleanField(default=False)
    org_manuales_procesos = models.BooleanField(default=False)
    org_continuidad_riesgos = models.BooleanField(default=False)
    org_kpis_gestion = models.BooleanField(default=False)

    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-actualizado"]

    @property
    def puntaje_tecnologia(self):
        items = [
            self.tec_red_estructurada,
            self.tec_dominio_correos,
            self.tec_seguridad_perimetral,
            self.tec_seguridad_logica,
            self.tec_servidores,
            self.tec_camaras_cctv,
        ]
        return round((sum(items) / len(items)) * 100)

    @property
    def puntaje_marketing(self):
        items = [
            self.mkt_sitio_web,
            self.mkt_redes_identidad,
            self.mkt_crm_automatizacion,
            self.mkt_analitica_metricas,
        ]
        return round((sum(items) / len(items)) * 100)

    @property
    def puntaje_organizacional(self):
        items = [
            self.org_roles_organigrama,
            self.org_manuales_procesos,
            self.org_continuidad_riesgos,
            self.org_kpis_gestion,
        ]
        return round((sum(items) / len(items)) * 100)

    @property
    def madurez_global(self):
        return round(
            (self.puntaje_tecnologia * 0.45)
            + (self.puntaje_marketing * 0.25)
            + (self.puntaje_organizacional * 0.30)
        )

    @property
    def diagnostico_ia(self):
        """Genera análisis de factibilidad, brechas y proyección en 3 fases."""
        brechas_fase1 = []
        brechas_fase2 = []
        brechas_fase3 = []

        # Fase 1: Blindaje e Infraestructura Crítica
        if not self.tec_red_estructurada:
            brechas_fase1.append("Diseño y certificación de red estructurada empresarial.")
        if not self.tec_seguridad_perimetral:
            brechas_fase1.append("Implementación de Firewall perimetral y segmentación de red.")
        if not self.tec_seguridad_logica:
            brechas_fase1.append("Despliegue de seguridad lógica (EDR, 2FA y backups automatizados).")
        if not self.tec_servidores:
            brechas_fase1.append("Centralización en servidor local o arquitectura Cloud híbrida.")
        if not self.tec_camaras_cctv:
            brechas_fase1.append("Instalación de sistema de videovigilancia IP con respaldo remoto.")
        if not self.tec_dominio_correos:
            brechas_fase1.append("Registro de dominio corporativo y migración de correos profesionales.")

        # Fase 2: Orden Organizacional
        if not self.org_roles_organigrama:
            brechas_fase2.append("Definición de organigrama funcional y matriz de responsabilidades.")
        if not self.org_manuales_procesos:
            brechas_fase2.append("Levantamiento y documentación de procesos operativos clave.")
        if not self.org_continuidad_riesgos:
            brechas_fase2.append("Plan de continuidad operativa y recuperación ante desastres (DRP).")
        if not self.org_kpis_gestion:
            brechas_fase2.append("Tablero de indicadores (KPIs) para control ejecutivo.")

        # Fase 3: Aceleración Comercial y Marketing
        if not self.mkt_sitio_web:
            brechas_fase3.append("Desarrollo de plataforma web corporativa orientada a conversión.")
        if not self.mkt_redes_identidad:
            brechas_fase3.append("Estandarización de identidad digital y canales oficiales.")
        if not self.mkt_crm_automatizacion:
            brechas_fase3.append("Implementación de embudo CRM, WhatsApp automatizado y Tarjetas Digitales.")
        if not self.mkt_analitica_metricas:
            brechas_fase3.append("Configuración de analítica web y seguimiento de retorno de inversión.")

        global_score = self.madurez_global
        if global_score < 35:
            factibilidad = "ALTA PRIORIDAD · Transformación Integral"
            resumen = "El cliente opera con alta vulnerabilidad técnica y baja estandarización. Se recomienda iniciar con blindaje de infraestructura antes de escalar ventas."
            proyeccion = min(85, global_score + 50)
        elif global_score < 70:
            factibilidad = "FACTIBILIDAD ÓPTIMA · Modernización y Blindaje"
            resumen = "Cuenta con base operativa funcional, pero presenta brechas de seguridad y procesos que frenan su crecimiento. Excelente candidato para proyecto por fases."
            proyeccion = min(92, global_score + 30)
        else:
            factibilidad = "ALTA MADUREZ · Optimización y Automatización Avanzada"
            resumen = "Infraestructura sólida. El proyecto debe enfocarse en automatización de procesos, analítica avanzada y mejora continua."
            proyeccion = min(98, global_score + 15)

        return {
            "factibilidad": factibilidad,
            "resumen": resumen,
            "proyeccion_objetivo": proyeccion,
            "fase1": brechas_fase1,
            "fase2": brechas_fase2,
            "fase3": brechas_fase3,
        }

    def __str__(self):
        return f"Evaluación {self.cliente.username} - {self.nombre_proyecto_propuesto} ({self.madurez_global}%)"

class LeadDiagnostico(models.Model):
    nombre = models.CharField(max_length=150)
    correo = models.EmailField()
    telefono = models.CharField(max_length=40)
    nivel_blindaje = models.CharField(max_length=80, default="No especificado")
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.nombre} - {self.correo} ({self.nivel_blindaje})"


class PublicacionMarketing(models.Model):
    REDES_CHOICES = [
        ("WhatsApp", "Estado de WhatsApp"),
        ("Instagram", "Instagram"),
        ("Facebook", "Facebook"),
        ("LinkedIn", "LinkedIn"),
        ("TikTok", "TikTok"),
        ("Multiple", "M?ltiples Redes"),
    ]
    ESTADO_CHOICES = [
        ("Idea", "Idea / Estrategia"),
        ("Programada", "Programada"),
        ("Publicada", "Publicada"),
        ("Pausada", "Pausada"),
    ]
    PILAR_CHOICES = [
        ("Venta", "Venta Directa"),
        ("Educativo", "Educativo / Valor"),
        ("Autoridad", "Autoridad / Caso de ?xito"),
        ("Oferta", "Oferta / Urgencia"),
    ]

    titulo = models.CharField(max_length=160)
    pilar = models.CharField(max_length=30, choices=PILAR_CHOICES, default="Venta")
    red_social = models.CharField(max_length=30, choices=REDES_CHOICES, default="Instagram")
    fecha_publicacion = models.DateField(null=True, blank=True)
    hora_publicacion = models.TimeField(null=True, blank=True)
    copy_texto = models.TextField(blank=True, default="")
    formato = models.CharField(max_length=30, blank=True, default="1080x1080")
    imagen_base64 = models.TextField(blank=True, default="")
    estado = models.CharField(max_length=25, choices=ESTADO_CHOICES, default="Programada")

    # Seguimiento / M?tricas
    alcance = models.PositiveIntegerField(default=0)
    interacciones = models.PositiveIntegerField(default=0)
    clics_whatsapp = models.PositiveIntegerField(default=0)
    notas_seguimiento = models.TextField(blank=True, default="")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha_publicacion", "hora_publicacion", "-creado"]

    def __str__(self):
        return f"{self.titulo} ({self.red_social} - {self.estado})"


class ClientePortafolio(models.Model):
    nombre = models.CharField(max_length=120)
    logo_base64 = models.TextField(blank=True, default="")
    url = models.URLField(blank=True, default="")
    visible_en_web = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado"]

    def __str__(self):
        return self.nombre


class PublicidadPortal(models.Model):
    UBICACIONES = [
        ("superior", "Banner Superior (antes de Mi Tarjeta Digital)"),
        ("inferior", "Banner Inferior (despu?s de Mis Proyectos)"),
    ]
    activo = models.BooleanField(default=True)
    ubicacion = models.CharField(max_length=20, choices=UBICACIONES, default="superior")
    titulo = models.CharField(max_length=160)
    texto_promocional = models.TextField(blank=True, default="")
    imagen_base64 = models.TextField(blank=True, default="")
    texto_boton = models.CharField(max_length=60, blank=True, default="Conocer m?s ?")
    enlace_destino = models.URLField(blank=True, default="")
    fecha_vencimiento = models.DateField(blank=True, null=True)
    usar_html_personalizado = models.BooleanField(default=False)
    codigo_html_personalizado = models.TextField(blank=True, default="")
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]

    def __str__(self):
        return self.titulo


# --- MODULO: TIENDA Y DESCARGAS DIGITALES ---
import uuid
from django.utils.text import slugify


class ConfiguracionPagos(models.Model):
    binance_id = models.CharField(max_length=120, blank=True, default="")
    binance_correo = models.CharField(max_length=150, blank=True, default="")
    binance_qr_base64 = models.TextField(blank=True, default="")
    paypal_url = models.URLField(max_length=300, blank=True, default="")
    paypal_correo = models.CharField(max_length=150, blank=True, default="")
    pago_movil_banco = models.CharField(max_length=100, blank=True, default="")
    pago_movil_cedula = models.CharField(max_length=40, blank=True, default="")
    pago_movil_telefono = models.CharField(max_length=40, blank=True, default="")
    pago_movil_qr_base64 = models.TextField(blank=True, default="")
    tasa_bs_usd = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    whatsapp_admin = models.CharField(max_length=30, blank=True, default="")
    actualizado_en = models.DateTimeField(auto_now=True)

    def __str__(self):
        return "Configuraci?n de Pagos (Soluciones HC)"


class RecursoDigital(models.Model):
    CATEGORIAS = [
        ("partituras", "Partituras / M?sica / Karaoke"),
        ("libros", "Libros / Gu?as"),
        ("software", "Software / Herramientas"),
        ("cursos", "Cursos / Plantillas"),
        ("otros", "Otros"),
    ]
    TIPOS_COBRO = [
        ("venta", "Precio Fijo"),
        ("donacion", "Donaci?n (Aporte voluntario)"),
    ]

    titulo = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    categoria = models.CharField(max_length=30, choices=CATEGORIAS, default="partituras")
    descripcion = models.TextField()
    imagen_base64 = models.TextField(blank=True, default="")
    tipo_cobro = models.CharField(max_length=20, choices=TIPOS_COBRO, default="venta")
    precio_usd = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    url_descarga_mega = models.URLField(max_length=500)
    activo = models.BooleanField(default=True)
    mostrar_en_landing = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.titulo)[:170] or "recurso"
            slug = base
            n = 1
            while RecursoDigital.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.titulo} ({self.get_tipo_cobro_display()})"


class OrdenDescarga(models.Model):
    METODOS = [
        ("binance", "Binance Pay"),
        ("paypal", "PayPal"),
        ("pago_movil", "Pago M?vil (Venezuela)"),
    ]
    ESTADOS = [
        ("pendiente", "Pendiente de validaci?n"),
        ("aprobado", "Aprobado"),
        ("rechazado", "Rechazado"),
    ]

    codigo = models.CharField(max_length=20, unique=True, editable=False)
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    recurso = models.ForeignKey(RecursoDigital, on_delete=models.CASCADE, related_name="ordenes")
    nombre_cliente = models.CharField(max_length=120)
    email_cliente = models.EmailField(blank=True, default="")
    whatsapp_cliente = models.CharField(max_length=30, blank=True, default="")
    metodo_pago = models.CharField(max_length=20, choices=METODOS)
    monto_pagado = models.CharField(max_length=60, blank=True, default="")
    referencia_pago = models.CharField(max_length=120)
    banco_emisor = models.CharField(max_length=100, blank=True, default="")
    comprobante_base64 = models.TextField(blank=True, default="")
    nota_admin = models.CharField(max_length=255, blank=True, default="")
    estado = models.CharField(max_length=20, choices=ESTADOS, default="pendiente")
    creado_en = models.DateTimeField(auto_now_add=True)
    aprobado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-creado_en"]

    def save(self, *args, **kwargs):
        if not self.codigo:
            self.codigo = f"SHC-{uuid.uuid4().hex[:6].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.codigo} - {self.recurso.titulo} [{self.estado}]"


# --- MODULO: PUBLICIDAD WEB (WORDPRESS) ---
class PublicidadWeb(models.Model):
    TIPOS_MEDIA = [
        ("imagen", "Imagen"),
        ("video", "Video (URL MP4 o YouTube)"),
    ]

    titulo = models.CharField(max_length=160)
    tipo_media = models.CharField(max_length=20, choices=TIPOS_MEDIA, default="imagen")
    imagen_base64 = models.TextField(blank=True, default="")
    video_url = models.URLField(max_length=500, blank=True, default="")
    url_destino = models.URLField(max_length=500, blank=True, default="")
    texto_boton = models.CharField(max_length=60, blank=True, default="Ver mas")
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField()
    mostrar_banner_inicio = models.BooleanField(default=True)
    mostrar_en_franja = models.BooleanField(default=True)
    orden = models.IntegerField(default=0)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["orden", "-creado_en"]

    def __str__(self):
        return f"{self.titulo} ({self.fecha_inicio} -> {self.fecha_fin})"


# --- CODIGOS TEMPORALES DE RECUPERACION DE CLAVE ---
class CodigoRecuperacion(models.Model):
    usuario = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='codigos_recuperacion')
    codigo = models.CharField(max_length=20, unique=True)
    usado = models.BooleanField(default=False)
    expira_en = models.DateTimeField()
    creado_en = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.usuario.username} - {self.codigo}"


class ActividadCliente(models.Model):
    ESTADOS = [
        ("pendiente", "Pendiente"),
        ("en_proceso", "En Proceso"),
        ("en_revision", "En Revisi?n"),
        ("bloqueado", "Bloqueado / Espera"),
        ("completado", "Completado"),
    ]
    PRIORIDADES = [
        ("baja", "Baja"),
        ("media", "Media"),
        ("alta", "Alta"),
        ("critica", "Cr?tica"),
    ]
    TIPOS = [
        ("REQ", "Requerimiento"),
        ("SOP", "Soporte"),
        ("AUD", "Auditor?a"),
        ("PRY", "Proyecto"),
        ("MNT", "Mantenimiento"),
    ]

    cliente = models.ForeignKey(User, on_delete=models.CASCADE, related_name="actividades_centro")
    proyecto = models.ForeignKey("IniciativaProyecto", on_delete=models.SET_NULL, null=True, blank=True, related_name="actividades")
    codigo = models.CharField(max_length=20, blank=True, default="")
    titulo = models.CharField(max_length=180)
    descripcion = models.TextField(blank=True, default="")
    tipo = models.CharField(max_length=10, choices=TIPOS, default="REQ")
    etiqueta = models.CharField(max_length=60, blank=True, default="General")
    prioridad = models.CharField(max_length=15, choices=PRIORIDADES, default="media")
    estado = models.CharField(max_length=20, choices=ESTADOS, default="pendiente")
    responsable = models.CharField(max_length=100, blank=True, default="sistemas")
    proveedor = models.CharField(max_length=120, blank=True, default="")
    estatus_cotizacion = models.CharField(max_length=60, blank=True, default="Por cotizar")
    presupuesto_usd = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fecha_inicio = models.DateField(null=True, blank=True)
    fecha_limite = models.DateField(null=True, blank=True)
    asignado_a = models.CharField(max_length=100, blank=True, default="")
    bloqueada_por = models.CharField(max_length=40, blank=True, default="")
    motivo_bloqueo = models.CharField(max_length=180, blank=True, default="")
    ubicacion_sala = models.CharField(max_length=120, blank=True, default="")
    equipo_ti = models.CharField(max_length=150, blank=True, default="")
    requiere_proveedor = models.BooleanField(default=False)
    bitacora_texto = models.TextField(blank=True, default="")
    evidencias_texto = models.TextField(blank=True, default="")
    checklist_texto = models.TextField(
        blank=True,
        default="",
        help_text="Un ?tem por l?nea. Usa [x] para completado y [ ] para pendiente."
    )
    comentarios_texto = models.TextField(blank=True, default="")
    orden = models.PositiveIntegerField(default=1)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.codigo:
            prefijo = self.tipo or "REQ"
            total = ActividadCliente.objects.filter(cliente=self.cliente, tipo=prefijo).count() + 1
            self.codigo = f"{prefijo}-{total:03d}"
        super().save(*args, **kwargs)

    def checklist_items(self):
        items = []
        for idx, line in enumerate((self.checklist_texto or "").splitlines()):
            t = line.strip()
            if not t:
                continue
            hecho = t.lower().startswith("[x]")
            texto = t[3:].strip() if (t.startswith("[ ]") or t.lower().startswith("[x]")) else t
            items.append({"idx": idx, "done": hecho, "text": texto})
        return items

    def checklist_resumen(self):
        items = self.checklist_items()
        hechos = sum(1 for i in items if i["done"])
        return hechos, len(items)

    def comentarios_lista(self):
        return [l.strip() for l in (self.comentarios_texto or "").splitlines() if l.strip()]

    class Meta:
        ordering = ["orden", "-creado"]

    def __str__(self):
        return f"{self.codigo} ? {self.titulo} ({self.cliente.username})"


class IniciativaProyecto(models.Model):
    ESTADOS_PROYECTO = [
        ("pre_aprobado", "Pre-aprobado"),
        ("aprobado", "Aprobado"),
        ("en_proceso", "En Proceso"),
        ("pausado", "Pausado"),
        ("no_culminado", "No Culminado"),
        ("culminado", "Culminado"),
    ]

    nombre = models.CharField(max_length=160)
    cliente = models.ForeignKey(User, on_delete=models.CASCADE, related_name="iniciativas_centro")
    estado_general = models.CharField(max_length=20, choices=ESTADOS_PROYECTO, default="en_proceso")
    color = models.CharField(max_length=20, default="#0ea5e9")
    descripcion = models.TextField(blank=True, default="")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado", "nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.cliente.username})"
