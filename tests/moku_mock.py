"""
moku_mock.py
============
Simulador local do Moku:Go para testar moku_mode_scan.py sem hardware.

Imita o comportamento de:
  - MultiInstrument
  - WaveformGenerator
  - LockInAmp  (com streaming realista de X e Y)

Como usar:
  1. Coloque este arquivo na mesma pasta que moku_mode_scan.py
  2. No topo de moku_mode_scan.py, substitua:

        from moku.instruments import LockInAmp, MultiInstrument, WaveformGenerator

     por:

        from moku_mock import LockInAmp, MultiInstrument, WaveformGenerator

  3. Rode normalmente:  python moku_mode_scan.py
"""

import math
import random
import time

# ══════════════════════════════════════════════════════
#  Parâmetros do sinal simulado
# ══════════════════════════════════════════════════════
# Cada modo HG(m,n) tem uma amplitude X diferente para simular dados reais
# X_modo[m][n] = valor em Volts que o LIA "mediria"
X_MODO = {
    (0, 0): 0.850,
    (1, 0): 0.320,
    (0, 1): 0.310,
    (1, 1): 0.120,
    (2, 0): 0.095,
    (0, 2): 0.092,
    (2, 1): 0.041,
    (1, 2): 0.039,
}
RUIDO_STD = 0.005          # Volts — desvio padrão do ruído simulado
FASE_SIMULADA = 0.18        # rad  — fase entre X e Y simulada

_modo_atual = (0, 0)        # atualizado por att_mode_hg()


def _set_modo(m, n):
    global _modo_atual
    _modo_atual = (m, n)


# ══════════════════════════════════════════════════════
#  WaveformGenerator (mock)
# ══════════════════════════════════════════════════════
class WaveformGenerator:
    def __init__(self):
        self._cfg = {}

    def generate_waveform(self, channel, type, frequency, amplitude, **kwargs):
        self._cfg[channel] = dict(type=type, frequency=frequency, amplitude=amplitude)
        print(f"    [WG-mock] ch{channel}: {type}  {frequency/1e3:.3f} kHz  {amplitude} Vpp")


# ══════════════════════════════════════════════════════
#  LockInAmp (mock) — com streaming realista
# ══════════════════════════════════════════════════════
class LockInAmp:
    def __init__(self):
        self._streaming = False
        self._stream_rate = 1e3
        self._stream_start = None
        self._stream_duration = 0
        self._delivered = 0

    # ── configuração (apenas log) ──────────────────────
    def set_frontend(self, ch, **kw):
        print(f"    [LIA-mock] set_frontend ch{ch}: {kw}")

    def set_demodulation(self, mode, frequency, phase):
        print(f"    [LIA-mock] demodulação: {mode}  {frequency/1e3:.3f} kHz  φ={phase}°")

    def set_filter(self, bw, slope="Slope6dB"):
        print(f"    [LIA-mock] LPF: {bw} Hz  {slope}")

    def set_outputs(self, out1, out2):
        print(f"    [LIA-mock] saídas: {out1}, {out2}")

    def set_aux_output(self, freq, amp):
        print(f"    [LIA-mock] aux: {freq/1e3:.3f} kHz  {amp} Vpp")

    # ── streaming ─────────────────────────────────────
    def start_streaming(self, duration, rate):
        self._stream_rate   = rate
        self._stream_duration = duration
        self._stream_start  = time.time()
        self._delivered     = 0
        self._streaming     = True
        print(f"    [LIA-mock] streaming iniciado: {duration:.2f} s @ {rate:.0f} Sa/s")

    def get_stream_data(self):
        if not self._streaming:
            return None

        elapsed  = time.time() - self._stream_start
        expected = int(elapsed * self._stream_rate)
        new_pts  = expected - self._delivered

        if new_pts <= 0:
            time.sleep(0.005)
            return None

        # Sinal simulado: X_modo + ruído gaussiano; Y defasado
        x_base = X_MODO.get(_modo_atual, 0.05)
        y_base = x_base * math.sin(FASE_SIMULADA)
        x_base_cos = x_base * math.cos(FASE_SIMULADA)

        ch1 = [x_base_cos + random.gauss(0, RUIDO_STD) for _ in range(new_pts)]
        ch2 = [y_base     + random.gauss(0, RUIDO_STD) for _ in range(new_pts)]

        t0 = self._delivered / self._stream_rate
        t_vec = [t0 + i / self._stream_rate for i in range(new_pts)]

        self._delivered += new_pts

        # encerra stream quando duração expirar
        if elapsed >= self._stream_duration:
            self._streaming = False

        return {"ch1": ch1, "ch2": ch2, "time": t_vec}

    def stop_streaming(self):
        self._streaming = False

    def relinquish_ownership(self):
        pass


# ══════════════════════════════════════════════════════
#  MultiInstrument (mock)
# ══════════════════════════════════════════════════════
class MultiInstrument:
    def __init__(self, ip, platform_id=2, force_connect=False):
        print(f"\n[MIM-mock] Conectando a {ip}  platform_id={platform_id}  "
              f"force_connect={force_connect}")
        print("[MIM-mock] ** MODO SIMULAÇÃO — sem hardware real **\n")
        self._slots = {}

    def set_instrument(self, slot, cls, **kwargs):
        inst = cls()
        self._slots[slot] = inst
        print(f"[MIM-mock] Slot {slot} → {cls.__name__}")
        return inst

    def set_connections(self, connections):
        print(f"[MIM-mock] Conexões: {connections}")

    def relinquish_ownership(self):
        print("\n[MIM-mock] Conexão encerrada.")
