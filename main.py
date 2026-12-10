import sys
from pathlib import Path
import pygame
from player import Player
from plataformas import DibujadorPlataformas
from enemigos_y_peligros import Enemigo, ObjetoMovilPeligroso

ANCHO, ALTO = 960, 640
FPS = 60

INICIO_X, INICIO_Y = 80, 450
DURACION_RESULTADO_MS = 2400
DURACION_AVISO_NIVEL_MS = 2600
DURACION_CINEMATICA_INICIO_MS = 9500
DURACION_CINEMATICA_FINAL_MS = 10500

"""Velocidad de plataformas nivel 2"""
DURACION_PLATAFORMA_N2_MS = 500
COOLDOWN_REAPARICION_N2_MS = 1200


class GestorMusicaNiveles:
    """Gestiona la musica de fondo segun el nivel o estado actual."""

    def __init__(self):
        self.habilitado = False
        self.clave_actual = None
        self.base = Path(__file__).resolve().parent
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self.habilitado = pygame.mixer.get_init() is not None
        except pygame.error:
            self.habilitado = False

    def _buscar_archivo_musica(self, nombres_base):
        extensiones = (".mpeg", ".mp3", ".wav")
        for nombre in nombres_base:
            for ext in extensiones:
                for carpeta in ("assets/music", "assets/audio", "assets"):
                    ruta = self.base / carpeta / f"{nombre}{ext}"
                    if ruta.is_file():
                        return ruta
        return None

    def reproducir(self, clave, volumen=0.35):
        if not self.habilitado or clave == self.clave_actual:
            return
        candidatos = {
            "lobby": ["lobby", "menu", "historia", "nivel1"],
            1: ["nivel1", "level1", "bosque", "musica_nivel1"],
            2: ["nivel2", "level2", "lava", "musica_nivel2"],
            3: ["nivel3", "level3", "abismo", "jefe", "musica_nivel3"],
        }.get(clave, [f"nivel{clave}"])

        ruta = self._buscar_archivo_musica(candidatos)
        self.clave_actual = clave
        if ruta is None:
            return
        try:
            pygame.mixer.music.load(str(ruta))
            pygame.mixer.music.set_volume(volumen)
            pygame.mixer.music.play(-1)
        except pygame.error:
            pass


class PlataformaDinamica:
    """
    Envuelve un pygame.Rect con soporte para:
- duracion_ms > 0: empieza a contar al pisarla, desaparece tras ese tiempo y reaparece.
- vel_x / vel_y: se mueve de lugar dentro de un rango (ej. en Nivel 3).
    """

    def __init__(
        self,
        rect,
        duracion_ms=0,
        cooldown_ms=2500,
        vel_x=0.0,
        vel_y=0.0,
        rango_x=0,
        rango_y=0,
        es_suelo=False,
    ):
        self.rect = pygame.Rect(rect)
        self.duracion_ms = duracion_ms
        self.cooldown_ms = cooldown_ms
        self.vel_x = float(vel_x)
        self.vel_y = float(vel_y)
        self.rango_x = rango_x
        self.rango_y = rango_y
        self.es_suelo = es_suelo

        self.x_inicial = float(self.rect.x)
        self.y_inicial = float(self.rect.y)
        self.pos_x = float(self.rect.x)
        self.pos_y = float(self.rect.y)
        self.dir_x = 1
        self.dir_y = 1

        self.activa = True
        self.pisado_en_ms = None
        self.tiempo_oculta_ms = None

    def reiniciar(self, ahora_ms=0):
        self.pos_x = self.x_inicial
        self.pos_y = self.y_inicial
        self.rect.topleft = (int(self.pos_x), int(self.pos_y))
        self.dir_x = 1
        self.dir_y = 1
        self.activa = True
        self.pisado_en_ms = None
        self.tiempo_oculta_ms = None

    def _jugador_pisa_plataforma(self, jugador):
        if jugador is None or not self.activa:
            return False
        vel_y = getattr(jugador, "velocidad_y", getattr(jugador, "vel_y", 0))
        return (
            jugador.rect.colliderect(self.rect.inflate(0, 6))
            and jugador.rect.bottom <= self.rect.top + 14
            and vel_y >= 0
        )

    def actualizar(self, ahora_ms, jugador=None):
        if self.duracion_ms > 0:
            if not self.activa:
                if self.tiempo_oculta_ms is not None and (
                    ahora_ms - self.tiempo_oculta_ms >= self.cooldown_ms
                ):
                    self.reiniciar(ahora_ms)
                return

            if self._jugador_pisa_plataforma(jugador) and self.pisado_en_ms is None:
                self.pisado_en_ms = ahora_ms

            if self.pisado_en_ms is not None and (
                ahora_ms - self.pisado_en_ms >= self.duracion_ms
            ):
                self.activa = False
                self.pisado_en_ms = None
                self.tiempo_oculta_ms = ahora_ms
                return

        if not self.activa:
            return

        dx_real = 0
        dy_real = 0
        top_anterior = self.rect.top

        if self.vel_x != 0 and self.rango_x > 0:
            anterior_x = int(self.pos_x)
            self.pos_x += self.vel_x * self.dir_x
            if self.pos_x >= self.x_inicial + self.rango_x:
                self.pos_x = self.x_inicial + self.rango_x
                self.dir_x = -1
            elif self.pos_x <= self.x_inicial - self.rango_x:
                self.pos_x = self.x_inicial - self.rango_x
                self.dir_x = 1
            self.rect.x = int(self.pos_x)
            dx_real = self.rect.x - anterior_x

        if self.vel_y != 0 and self.rango_y > 0:
            anterior_y = int(self.pos_y)
            self.pos_y += self.vel_y * self.dir_y
            if self.pos_y >= self.y_inicial + self.rango_y:
                self.pos_y = self.y_inicial + self.rango_y
                self.dir_y = -1
            elif self.pos_y <= self.y_inicial - self.rango_y:
                self.pos_y = self.y_inicial - self.rango_y
                self.dir_y = 1
            self.rect.y = int(self.pos_y)
            dy_real = self.rect.y - anterior_y

        if jugador is not None and (dx_real != 0 or dy_real != 0):
            vel_y = getattr(jugador, "velocidad_y", getattr(jugador, "vel_y", 0))
            sobre_x = (
                jugador.rect.right > self.rect.left + 2
                and jugador.rect.left < self.rect.right - 2
            )
            parado_encima = (
                sobre_x
                and abs(jugador.rect.bottom - top_anterior) <= 8
                and vel_y >= -1
            )
            if parado_encima:
                jugador.rect.x += dx_real
                jugador.x = float(jugador.rect.x)
                if dy_real != 0:
                    jugador.rect.bottom = self.rect.top
                    jugador.y = float(jugador.rect.y)
                    jugador.en_suelo = True


class EnemigoCombatiente(Enemigo):
    """Enemigo mejorado que persigue, embiste al personaje y muestra su vida."""

    def __init__(
        self,
        x,
        y,
        nombre="Guardia",
        ancho=96,
        alto=96,
        vida=45,
        dano_ataque=20,
        velocidad=2.4,
        rango_patrulla=160,
        rango_deteccion=340,
        ruta_imagen="assets/enemy/enemigo.png",
        tinte=None,
        persigue_vertical=False,
        velocidad_vertical=2.2,
        plataforma_asignada=None,
    ):
        super().__init__(
            x=x,
            y=y,
            ancho=ancho,
            alto=alto,
            vida=vida,
            dano_ataque=dano_ataque,
            velocidad=velocidad,
            rango_patrulla=rango_patrulla,
            ruta_imagen=ruta_imagen,
        )
        self.nombre = nombre
        self.rango_deteccion = rango_deteccion
        self.persigue_vertical = persigue_vertical
        self.velocidad_vertical = velocidad_vertical
        self.plataforma_asignada = plataforma_asignada
        self.embistiendo_hasta = 0
        self.cooldown_embestida = 0
        if tinte is not None:
            capa = pygame.Surface((ancho, alto), pygame.SRCALPHA)
            capa.fill(tinte)
            self.imagen_base.blit(capa, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    def _limitar_a_plataforma(self):
        if self.plataforma_asignada is None:
            return
        plat_rect = self.plataforma_asignada.rect
        min_x = plat_rect.left
        max_x = max(min_x, plat_rect.right - self.rect.width)

        if self.rect.x < min_x:
            self.rect.x = min_x
            self.direccion = 1
        elif self.rect.x > max_x:
            self.rect.x = max_x
            self.direccion = -1

        self.rect.bottom = plat_rect.top

    def actualizar(self, jugador=None):
        if not self.vivo:
            return

        ahora = pygame.time.get_ticks()
        if jugador is not None:
            dx = jugador.rect.centerx - self.rect.centerx
            dy = jugador.rect.centery - self.rect.centery
            distancia = (dx * dx + dy * dy) ** 0.5 if self.persigue_vertical else abs(dx)

            if distancia <= self.rango_deteccion:
                if abs(dx) > 4:
                    self.direccion = 1 if dx >= 0 else -1
                if abs(dx) < 170 and ahora >= self.cooldown_embestida:
                    self.embistiendo_hasta = ahora + 320
                    self.cooldown_embestida = ahora + 1800

                mult = 2.1 if ahora < self.embistiendo_hasta else 1.0
                if abs(dx) > 18:
                    self.rect.x += int(round(self.velocidad * mult * self.direccion))

                if self.persigue_vertical and self.plataforma_asignada is None and abs(dy) > 10:
                    paso_y = int(round(self.velocidad_vertical * mult))
                    if dy > 0:
                        self.rect.y = min(ALTO - 50 - self.rect.height, self.rect.y + paso_y)
                    else:
                        self.rect.y = max(60, self.rect.y - paso_y)

                self._limitar_a_plataforma()
                return

        super().actualizar(None)
        self._limitar_a_plataforma()


class ObjetoRecolectable:
    """Objeto interactivo en el escenario que da monedas o poderes."""

    def __init__(self, x, y, tipo, valor=1, duracion_ms=0):
        self.tipo = tipo
        self.valor = valor
        self.duracion_ms = duracion_ms
        self.rect = pygame.Rect(x, y, 28, 28)
        self.recogido = False

    def dibujar(self, pantalla, cam_x=0, cam_y=0):
        if self.recogido:
            return
        r = self.rect.move(-cam_x, -cam_y)
        if self.tipo == "moneda":
            pygame.draw.circle(pantalla, (250, 205, 50), r.center, 12)
            pygame.draw.circle(pantalla, (255, 245, 160), r.center, 6)
        elif self.tipo == "pocion":
            pygame.draw.rect(pantalla, (220, 55, 80), r, border_radius=8)
            pygame.draw.rect(pantalla, (255, 255, 255), (r.centerx - 2, r.top + 6, 4, r.height - 12))
            pygame.draw.rect(pantalla, (255, 255, 255), (r.left + 6, r.centery - 2, r.width - 12, 4))
        elif self.tipo == "furia":
            pygame.draw.polygon(
                pantalla,
                (255, 120, 40),
                [
                    (r.centerx, r.top + 2),
                    (r.right - 2, r.centery),
                    (r.centerx, r.bottom - 2),
                    (r.left + 2, r.centery),
                ],
            )
        elif self.tipo == "velocidad":
            pygame.draw.rect(pantalla, (65, 200, 255), r, border_radius=6)
            pygame.draw.polygon(
                pantalla,
                (255, 255, 255),
                [(r.left + 8, r.top + 6), (r.right - 7, r.centery), (r.left + 8, r.bottom - 6)],
            )


def cargar_imagen_escalada(rutas_relativas, tamano=(ANCHO, ALTO), alpha=False):
    base = Path(__file__).resolve().parent
    for rel in rutas_relativas:
        ruta = base / rel
        if ruta.is_file():
            img = pygame.image.load(str(ruta))
            img = img.convert_alpha() if alpha else img.convert()
            if tamano is not None:
                return pygame.transform.smoothscale(img, tamano)
            return img
    return None


def resolver_ruta_enemigo(nivel, variante):
    base = Path(__file__).resolve().parent
    candidatos = [
        f"assets/enemy/enemigo{nivel}_{variante}.png",
        f"assets/enemy/enemigo{nivel}.png",
        "assets/enemy/enemigo.png",
    ]
    for rel in candidatos:
        if (base / rel).is_file():
            return rel
    return candidatos[0]


def crear_nivel(numero_nivel, ahora_ms=0):
    if numero_nivel == 1:
        ancho_mundo = 1650
        titulo = "NIVEL 1: BOSQUE NOCTURNO"
        subtitulo = "Dificultad: Facil  |  Derrota a los exploradores del bosque"
        color_fondo = (22, 38, 36)
        plat_arriba_n1 = PlataformaDinamica(pygame.Rect(700, 340, 200, 20))
        plataformas_dinamicas = [
            PlataformaDinamica(pygame.Rect(0, 590, 1650, 50), es_suelo=True),
            PlataformaDinamica(pygame.Rect(180, 500, 180, 20)),
            PlataformaDinamica(pygame.Rect(430, 420, 180, 20)),
            plat_arriba_n1,
            PlataformaDinamica(pygame.Rect(990, 430, 190, 20)),
            PlataformaDinamica(pygame.Rect(1280, 350, 210, 20)),
        ]
        enemigos = [
            EnemigoCombatiente(
                x=740,
                y=plat_arriba_n1.rect.top - 96,
                nombre="Centinela Verde",
                ancho=96,
                alto=96,
                vida=45,
                dano_ataque=16,
                velocidad=2.2,
                rango_patrulla=80,
                rango_deteccion=320,
                ruta_imagen=resolver_ruta_enemigo(1, 1),
                tinte=(0, 35, 15, 0),
                persigue_vertical=False,
                plataforma_asignada=plat_arriba_n1,
            ),
            EnemigoCombatiente(
                x=1220,
                y=590 - 96,
                nombre="Acechador Sombrio",
                ancho=96,
                alto=96,
                vida=55,
                dano_ataque=18,
                velocidad=2.5,
                rango_patrulla=170,
                rango_deteccion=350,
                ruta_imagen=resolver_ruta_enemigo(1, 2),
                tinte=(25, 10, 35, 0),
                persigue_vertical=False,
            ),
        ]
        objetos_moviles = [
            ObjetoMovilPeligroso(
                x=470,
                y=240,
                ancho=48,
                alto=48,
                dano=20,
                velocidad_x=2.3,
                velocidad_y=1.7,
                rango_movimiento=90,
                ruta_imagen="assets/hazards/bolafuego.png",
            ),
        ]
        recolectables = [
            ObjetoRecolectable(230, 455, "moneda", valor=20),
            ObjetoRecolectable(750, 295, "pocion", valor=35),
            ObjetoRecolectable(1040, 385, "furia", valor=15, duracion_ms=8000),
            ObjetoRecolectable(1340, 305, "moneda", valor=25),
        ]
        return (
            ancho_mundo,
            titulo,
            subtitulo,
            color_fondo,
            plataformas_dinamicas,
            enemigos,
            objetos_moviles,
            recolectables,
        )

    if numero_nivel == 2:
        ancho_mundo = 2050
        titulo = "NIVEL 2: RUINAS DE LAVA"
        subtitulo = "Dificultad: Media  |  Las plataformas caen en 1 segundo al pisarlas"
        color_fondo = (52, 22, 24)
        plat_arriba_n2 = PlataformaDinamica(
            pygame.Rect(1210, 320, 160, 20),
            duracion_ms=DURACION_PLATAFORMA_N2_MS,
            cooldown_ms=COOLDOWN_REAPARICION_N2_MS,
        )
        plataformas_dinamicas = [
            PlataformaDinamica(pygame.Rect(0, 590, 740, 50), es_suelo=True),
            PlataformaDinamica(pygame.Rect(870, 590, 1180, 50), es_suelo=True),
            PlataformaDinamica(
                pygame.Rect(200, 495, 150, 20),
                duracion_ms=DURACION_PLATAFORMA_N2_MS,
                cooldown_ms=COOLDOWN_REAPARICION_N2_MS,
            ),
            PlataformaDinamica(
                pygame.Rect(440, 405, 150, 20),
                duracion_ms=DURACION_PLATAFORMA_N2_MS,
                cooldown_ms=COOLDOWN_REAPARICION_N2_MS,
            ),
            PlataformaDinamica(
                pygame.Rect(680, 315, 160, 20),
                duracion_ms=DURACION_PLATAFORMA_N2_MS,
                cooldown_ms=COOLDOWN_REAPARICION_N2_MS,
            ),
            PlataformaDinamica(
                pygame.Rect(940, 410, 160, 20),
                duracion_ms=DURACION_PLATAFORMA_N2_MS,
                cooldown_ms=COOLDOWN_REAPARICION_N2_MS,
            ),
            plat_arriba_n2,
            PlataformaDinamica(
                pygame.Rect(1490, 420, 180, 20),
                duracion_ms=DURACION_PLATAFORMA_N2_MS,
                cooldown_ms=COOLDOWN_REAPARICION_N2_MS,
            ),
            PlataformaDinamica(
                pygame.Rect(1750, 330, 180, 20),
                duracion_ms=DURACION_PLATAFORMA_N2_MS,
                cooldown_ms=COOLDOWN_REAPARICION_N2_MS,
            ),
        ]
        for p in plataformas_dinamicas:
            p.reiniciar(ahora_ms)

        enemigos = [
            EnemigoCombatiente(
                x=1230,
                y=plat_arriba_n2.rect.top - 98,
                nombre="Caballero de Ceniza",
                ancho=98,
                alto=98,
                vida=75,
                dano_ataque=24,
                velocidad=2.9,
                rango_patrulla=65,
                rango_deteccion=380,
                ruta_imagen=resolver_ruta_enemigo(2, 1),
                tinte=(45, 12, 0, 0),
                persigue_vertical=False,
                plataforma_asignada=plat_arriba_n2,
            ),
            EnemigoCombatiente(
                x=1620,
                y=590 - 100,
                nombre="Berserker Igneo",
                ancho=100,
                alto=100,
                vida=90,
                dano_ataque=28,
                velocidad=3.2,
                rango_patrulla=200,
                rango_deteccion=410,
                ruta_imagen=resolver_ruta_enemigo(2, 2),
                tinte=(60, 20, 0, 0),
                persigue_vertical=False,
            ),
        ]
        objetos_moviles = [
            ObjetoMovilPeligroso(
                x=520,
                y=200,
                ancho=48,
                alto=48,
                dano=25,
                velocidad_x=3.3,
                velocidad_y=2.4,
                rango_movimiento=110,
                ruta_imagen="assets/hazards/bolafuego.png",
            ),
            ObjetoMovilPeligroso(
                x=1380,
                y=160,
                ancho=48,
                alto=48,
                dano=25,
                velocidad_x=-3.2,
                velocidad_y=2.6,
                rango_movimiento=110,
                ruta_imagen="assets/hazards/bolafuego.png",
            ),
        ]
        recolectables = [
            ObjetoRecolectable(480, 360, "velocidad", valor=2.0, duracion_ms=7500),
            ObjetoRecolectable(990, 365, "moneda", valor=30),
            ObjetoRecolectable(1260, 275, "pocion", valor=40),
            ObjetoRecolectable(1800, 285, "furia", valor=20, duracion_ms=8500),
        ]
        return (
            ancho_mundo,
            titulo,
            subtitulo,
            color_fondo,
            plataformas_dinamicas,
            enemigos,
            objetos_moviles,
            recolectables,
        )

    # Nivel 3 - Fortaleza del Abismo: el enemigo de arriba se mueve solo en su plataforma superior
    ancho_mundo = 2450
    titulo = "NIVEL 3: FORTALEZA DEL ABISMO"
    subtitulo = "Dificultad: Dificil  |  Los enemigos te persiguen y las plataformas se mueven"
    color_fondo = (20, 22, 46)
    plat_arriba_n3 = PlataformaDinamica(pygame.Rect(1120, 290, 140, 20), vel_x=2.5, rango_x=85)
    plataformas_dinamicas = [
        PlataformaDinamica(pygame.Rect(0, 590, 540, 50), es_suelo=True),
        PlataformaDinamica(pygame.Rect(680, 590, 620, 50), es_suelo=True),
        PlataformaDinamica(pygame.Rect(1450, 590, 1000, 50), es_suelo=True),
        PlataformaDinamica(pygame.Rect(190, 490, 140, 20), vel_x=2.0, rango_x=70),
        PlataformaDinamica(pygame.Rect(400, 390, 130, 20), vel_y=1.8, rango_y=60),
        PlataformaDinamica(pygame.Rect(620, 295, 140, 20), vel_x=2.3, rango_x=80),
        PlataformaDinamica(pygame.Rect(880, 395, 140, 20), vel_y=2.0, rango_y=65),
        plat_arriba_n3,
        PlataformaDinamica(pygame.Rect(1420, 390, 150, 20), vel_y=2.2, rango_y=70),
        PlataformaDinamica(pygame.Rect(1690, 295, 150, 20), vel_x=2.6, rango_x=90),
        PlataformaDinamica(pygame.Rect(1980, 395, 170, 20), vel_y=2.2, rango_y=70),
    ]
    enemigos = [
        EnemigoCombatiente(
            x=1140,
            y=plat_arriba_n3.rect.top - 100,
            nombre="Verdugo Real",
            ancho=100,
            alto=100,
            vida=105,
            dano_ataque=30,
            velocidad=3.5,
            rango_patrulla=210,
            rango_deteccion=650,
            ruta_imagen=resolver_ruta_enemigo(3, 1),
            tinte=(25, 15, 55, 0),
            persigue_vertical=False,
            plataforma_asignada=plat_arriba_n3,
        ),
        EnemigoCombatiente(
            x=1960,
            y=590 - 112,
            nombre="Senor del Abismo (Jefe)",
            ancho=112,
            alto=112,
            vida=150,
            dano_ataque=36,
            velocidad=3.9,
            rango_patrulla=250,
            rango_deteccion=750,
            ruta_imagen=resolver_ruta_enemigo(3, 2),
            tinte=(50, 10, 65, 0),
            persigue_vertical=True,
            velocidad_vertical=2.6,
        ),
    ]
    objetos_moviles = [
        ObjetoMovilPeligroso(
            x=450,
            y=180,
            ancho=48,
            alto=48,
            dano=30,
            velocidad_x=4.0,
            velocidad_y=3.2,
            rango_movimiento=120,
            ruta_imagen="assets/hazards/bolafuego.png",
        ),
        ObjetoMovilPeligroso(
            x=1150,
            y=160,
            ancho=48,
            alto=48,
            dano=30,
            velocidad_x=-4.2,
            velocidad_y=3.4,
            rango_movimiento=120,
            ruta_imagen="assets/hazards/bolafuego.png",
        ),
        ObjetoMovilPeligroso(
            x=1880,
            y=170,
            ancho=48,
            alto=48,
            dano=30,
            velocidad_x=4.5,
            velocidad_y=-3.5,
            rango_movimiento=120,
            ruta_imagen="assets/hazards/bolafuego.png",
        ),
    ]
    recolectables = [
        ObjetoRecolectable(440, 345, "pocion", valor=45),
        ObjetoRecolectable(920, 350, "moneda", valor=35),
        ObjetoRecolectable(1480, 345, "furia", valor=25, duracion_ms=9500),
        ObjetoRecolectable(2030, 350, "velocidad", valor=2.5, duracion_ms=8500),
    ]
    return (
        ancho_mundo,
        titulo,
        subtitulo,
        color_fondo,
        plataformas_dinamicas,
        enemigos,
        objetos_moviles,
        recolectables,
    )


def calcular_camara(jugador, ancho_mundo):
    cam_x = jugador.rect.centerx - ANCHO // 2
    cam_x = max(0, min(cam_x, max(0, ancho_mundo - ANCHO)))
    return int(cam_x), 0


def dibujar_vida(pantalla, fuente, jugador):
    x, y = 20, 20
    ancho_barra, alto_barra = 220, 24

    pygame.draw.rect(pantalla, (45, 45, 55), (x, y, ancho_barra, alto_barra), border_radius=6)

    proporcion = max(0.0, jugador.vida / jugador.vida_maxima) if jugador.vida_maxima > 0 else 0.0
    ancho_actual = int(ancho_barra * proporcion)

    if proporcion > 0.5:
        color = (70, 205, 95)
    elif proporcion > 0.25:
        color = (235, 185, 50)
    else:
        color = (225, 65, 65)

    if ancho_actual > 0:
        pygame.draw.rect(pantalla, color, (x, y, ancho_actual, alto_barra), border_radius=6)

    pygame.draw.rect(pantalla, (240, 240, 240), (x, y, ancho_barra, alto_barra), width=2, border_radius=6)
    texto = fuente.render(f"Vida: {jugador.vida}/{jugador.vida_maxima}", True, (255, 255, 255))
    pantalla.blit(texto, (x + ancho_barra + 12, y + 2))


def dibujar_barra_enemigo(pantalla, fuente_pequena, enemigo, cam_x, cam_y):
    if not enemigo.vivo or enemigo.vida_maxima <= 0:
        return
    r = enemigo.rect.move(-cam_x, -cam_y)
    ancho = r.width
    alto = 8
    x = r.left
    y = r.top - 14
    pygame.draw.rect(pantalla, (35, 35, 45), (x, y, ancho, alto), border_radius=4)
    prop = max(0.0, enemigo.vida / enemigo.vida_maxima)
    pygame.draw.rect(pantalla, (235, 65, 65), (x, y, int(ancho * prop), alto), border_radius=4)

    nombre = getattr(enemigo, "nombre", "")
    if nombre:
        etiq = fuente_pequena.render(nombre, True, (245, 235, 220))
        pantalla.blit(etiq, etiq.get_rect(center=(r.centerx, y - 11)))


def obtener_hitbox_ataque(jugador):
    ancho_golpe, alto_golpe = 40, 32
    y_golpe = jugador.rect.centery - alto_golpe // 2
    if jugador.mira_derecha:
        return pygame.Rect(jugador.rect.right, y_golpe, ancho_golpe, alto_golpe)
    return pygame.Rect(jugador.rect.left - ancho_golpe, y_golpe, ancho_golpe, alto_golpe)


def cargar_nivel_en_partida(numero_nivel, jugador_existente=None, ahora_ms=0, reintento=False):
    (
        ancho_mundo,
        titulo,
        subtitulo,
        color_fondo,
        plataformas_dinamicas,
        enemigos,
        objetos_moviles,
        recolectables,
    ) = crear_nivel(numero_nivel, ahora_ms)

    fondo_nivel = cargar_imagen_escalada([
        f"assets/fondo_nivel{numero_nivel}.jpeg",
        f"assets/fondo_nivel{numero_nivel}.png",
        "assets/fondo.jpeg",
        "assets/fondo.png",
    ])

    if jugador_existente is None:
        jugador = Player(INICIO_X, INICIO_Y, vida_maxima=100)
    else:
        jugador = jugador_existente
        jugador.x, jugador.y = float(INICIO_X), float(INICIO_Y)
        jugador.rect.topleft = (INICIO_X, INICIO_Y)
        jugador.velocidad_x = 0
        jugador.velocidad_y = 0
        jugador.en_suelo = False
        jugador.invencible_hasta = 0
        if reintento:
            jugador.vida = jugador.vida_maxima
        else:
            jugador.vida = min(jugador.vida_maxima, jugador.vida + 35)

    return (
        ancho_mundo,
        titulo,
        subtitulo,
        color_fondo,
        fondo_nivel,
        plataformas_dinamicas,
        enemigos,
        objetos_moviles,
        recolectables,
        jugador,
    )


def reiniciar_partida(ahora_ms=0):
    nivel_actual = 1
    (
        ancho_mundo,
        titulo,
        subtitulo,
        color_fondo,
        fondo_nivel,
        plataformas_dinamicas,
        enemigos,
        objetos_moviles,
        recolectables,
        jugador,
    ) = cargar_nivel_en_partida(nivel_actual, None, ahora_ms, reintento=False)
    return (
        nivel_actual,
        ancho_mundo,
        titulo,
        subtitulo,
        color_fondo,
        fondo_nivel,
        plataformas_dinamicas,
        enemigos,
        objetos_moviles,
        recolectables,
        jugador,
        0,     # atacando_hasta
        0,     # enemigos_derrotados
        25,    # monedas
        30,    # dano_base
        5.0,   # velocidad_base
        0,     # furia_hasta
        0,     # bonus_furia
        0,     # velocidad_hasta
        0.0,   # bonus_velocidad
        0,     # ultimo_choque_enemigos_ms
    )


def obtener_rect_boton_inicio():
    return pygame.Rect(ANCHO // 2 - 145, 455, 290, 56)


def dibujar_pantalla_inicio(pantalla, fondo_inicio, fuente_titulo, fuente_mediana, fuente, ahora_ms):
    if fondo_inicio is not None:
        pantalla.blit(fondo_inicio, (0, 0))
    else:
        pantalla.fill((12, 16, 32))
        velo = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        velo.fill((8, 12, 24, 150))
        pantalla.blit(velo, (0, 0))
        titulo = fuente_titulo.render("AETHELGARD", True, (255, 215, 95))
        pantalla.blit(titulo, titulo.get_rect(center=(ANCHO // 2, 185)))

    boton = obtener_rect_boton_inicio()
    mouse_pos = pygame.mouse.get_pos()
    hover = boton.collidepoint(mouse_pos)
    pulso = 0.5 + 0.5 * abs(((ahora_ms % 1400) / 700.0) - 1.0)

    color_relleno = (65, 50, 22) if hover else (28, 24, 38)
    color_borde = (255, 230, 120) if hover else (
        int(185 + 65 * pulso),
        int(155 + 60 * pulso),
        int(70 + 30 * pulso),
    )

    pygame.draw.rect(pantalla, color_relleno, boton, border_radius=12)
    pygame.draw.rect(pantalla, color_borde, boton, width=3, border_radius=12)

    txt_btn = fuente_mediana.render("COMENZAR", True, (255, 240, 175))
    pantalla.blit(txt_btn, txt_btn.get_rect(center=boton.center))


def dibujar_entrada(pantalla, fondo_lobby, fuente_titulo, fuente_mediana, fuente):
    if fondo_lobby is not None:
        pantalla.blit(fondo_lobby, (0, 0))
    else:
        pantalla.fill((18, 24, 42))

    velo = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
    velo.fill((8, 12, 24, 165))
    pantalla.blit(velo, (0, 0))

    panel = pygame.Rect(ANCHO // 2 - 360, 95, 720, 450)
    pygame.draw.rect(pantalla, (22, 28, 48, 230), panel, border_radius=16)
    pygame.draw.rect(pantalla, (110, 210, 255), panel, width=2, border_radius=16)

    t1 = fuente_titulo.render("AETHELGARD", True, (255, 220, 95))
    pantalla.blit(t1, t1.get_rect(center=(ANCHO // 2, 160)))

    t2 = fuente_mediana.render("Lobby — Aventura de 3 Niveles", True, (140, 225, 255))
    pantalla.blit(t2, t2.get_rect(center=(ANCHO // 2, 210)))

    lineas = [
        "[ENTER / ESPACIO]  Ver cinematica e iniciar Nivel 1",
        "[H]  Leer la historia completa del reino",
        "Controles:  A/D o Flechas = Mover  |  W/Espacio = Saltar",
        "Combate y Tienda:  J o E = Atacar  |  T = Abrir Tienda",
    ]
    for i, linea in enumerate(lineas):
        color = (250, 250, 250) if i < 2 else (200, 210, 230)
        surf = fuente.render(linea, True, color)
        pantalla.blit(surf, surf.get_rect(center=(ANCHO // 2, 285 + i * 44)))


def dibujar_historia(pantalla, fuente_titulo, fuente_mediana, fuente):
    pantalla.fill((14, 18, 34))
    marco = pygame.Rect(90, 70, ANCHO - 180, ALTO - 140)
    pygame.draw.rect(pantalla, (24, 30, 52), marco, border_radius=16)
    pygame.draw.rect(pantalla, (255, 205, 90), marco, width=2, border_radius=16)

    titulo = fuente_titulo.render("LA HISTORIA DE AETHELGARD", True, (255, 215, 90))
    pantalla.blit(titulo, titulo.get_rect(center=(ANCHO // 2, 125)))

    parrafos = [
        "Hace siglos, tres reliquias mantenian en paz las tierras de Aethelgard.",
        "Pero las legiones del Senor del Abismo rompieron el sello y tomaron",
        "el Bosque Nocturno, las Ruinas de Lava y la Fortaleza Oscura.",
        "",
        "Como ultimo caballero de la guardia, deberas cruzar los 3 territorios,",
        "recolectar monedas y cristales de poder, mejorar tus armas en la tienda",
        "y derrotar a cada guardian hasta restaurar la luz del reino.",
    ]
    for i, texto in enumerate(parrafos):
        surf = fuente.render(texto, True, (235, 240, 250))
        pantalla.blit(surf, surf.get_rect(center=(ANCHO // 2, 195 + i * 34)))

    pie = fuente_mediana.render("Presiona ENTER o ESPACIO para iniciar el Nivel 1", True, (110, 240, 150))
    pantalla.blit(pie, pie.get_rect(center=(ANCHO // 2, 505)))


def _dibujar_caballero_cinematica(
    pantalla, x, y, paso_ms, jugador=None, sprite_personaje=None, es_libre=False
):
    balanceo = int(4 * abs(((paso_ms % 500) / 250.0) - 1.0))
    cuerpo_y = y - balanceo

    if sprite_personaje is not None:
        rect = sprite_personaje.get_rect(midbottom=(x, cuerpo_y + 26))
        pantalla.blit(sprite_personaje, rect)
        return

    if jugador is not None and jugador.animaciones.get("caminar"):
        cuadros = jugador.animaciones["caminar"]
        img = cuadros[(paso_ms // 130) % len(cuadros)]
        img_esc = pygame.transform.smoothscale(img, (72, 72))
        rect = img_esc.get_rect(midbottom=(x, cuerpo_y + 26))
        pantalla.blit(img_esc, rect)
        return

    color_capa = (90, 195, 255) if es_libre else (210, 70, 70)
    pygame.draw.ellipse(pantalla, (10, 12, 20), (x - 18, y + 26, 36, 10))
    pygame.draw.polygon(
        pantalla,
        color_capa,
        [(x - 6, cuerpo_y - 8), (x - 24, cuerpo_y + 22), (x - 4, cuerpo_y + 22)],
    )
    pygame.draw.rect(pantalla, (195, 205, 220), (x - 11, cuerpo_y - 10, 22, 28), border_radius=5)
    pygame.draw.circle(pantalla, (220, 228, 240), (x, cuerpo_y - 18), 11)
    pygame.draw.rect(pantalla, (35, 40, 55), (x + 2, cuerpo_y - 21, 9, 5), border_radius=2)
    if es_libre:
        pygame.draw.line(pantalla, (255, 235, 130), (x + 12, cuerpo_y - 4), (x + 28, cuerpo_y - 34), 4)
    else:
        pygame.draw.line(pantalla, (215, 225, 240), (x + 12, cuerpo_y + 4), (x + 28, cuerpo_y - 10), 3)


def dibujar_cinematica_inicio(
    pantalla,
    fuente_mediana,
    fuente,
    progreso,
    ahora_ms,
    fondo_cinematica_inicio=None,
    jugador=None,
    sprite_personaje=None,
):
    p = max(0.0, min(1.0, progreso))

    if fondo_cinematica_inicio is not None:
        pantalla.blit(fondo_cinematica_inicio, (0, 0))
    else:
        r = int(28 * (1 - p) + 14 * p)
        g = int(46 * (1 - p) + 14 * p)
        b = int(58 * (1 - p) + 34 * p)
        pantalla.fill((r, g, b))

        pygame.draw.polygon(pantalla, (18, 28, 36), [(0, 470), (240, 270), (520, 470)])
        pygame.draw.polygon(pantalla, (22, 20, 38), [(430, 470), (740, 240), (960, 470)])
        pygame.draw.rect(pantalla, (25, 30, 42), (0, 470, ANCHO, ALTO - 470))

    cam_x = int(110 + p * (ANCHO - 220))
    _dibujar_caballero_cinematica(
        pantalla,
        cam_x,
        444,
        ahora_ms,
        jugador=jugador,
        sprite_personaje=sprite_personaje,
        es_libre=False,
    )

    if p < 0.35:
        subtitulo = "El Bosque Nocturno sucumbio ante las sombras..."
    elif p < 0.70:
        subtitulo = "Las Ruinas de Lava arden bajo el dominio del caos..."
    else:
        subtitulo = "En la Fortaleza del Abismo aguarda el juicio final."

    pygame.draw.rect(pantalla, (6, 8, 14), (0, 0, ANCHO, 64))
    pygame.draw.rect(pantalla, (6, 8, 14), (0, ALTO - 76, ANCHO, 76))

    txt = fuente_mediana.render(subtitulo, True, (255, 235, 165))
    pantalla.blit(txt, txt.get_rect(center=(ANCHO // 2, ALTO - 42)))

    pista = fuente.render("ENTER / ESPACIO para saltar cinematica", True, (185, 195, 215))
    pantalla.blit(pista, pista.get_rect(center=(ANCHO // 2, 32)))


def dibujar_cinematica_final(
    pantalla,
    fuente_titulo,
    fuente_mediana,
    fuente,
    progreso,
    ahora_ms,
    fondo_amanecer=None,
    jugador=None,
    sprite_personaje=None,
):
    p = max(0.0, min(1.0, progreso))

    if fondo_amanecer is not None:
        pantalla.blit(fondo_amanecer, (0, 0))
    else:
        for y in range(64, 470):
            t = (y - 64) / 406.0
            r = int(245 * (1 - t) + 125 * t)
            g = int(145 * (1 - t) + 195 * t)
            b = int(95 * (1 - t) + 245 * t)
            pygame.draw.line(pantalla, (r, g, b), (0, y), (ANCHO, y))

        sol_y = int(410 - p * 180)
        pygame.draw.circle(pantalla, (255, 235, 150), (780, sol_y), 62)

        muro_x = int(-60 - p * 160)
        pygame.draw.rect(pantalla, (38, 34, 52), (muro_x, 215, 230, 255))
        pygame.draw.rect(pantalla, (22, 20, 32), (muro_x + 150, 325, 60, 145))

        pygame.draw.rect(pantalla, (62, 138, 78), (0, 470, ANCHO, ALTO - 470))

    x_caballero = int(120 + p * 720)
    _dibujar_caballero_cinematica(
        pantalla,
        x_caballero,
        444,
        ahora_ms,
        jugador=jugador,
        sprite_personaje=sprite_personaje,
        es_libre=True,
    )

    if p < 0.45:
        linea = "Las sombras quedan atras al despuntar el alba..."
    elif p < 0.80:
        linea = "El caballero avanza hacia la luz del amanecer."
    else:
        linea = "¡LIBERTAD RESTAURADA EN AETHELGARD!"

    pygame.draw.rect(pantalla, (6, 8, 14), (0, 0, ANCHO, 64))
    pygame.draw.rect(pantalla, (6, 8, 14), (0, ALTO - 76, ANCHO, 76))

    if p >= 0.75:
        cabecera = fuente_titulo.render("¡LIBRE!", True, (130, 250, 165))
        pantalla.blit(cabecera, cabecera.get_rect(center=(ANCHO // 2, 115)))

    txt = fuente_mediana.render(linea, True, (255, 245, 190))
    pantalla.blit(txt, txt.get_rect(center=(ANCHO // 2, ALTO - 42)))

    pista = fuente.render("ENTER / ESPACIO para ir al inicio", True, (195, 210, 230))
    pantalla.blit(pista, pista.get_rect(center=(ANCHO // 2, 32)))


def dibujar_aviso_cambio_nivel(pantalla, fuente_titulo, fuente_mediana, fuente, nivel_completado, progreso):
    pantalla.fill((12, 16, 30))
    caja = pygame.Rect(120, 130, ANCHO - 240, 380)
    pygame.draw.rect(pantalla, (24, 32, 56), caja, border_radius=16)
    pygame.draw.rect(pantalla, (100, 225, 160), caja, width=2, border_radius=16)

    siguiente = nivel_completado + 1
    nombres_zona = {
        2: ("RUINAS DE LAVA", "Las plataformas solo duran 1 segundo tras pisarlas."),
        3: ("FORTALEZA DEL ABISMO", "Los enemigos te persiguen y las plataformas se mueven."),
    }
    zona, desc = nombres_zona.get(siguiente, ("SIGUIENTE ZONA", "Preparando el siguiente desafio..."))

    t1 = fuente_titulo.render(f"¡NIVEL {nivel_completado} COMPLETADO!", True, (95, 240, 135))
    pantalla.blit(t1, t1.get_rect(center=(ANCHO // 2, 195)))

    t2 = fuente_mediana.render(f"Cambiando al Nivel {siguiente}: {zona}", True, (255, 220, 95))
    pantalla.blit(t2, t2.get_rect(center=(ANCHO // 2, 260)))

    t3 = fuente.render(desc, True, (230, 235, 245))
    pantalla.blit(t3, t3.get_rect(center=(ANCHO // 2, 310)))

    bx, by, bw, bh = ANCHO // 2 - 200, 380, 400, 16
    pygame.draw.rect(pantalla, (45, 55, 80), (bx, by, bw, bh), border_radius=8)
    pygame.draw.rect(pantalla, (100, 225, 160), (bx, by, int(bw * min(1.0, progreso)), bh), border_radius=8)


def dibujar_tienda(pantalla, fuente_titulo, fuente, monedas, dano_base, velocidad_base, mensaje_tienda):
    velo = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
    velo.fill((10, 12, 22, 215))
    pantalla.blit(velo, (0, 0))

    caja = pygame.Rect(ANCHO // 2 - 340, 85, 680, 460)
    pygame.draw.rect(pantalla, (26, 32, 52), caja, border_radius=14)
    pygame.draw.rect(pantalla, (120, 210, 255), caja, width=2, border_radius=14)

    titulo = fuente_titulo.render("TIENDA DEL HERRERO", True, (255, 215, 80))
    pantalla.blit(titulo, titulo.get_rect(center=(ANCHO // 2, 130)))

    stats = fuente.render(
        f"Monedas: {monedas}   |   Dano: {dano_base}   |   Velocidad: {velocidad_base:.1f}",
        True,
        (150, 240, 255),
    )
    pantalla.blit(stats, stats.get_rect(center=(ANCHO // 2, 180)))

    articulos = [
        "[1] Espada Forjada (+15 Dano permanente) - 25 monedas",
        "[2] Botas del Viento (+1.5 Velocidad permanente) - 25 monedas",
        "[3] Pocion de Vida (+50 Vida) - 20 monedas",
        "[4] Armadura Pesada (+25 Vida Max y +25 Vida) - 35 monedas",
    ]
    for i, texto_art in enumerate(articulos):
        surf = fuente.render(texto_art, True, (245, 245, 245))
        pantalla.blit(surf, (ANCHO // 2 - 295, 235 + i * 48))

    if mensaje_tienda:
        msg = fuente.render(mensaje_tienda, True, (110, 245, 130))
        pantalla.blit(msg, msg.get_rect(center=(ANCHO // 2, 442)))

    pie = fuente.render("Presiona T o ESC para volver al combate", True, (205, 210, 225))
    pantalla.blit(pie, pie.get_rect(center=(ANCHO // 2, 498)))


def dibujar_cartel_final(pantalla, fuente_titulo, fuente, titulo, color_titulo, subtitulo):
    velo = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
    velo.fill((10, 12, 20, 185))
    pantalla.blit(velo, (0, 0))

    cartel = fuente_titulo.render(titulo, True, color_titulo)
    pantalla.blit(cartel, cartel.get_rect(center=(ANCHO // 2, ALTO // 2 - 25)))

    aviso = fuente.render(subtitulo, True, (245, 245, 245))
    pantalla.blit(aviso, aviso.get_rect(center=(ANCHO // 2, ALTO // 2 + 25)))


def dibujar_plataformas_dinamicas(
    dibujador, fuente_pequena, pantalla, plataformas_dinamicas, cam_x, cam_y, ahora_ms, nivel=None
):
    activas_desplazadas = [p.rect.move(-cam_x, -cam_y) for p in plataformas_dinamicas if p.activa]
    try:
        dibujador.dibujar(pantalla, activas_desplazadas, nivel=nivel)
    except TypeError:
        dibujador.dibujar(pantalla, activas_desplazadas)

    for p in plataformas_dinamicas:
        if not p.activa:
            r = p.rect.move(-cam_x, -cam_y)
            pygame.draw.rect(pantalla, (150, 90, 90), r, width=1, border_radius=4)


def dibujar_enemigo_camara(enemigo, pantalla, cam_x, cam_y):
    if not enemigo.vivo:
        return
    imagen = (
        enemigo.imagen_base
        if enemigo.direccion >= 0
        else pygame.transform.flip(enemigo.imagen_base, True, False)
    )
    pantalla.blit(imagen, enemigo.rect.move(-cam_x, -cam_y))


def dibujar_objeto_camara(objeto, pantalla, cam_x, cam_y):
    imagen_rotada = pygame.transform.rotate(objeto.imagen_base, objeto.angulo)
    rect_rotado = imagen_rotada.get_rect(center=objeto.rect.center).move(-cam_x, -cam_y)
    pantalla.blit(imagen_rotada, rect_rotado)


def dibujar_jugador_camara(jugador, pantalla, cam_x, cam_y):
    ahora = pygame.time.get_ticks()
    if jugador.esta_invencible(ahora) and (ahora // 90) % 2 == 0:
        return

    cuadros = jugador.animaciones[jugador.estado]
    if not cuadros:
        pygame.draw.rect(
            pantalla, (255, 190, 70), jugador.rect.move(-cam_x, -cam_y), border_radius=6
        )
        return
    imagen = cuadros[int(jugador.cuadro)]
    if not jugador.mira_derecha:
        imagen = pygame.transform.flip(imagen, True, False)
    posicion = imagen.get_rect(midbottom=jugador.rect.midbottom).move(-cam_x, -cam_y)
    mascara = pygame.mask.from_surface(imagen)
    contorno = mascara.to_surface(setcolor=(207, 192, 161, 210), unsetcolor=(0, 0, 0, 0))
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        pantalla.blit(contorno, posicion.move(dx, dy))
    pantalla.blit(imagen, posicion)


def main():
    pygame.init()
    pantalla = pygame.display.set_mode((ANCHO, ALTO))
    pygame.display.set_caption("Aethelgard - 3 Niveles")
    reloj = pygame.time.Clock()
    fuente_pequena = pygame.font.SysFont(None, 20)
    fuente = pygame.font.SysFont(None, 26)
    fuente_mediana = pygame.font.SysFont(None, 34)
    fuente_titulo = pygame.font.SysFont(None, 56)

    fondo_inicio = cargar_imagen_escalada([
        "assets/inicio_aethelgard.png",
        "assets/inicio_aethelgard.jpeg",
        "assets/portada.png",
        "assets/portada.jpeg",
    ])
    fondo_lobby = cargar_imagen_escalada(["assets/lobby.png", "assets/fondo.jpeg", "assets/fondo.png"])
    fondo_cinematica_inicio = cargar_imagen_escalada([
        "assets/fondo_cinematica_inicio.png",
        "assets/fondo_cinematica_inicio.jpg",
        "assets/fondo_cinematica_inicio.jpeg",
    ])
    fondo_amanecer = cargar_imagen_escalada([
        "assets/fondo_amanecer.png",
        "assets/fondo_amanecer.jpg",
        "assets/fondo_amanecer.jpeg",
        "assets/amanecer.png",
        "assets/amanecer.jpeg",
    ])
    sprite_personaje = cargar_imagen_escalada(
        [
            "assets/caballero_libertad.png",
            "assets/caballero_libertad.jpeg",
            "assets/personaje_libertad.png",
            "assets/personaje_libertad.jpeg",
        ],
        tamano=(84, 96),
        alpha=True,
    )
    dibujador = DibujadorPlataformas()
    musica = GestorMusicaNiveles()

    (
        nivel_actual,
        ancho_mundo,
        titulo_nivel,
        subtitulo_nivel,
        color_fondo,
        fondo_nivel,
        plataformas_dinamicas,
        enemigos,
        objetos_moviles,
        recolectables,
        jugador,
        atacando_hasta,
        enemigos_derrotados,
        monedas,
        dano_base,
        velocidad_base,
        furia_hasta,
        bonus_furia,
        velocidad_hasta,
        bonus_velocidad,
        ultimo_choque_enemigos_ms,
    ) = reiniciar_partida(pygame.time.get_ticks())

    estado_juego = "inicio"
    inicio_estado_ms = 0
    mensaje_aviso = ""
    aviso_hasta = 0
    mensaje_tienda = ""

    def mostrar_aviso(texto, duracion=1700):
        nonlocal mensaje_aviso, aviso_hasta
        mensaje_aviso = texto
        aviso_hasta = pygame.time.get_ticks() + duracion

    def ir_al_lobby(ahora_ms):
        nonlocal nivel_actual, ancho_mundo, titulo_nivel, subtitulo_nivel
        nonlocal color_fondo, fondo_nivel, plataformas_dinamicas, enemigos
        nonlocal objetos_moviles, recolectables, jugador, atacando_hasta
        nonlocal enemigos_derrotados, monedas, dano_base, velocidad_base
        nonlocal furia_hasta, bonus_furia, velocidad_hasta, bonus_velocidad
        nonlocal ultimo_choque_enemigos_ms, estado_juego

        (
            nivel_actual,
            ancho_mundo,
            titulo_nivel,
            subtitulo_nivel,
            color_fondo,
            fondo_nivel,
            plataformas_dinamicas,
            enemigos,
            objetos_moviles,
            recolectables,
            jugador,
            atacando_hasta,
            enemigos_derrotados,
            monedas,
            dano_base,
            velocidad_base,
            furia_hasta,
            bonus_furia,
            velocidad_hasta,
            bonus_velocidad,
            ultimo_choque_enemigos_ms,
        ) = reiniciar_partida(ahora_ms)
        estado_juego = "entrada"

    def iniciar_jugando(ahora_ms):
        nonlocal estado_juego
        for p in plataformas_dinamicas:
            p.reiniciar(ahora_ms)
        estado_juego = "jugando"
        mostrar_aviso(titulo_nivel, 2200)

    while True:
        ahora = pygame.time.get_ticks()

        if estado_juego in ("inicio", "entrada", "historia", "cinematica_inicio"):
            musica.reproducir("lobby")
        elif estado_juego == "cinematica_final":
            musica.reproducir("lobby")
        else:
            musica.reproducir(nivel_actual)

        dano_actual = dano_base + (bonus_furia if ahora < furia_hasta else 0)
        velocidad_actual = velocidad_base + (bonus_velocidad if ahora < velocidad_hasta else 0.0)
        jugador.velocidad_movimiento = velocidad_actual

        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
                if estado_juego == "inicio" and obtener_rect_boton_inicio().collidepoint(evento.pos):
                    ir_al_lobby(ahora)

            if evento.type == pygame.KEYDOWN:
                if estado_juego == "inicio":
                    if evento.key in (pygame.K_RETURN, pygame.K_SPACE):
                        ir_al_lobby(ahora)

                elif estado_juego == "entrada":
                    if evento.key == pygame.K_h:
                        estado_juego = "historia"
                    elif evento.key in (pygame.K_RETURN, pygame.K_SPACE):
                        ir_al_lobby(ahora)
                        estado_juego = "cinematica_inicio"
                        inicio_estado_ms = ahora

                elif estado_juego == "historia":
                    if evento.key in (pygame.K_RETURN, pygame.K_SPACE):
                        estado_juego = "cinematica_inicio"
                        inicio_estado_ms = ahora

                elif estado_juego == "cinematica_inicio":
                    if evento.key in (pygame.K_RETURN, pygame.K_SPACE):
                        iniciar_jugando(ahora)

                elif estado_juego == "cinematica_final":
                    if evento.key in (pygame.K_RETURN, pygame.K_SPACE):
                        estado_juego = "inicio"

                elif estado_juego == "jugando" and jugador.vida > 0:
                    if evento.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        jugador.saltar()
                    if evento.key in (pygame.K_j, pygame.K_e):
                        atacando_hasta = ahora + 180
                    if evento.key == pygame.K_t:
                        mensaje_tienda = ""
                        estado_juego = "tienda"

                elif estado_juego == "tienda":
                    if evento.key in (pygame.K_t, pygame.K_ESCAPE):
                        estado_juego = "jugando"
                    elif evento.key == pygame.K_1:
                        if monedas >= 25:
                            monedas -= 25
                            dano_base += 15
                            mensaje_tienda = "Espada Forjada adquirida (+15 Dano)"
                        else:
                            mensaje_tienda = "Necesitas 25 monedas"
                    elif evento.key == pygame.K_2:
                        if monedas >= 25:
                            monedas -= 25
                            velocidad_base += 1.5
                            mensaje_tienda = "Botas del Viento adquiridas (+1.5 Vel)"
                        else:
                            mensaje_tienda = "Necesitas 25 monedas"
                    elif evento.key == pygame.K_3:
                        if monedas >= 20:
                            monedas -= 20
                            jugador.vida = min(jugador.vida_maxima, jugador.vida + 50)
                            mensaje_tienda = "Pocion de Vida usada (+50 Vida)"
                        else:
                            mensaje_tienda = "Necesitas 20 monedas"
                    elif evento.key == pygame.K_4:
                        if monedas >= 35:
                            monedas -= 35
                            jugador.vida_maxima += 25
                            jugador.vida = min(jugador.vida_maxima, jugador.vida + 25)
                            mensaje_tienda = "Armadura Pesada adquirida (+25 Vida Max)"
                        else:
                            mensaje_tienda = "Necesitas 35 monedas"

        if estado_juego == "cinematica_inicio":
            if ahora - inicio_estado_ms >= DURACION_CINEMATICA_INICIO_MS:
                iniciar_jugando(ahora)

        elif estado_juego == "cinematica_final":
            if ahora - inicio_estado_ms >= DURACION_CINEMATICA_FINAL_MS:
                estado_juego = "inicio"

        elif estado_juego == "jugando" and jugador.vida > 0:
            for p in plataformas_dinamicas:
                p.actualizar(ahora, jugador)

            plataformas_activas = [p.rect for p in plataformas_dinamicas if p.activa]
            jugador.actualizar(pygame.key.get_pressed(), plataformas_activas, ancho_mundo)

            for enemigo in enemigos:
                enemigo.actualizar(jugador)

            for objeto in objetos_moviles:
                objeto.actualizar(ancho_mundo, ALTO)

            for item in recolectables:
                if not item.recogido and jugador.rect.colliderect(item.rect):
                    item.recogido = True
                    if item.tipo == "moneda":
                        monedas += item.valor
                        mostrar_aviso(f"+{item.valor} monedas")
                    elif item.tipo == "pocion":
                        jugador.vida = min(jugador.vida_maxima, jugador.vida + item.valor)
                        mostrar_aviso(f"+{item.valor} vida")
                    elif item.tipo == "furia":
                        bonus_furia = item.valor
                        furia_hasta = ahora + item.duracion_ms
                        mostrar_aviso(f"Furia activa (+{item.valor} dano)")
                    elif item.tipo == "velocidad":
                        bonus_velocidad = item.valor
                        velocidad_hasta = ahora + item.duracion_ms
                        mostrar_aviso(f"Velocidad activa (+{item.valor:.1f})")

            if ahora < atacando_hasta:
                hitbox = obtener_hitbox_ataque(jugador)
                for enemigo in enemigos:
                    if enemigo.vivo and hitbox.colliderect(enemigo.rect):
                        if enemigo.recibir_dano(dano_actual):
                            enemigos_derrotados += 1
                            monedas += 15
                            mostrar_aviso(f"{enemigo.nombre} derrotado (+15 monedas)")

            if ahora - ultimo_choque_enemigos_ms >= 650:
                hubo_choque = False
                for i in range(len(enemigos)):
                    if not enemigos[i].vivo:
                        continue
                    for j in range(i + 1, len(enemigos)):
                        if not enemigos[j].vivo:
                            continue
                        if enemigos[i].rect.colliderect(enemigos[j].rect):
                            if enemigos[i].recibir_dano(8):
                                enemigos_derrotados += 1
                            if enemigos[j].recibir_dano(8):
                                enemigos_derrotados += 1
                            hubo_choque = True
                if hubo_choque:
                    ultimo_choque_enemigos_ms = ahora

            for enemigo in enemigos:
                if enemigo.vivo and jugador.rect.colliderect(enemigo.rect):
                    cayendo_encima = (
                        jugador.velocidad_y > 0
                        and jugador.rect.bottom <= enemigo.rect.centery + 12
                    )
                    if cayendo_encima:
                        if enemigo.recibir_dano(dano_actual):
                            enemigos_derrotados += 1
                            monedas += 15
                            mostrar_aviso(f"{enemigo.nombre} derrotado (+15 monedas)")
                        jugador.velocidad_y = -11
                    else:
                        if jugador.recibir_dano(enemigo.dano_ataque):
                            mostrar_aviso(f"{enemigo.nombre} te golpeo (-{enemigo.dano_ataque})")

            for objeto in objetos_moviles:
                if jugador.rect.colliderect(objeto.rect):
                    if jugador.recibir_dano(objeto.dano):
                        mostrar_aviso(f"Trampa (-{objeto.dano} vida)")

            if jugador.rect.top > ALTO:
                jugador.vida = 0

            if jugador.vida <= 0:
                estado_juego = "lose"
                inicio_estado_ms = ahora
            elif all(not enemigo.vivo for enemigo in enemigos):
                if nivel_actual < 3:
                    estado_juego = "cambio_nivel"
                    inicio_estado_ms = ahora
                else:
                    estado_juego = "win"
                    inicio_estado_ms = ahora

        elif estado_juego == "cambio_nivel":
            if ahora - inicio_estado_ms >= DURACION_AVISO_NIVEL_MS:
                nivel_actual += 1
                (
                    ancho_mundo,
                    titulo_nivel,
                    subtitulo_nivel,
                    color_fondo,
                    fondo_nivel,
                    plataformas_dinamicas,
                    enemigos,
                    objetos_moviles,
                    recolectables,
                    jugador,
                ) = cargar_nivel_en_partida(nivel_actual, jugador, ahora, reintento=False)
                atacando_hasta = 0
                estado_juego = "jugando"
                mostrar_aviso(titulo_nivel, 2200)

        elif estado_juego == "lose":
            if ahora - inicio_estado_ms >= DURACION_RESULTADO_MS:
                (
                    ancho_mundo,
                    titulo_nivel,
                    subtitulo_nivel,
                    color_fondo,
                    fondo_nivel,
                    plataformas_dinamicas,
                    enemigos,
                    objetos_moviles,
                    recolectables,
                    jugador,
                ) = cargar_nivel_en_partida(nivel_actual, jugador, ahora, reintento=True)
                atacando_hasta = 0
                ultimo_choque_enemigos_ms = 0
                estado_juego = "jugando"
                mostrar_aviso(f"Reintentando {titulo_nivel}", 2000)

        elif estado_juego == "win":
            if ahora - inicio_estado_ms >= DURACION_RESULTADO_MS:
                estado_juego = "cinematica_final"
                inicio_estado_ms = ahora

        # --- RENDERIZADO ---
        if estado_juego == "inicio":
            dibujar_pantalla_inicio(
                pantalla, fondo_inicio, fuente_titulo, fuente_mediana, fuente, ahora
            )
        elif estado_juego == "entrada":
            dibujar_entrada(pantalla, fondo_lobby, fuente_titulo, fuente_mediana, fuente)
        elif estado_juego == "historia":
            dibujar_historia(pantalla, fuente_titulo, fuente_mediana, fuente)
        elif estado_juego == "cinematica_inicio":
            progreso = (ahora - inicio_estado_ms) / DURACION_CINEMATICA_INICIO_MS
            dibujar_cinematica_inicio(
                pantalla,
                fuente_mediana,
                fuente,
                progreso,
                ahora,
                fondo_cinematica_inicio=fondo_cinematica_inicio,
                jugador=jugador,
                sprite_personaje=sprite_personaje,
            )
        elif estado_juego == "cinematica_final":
            progreso = (ahora - inicio_estado_ms) / DURACION_CINEMATICA_FINAL_MS
            dibujar_cinematica_final(
                pantalla,
                fuente_titulo,
                fuente_mediana,
                fuente,
                progreso,
                ahora,
                fondo_amanecer=fondo_amanecer,
                jugador=jugador,
                sprite_personaje=sprite_personaje,
            )
        elif estado_juego == "cambio_nivel":
            progreso = (ahora - inicio_estado_ms) / DURACION_AVISO_NIVEL_MS
            dibujar_aviso_cambio_nivel(
                pantalla, fuente_titulo, fuente_mediana, fuente, nivel_actual, progreso
            )
        else:
            cam_x, cam_y = calcular_camara(jugador, ancho_mundo)

            if fondo_nivel is None:
                pantalla.fill(color_fondo)
            else:
                pantalla.blit(fondo_nivel, (0, 0))

            dibujar_plataformas_dinamicas(
                dibujador,
                fuente_pequena,
                pantalla,
                plataformas_dinamicas,
                cam_x,
                cam_y,
                ahora,
                nivel=nivel_actual,
            )

            for item in recolectables:
                item.dibujar(pantalla, cam_x, cam_y)

            for objeto in objetos_moviles:
                dibujar_objeto_camara(objeto, pantalla, cam_x, cam_y)

            for enemigo in enemigos:
                dibujar_enemigo_camara(enemigo, pantalla, cam_x, cam_y)
                dibujar_barra_enemigo(pantalla, fuente_pequena, enemigo, cam_x, cam_y)

            dibujar_jugador_camara(jugador, pantalla, cam_x, cam_y)

            if estado_juego == "jugando" and ahora < atacando_hasta and jugador.vida > 0:
                hitbox_pantalla = obtener_hitbox_ataque(jugador).move(-cam_x, -cam_y)
                pygame.draw.rect(
                    pantalla, (255, 225, 90), hitbox_pantalla, width=3, border_radius=4
                )

            dibujar_vida(pantalla, fuente, jugador)
            pantalla.blit(
                fuente.render(f"Enemigos derrotados: {enemigos_derrotados}", True, (255, 255, 255)),
                (20, 52),
            )
            pantalla.blit(
                fuente.render(
                    f"Monedas: {monedas}  |  Dano: {dano_actual}  |  [T] Tienda",
                    True,
                    (255, 220, 90),
                ),
                (20, 80),
            )
            pantalla.blit(
                fuente.render(f"{titulo_nivel}  —  {subtitulo_nivel}", True, (185, 235, 255)),
                (20, 108),
            )

            if ahora < aviso_hasta and mensaje_aviso:
                aviso_surf = fuente_mediana.render(mensaje_aviso, True, (255, 245, 160))
                pantalla.blit(aviso_surf, aviso_surf.get_rect(center=(ANCHO // 2, 155)))

            if estado_juego == "tienda":
                dibujar_tienda(
                    pantalla, fuente_titulo, fuente, monedas, dano_base, velocidad_base, mensaje_tienda
                )
            elif estado_juego == "win":
                dibujar_cartel_final(
                    pantalla,
                    fuente_titulo,
                    fuente,
                    "¡VICTORIA! REINO LIBERADO",
                    (90, 240, 125),
                    "Preparando cinematica de libertad...",
                )
            elif estado_juego == "lose":
                dibujar_cartel_final(
                    pantalla,
                    fuente_titulo,
                    fuente,
                    "DERROTA - HAS CAIDO EN COMBATE",
                    (255, 85, 85),
                    f"Reiniciando el Nivel {nivel_actual}...",
                )

        pygame.display.flip()
        reloj.tick(FPS)


if __name__ == "__main__":
    main()
    
    