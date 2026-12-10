from pathlib import Path
import pygame


class DibujadorPlataformas:
    """Dibuja las plataformas; los Rect del nivel conservan sus colisiones."""

    def __init__(self):
        self.base = Path(__file__).resolve().parent / "assets"
        self.imagenes_por_nivel = {}
        self.imagen_por_defecto = None
        self.cache = {}

        ruta_defecto = self.base / "plataforma.png"
        if ruta_defecto.is_file():
            self.imagen_por_defecto = self._cargar_recortada(ruta_defecto)

        for nivel in (1, 2, 3):
            for nombre in (
                f"plataforma_nivel{nivel}.png",
                f"plataforma_nivel{nivel}.jpg",
                f"plataforma_nivel{nivel}.jpeg",
            ):
                ruta = self.base / nombre
                if ruta.is_file():
                    self.imagenes_por_nivel[nivel] = self._cargar_recortada(ruta)
                    break

    def _cargar_recortada(self, ruta):
        imagen = pygame.image.load(str(ruta)).convert_alpha()
        limites = imagen.get_bounding_rect(min_alpha=30)
        if limites.width and limites.height:
            return imagen.subsurface(limites).copy()
        return imagen

    def _obtener_imagen_base(self, nivel=None):
        if nivel is not None and nivel in self.imagenes_por_nivel:
            return self.imagenes_por_nivel[nivel]
        return self.imagen_por_defecto

    def _imagen_escalada(self, imagen_base, ancho, alto):
        clave = (id(imagen_base), ancho, alto)
        if clave not in self.cache:
            self.cache[clave] = pygame.transform.smoothscale(imagen_base, (ancho, alto))
        return self.cache[clave]

    def dibujar(self, pantalla, plataformas, nivel=None):
        imagen_base = self._obtener_imagen_base(nivel)
        for rect in plataformas:
            if imagen_base is None:
                pygame.draw.rect(pantalla, (100, 190, 120), rect, border_radius=4)
            elif rect.width > 300:
                for x in range(rect.left, rect.right, 160):
                    ancho = min(160, rect.right - x)
                    pantalla.blit(
                        self._imagen_escalada(imagen_base, ancho, rect.height), (x, rect.top)
                    )
            else:
                pantalla.blit(
                    self._imagen_escalada(imagen_base, rect.width, rect.height), rect.topleft
                )
                