"""Geometria simples sobre polilinhas (lon, lat) em projeção local plana, suficiente para a escala da malha."""
import numpy as np

RAIO_TERRA_M = 6_371_000


def haversine_m(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * RAIO_TERRA_M * np.arcsin(np.sqrt(a))


class Polilinha:
    """Polilinha com distância acumulada, para projetar pontos e interpolar posições."""

    def __init__(self, coords_lon_lat):
        c = np.asarray(coords_lon_lat, dtype=float)
        self.lon, self.lat = c[:, 0], c[:, 1]
        self.lat0 = np.radians(self.lat.mean())
        self.x, self.y = self._plano(self.lat, self.lon)
        seg = np.hypot(np.diff(self.x), np.diff(self.y))
        self.acum = np.concatenate([[0.0], np.cumsum(seg)])
        self.comprimento_m = float(self.acum[-1])

    def _plano(self, lat, lon):
        x = np.radians(lon) * np.cos(self.lat0) * RAIO_TERRA_M
        y = np.radians(lat) * RAIO_TERRA_M
        return x, y

    def projetar(self, lat, lon):
        """Distância (m) de cada ponto até a linha e posição relativa (0-1) do ponto mais próximo."""
        px, py = self._plano(np.asarray(lat), np.asarray(lon))
        ax, ay = self.x[:-1], self.y[:-1]
        dx, dy = np.diff(self.x), np.diff(self.y)
        comp2 = np.where(dx**2 + dy**2 == 0, 1e-9, dx**2 + dy**2)
        melhor_d = np.full(px.shape, np.inf)
        melhor_s = np.zeros(px.shape)
        for i in range(len(ax)):  # laço por segmento, vetorizado nos pontos
            t = np.clip(((px - ax[i]) * dx[i] + (py - ay[i]) * dy[i]) / comp2[i], 0, 1)
            d = np.hypot(px - (ax[i] + t * dx[i]), py - (ay[i] + t * dy[i]))
            m = d < melhor_d
            melhor_d[m] = d[m]
            melhor_s[m] = self.acum[i] + t[m] * np.sqrt(comp2[i])
        return melhor_d, melhor_s / self.comprimento_m

    def ponto(self, frac):
        """Latitude e longitude na posição relativa frac (0-1) ao longo da linha."""
        s = np.clip(np.asarray(frac), 0, 1) * self.comprimento_m
        return np.interp(s, self.acum, self.lat), np.interp(s, self.acum, self.lon)
