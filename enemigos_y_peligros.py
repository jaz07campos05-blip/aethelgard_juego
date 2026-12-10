from pathlib import Path
import pygame

BASE_DIR = Path(__file__).resolve().parent


class Enemigo:
    """Enemigo que patrulla o sigue al jugador, ataca al tocarlo y puede ser derrotado."""

    def __init__(
        self,
        x,
        y,
        ancho=96,
        alto=96,
        vida=30,
        dano_ataque=20,
        velocidad=2,
        rango_patrulla=120,
        ruta_imagen="assets/enemy/enemigo.png",
    ):
        self.rect = pygame.Rect(x, y, ancho, alto)
        self.vida_maxima = vida
        self.vida = vida
        self.dano_ataque = dano_ataque
        self.velocidad = velocidad
        self.x_inicial = x
        self.rango_patrulla = rango_patrulla
        self.direccion = 1  # 1 = derecha, -1 = izquierda
        self.vivo = True
        self.imagen_base = self._cargar_imagen(ruta_imagen, ancho, alto)

    def _cargar_imagen(self, ruta_relativa, ancho, alto):
        if ruta_relativa:
            ruta = BASE_DIR / ruta_relativa
            if ruta.is_file():
                img = pygame.image.load(str(ruta)).convert_alpha()
                return pygame.transform.smoothscale(img, (ancho, alto))

        surf = pygame.Surface((ancho, alto), pygame.SRCALPHA)
        pygame.draw.rect(surf, (195, 50, 60), surf.get_rect(), border_radius=8)
        pygame.draw.circle(surf, (255, 230, 80), (ancho // 3, alto // 3), 5)
        pygame.draw.circle(surf, (255, 230, 80), (2 * ancho // 3, alto // 3), 5)
        return surf

    def recibir_dano(self, cantidad):
        if not self.vivo:
            return True
        self.vida -= cantidad
        if self.vida <= 0:
            self.vida = 0
            self.vivo = False
            return True
        return False

    def actualizar(self, jugador=None):
        if not self.vivo:
            return

        if jugador is not None:
            diferencia_x = jugador.rect.centerx - self.rect.centerx
            if abs(diferencia_x) > 4:
                self.direccion = 1 if diferencia_x > 0 else -1
                self.rect.x += int(self.velocidad * self.direccion)
            return

        self.rect.x += self.velocidad * self.direccion
        if self.rect.x >= self.x_inicial + self.rango_patrulla:
            self.rect.x = self.x_inicial + self.rango_patrulla
            self.direccion = -1
        elif self.rect.x <= self.x_inicial - self.rango_patrulla:
            self.rect.x = self.x_inicial - self.rango_patrulla
            self.direccion = 1

    def dibujar(self, pantalla):
        if not self.vivo:
            return
        imagen = (
            self.imagen_base
            if self.direccion >= 0
            else pygame.transform.flip(self.imagen_base, True, False)
        )
        pantalla.blit(imagen, self.rect)


class ObjetoMovilPeligroso:
    """Objeto que se mueve por toda la pantalla y daña al personaje al tocarlo."""

    def __init__(
        self,
        x,
        y,
        ancho=40,
        alto=40,
        dano=25,
        velocidad_x=2.5,
        velocidad_y=2.0,
        rango_movimiento=110,
        ruta_imagen="assets/hazards/bolafuego.png",
    ):
        self.rect = pygame.Rect(x, y, ancho, alto)
        self.dano = dano
        self.velocidad_x = velocidad_x
        self.velocidad_y = velocidad_y
        self.x_inicial = float(x)
        self.y_inicial = float(y)
        self.pos_x = float(x)
        self.pos_y = float(y)
        self.rango_movimiento = rango_movimiento
        self.direccion = 1
        self.imagen_base = self._cargar_imagen(ruta_imagen, ancho, alto)
        self.angulo = 0.0

    def _cargar_imagen(self, ruta_relativa, ancho, alto):
        if ruta_relativa:
            ruta = BASE_DIR / ruta_relativa
            if ruta.is_file():
                img = pygame.image.load(str(ruta)).convert_alpha()
                return pygame.transform.smoothscale(img, (ancho, alto))

        surf = pygame.Surface((ancho, alto), pygame.SRCALPHA)
        centro = (ancho // 2, alto // 2)
        radio = min(ancho, alto) // 2 - 2
        pygame.draw.circle(surf, (230, 85, 45), centro, radio)
        pygame.draw.circle(surf, (255, 220, 90), centro, max(3, radio // 3))
        return surf

    def actualizar(self, ancho_pantalla=960, alto_pantalla=640):
        self.pos_x += self.velocidad_x
        self.pos_y += self.velocidad_y

        if self.pos_x <= 0:
            self.pos_x = 0.0
            self.velocidad_x = abs(self.velocidad_x)
        elif self.pos_x + self.rect.width >= ancho_pantalla:
            self.pos_x = float(ancho_pantalla - self.rect.width)
            self.velocidad_x = -abs(self.velocidad_x)

        if self.pos_y <= 0:
            self.pos_y = 0.0
            self.velocidad_y = abs(self.velocidad_y)
        elif self.pos_y + self.rect.height >= alto_pantalla:
            self.pos_y = float(alto_pantalla - self.rect.height)
            self.velocidad_y = -abs(self.velocidad_y)

        self.rect.x = int(self.pos_x)
        self.rect.y = int(self.pos_y)
        self.angulo = (self.angulo + 8) % 360

    def dibujar(self, pantalla):
        imagen_rotada = pygame.transform.rotate(self.imagen_base, self.angulo)
        rect_rotado = imagen_rotada.get_rect(center=self.rect.center)
        pantalla.blit(imagen_rotada, rect_rotado)