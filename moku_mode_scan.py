"""
moku_mode_scan.py
=================
Varredura de modos espaciais com Moku:Go usando Lock-in Amplifier

Esquema de funcionamento:
  - Multi-Instrument Mode (MIM, platform_id=2, Moku:Go 2 slots)
  - Slot 1: WaveformGenerator  → modulação do PZT em  f_pzt = f_ref / 2
  - Slot 2: LockInAmp          → demodula sinal do detector em f_ref
                                  extrai componente X (e Y, R opcionalmente)

Para cada modo (slm, m, n):
  1. Aplica modo via att_mode_hg(slm, m, n)
  2. Aguarda t_settle segundos
  3. Coleta N_SAMPLES amostras via streaming do LIA
  4. Calcula média de X, Y, R e salva em CSV

Conexões físicas:
  Moku Output 1  →  driver do PZT
  Moku Input  1  →  detector de laser

(c) Exemplo gerado a partir da documentação Liquid Instruments
    https://apis.liquidinstruments.com/api/moku-examples/python-api/
"""
from slmcontrol import *
import numpy as np
#import matplotlib.pyplot as plt
import csv
import time
from datetime import datetime
from pathlib import Path
from EASYPM import *

# ══════════════════════════════════════════════════════
#  PARÂMETROS — ajuste antes de executar
# ══════════════════════════════════════════════════════

mean_samples = 20
MOKU_IP     = "[fe80::7269:79ff:feb9:50b8]" # ← IP do seu Moku:Go

# Frequências
F_REF       = 1300                # Hz  — frequência de referência (demodulação do LIA)
F_PZT       = F_REF / 2           # Hz  — modulação do PZT  (exatamente metade de f_ref)
AMP_PZT     = .8                  # Vpp — amplitude do sinal de modulação

# Lock-in Amplifier
LPF_BW      = 1.0                 # Hz  — largura de banda do filtro passa-baixa
LPF_SLOPE   = "Slope24dB"         # "Slope6dB" | "Slope12dB" | "Slope18dB" | "Slope24dB"
LIA_PHASE   = 0.0                 # graus — fase do oscilador de referência

# Aquisição
STREAM_RATE = 1e3                 # Sa/s — taxa de streaming do LIA
N_SAMPLES   = 500                 # amostras por modo para calcular a média
T_SETTLE    = 0.5                 # s    — pausa após cada troca de modo

# Saída
OUTPUT_FILE = Path(f"data/modos_{datetime.now():%Y%m%d_%H%M%S}.csv")


# ══════════════════════════════════════════════════════
#  FUNÇÃO DE CONTROLE DO SLM  (substitua pelo seu código)
# ══════════════════════════════════════════════════════

def att_mode_hg(x,y,slm, m, n):
    """
    Aplica o modo Hermite-Gauss HG(m,n) no dispositivo identificado por `slm`.
    Substitua este stub pela sua implementação real (serial, USB, SDK do SLM, etc.).
    """
    desired = hg(x,y,m,n,30)
    holo = generate_hologram(desired,255,3,4)
    slm.updateArray(holo)


# ══════════════════════════════════════════════════════
#  COLETA DE AMOSTRAS VIA STREAMING DO LIA
# ══════════════════════════════════════════════════════

def coletar_amostras(lia_inst, n_amostras, taxa):
    """
    Inicia streaming no LIA, acumula n_amostras pontos de X (e Y se disponível),
    para o stream e retorna as médias de X, Y e R.
    """
    # Duração com 20% de margem para garantir amostras suficientes
    duracao = (n_amostras / taxa) * 1.2 + 1.0
    lia_inst.start_streaming(duration=duracao, rate=taxa)

    buf_r = []

    while len(buf_r) < n_amostras:
        data = lia_inst.get_stream_data()
        if data:
            buf_r.extend(data.get("ch1", []))

    try:
        lia_inst.stop_streaming()
    except Exception:
        pass  # stream pode já ter encerrado naturalmente

    buf_r = buf_r[:n_amostras]

    mean_r = sum(buf_r) / len(buf_r)

    return mean_r


# ══════════════════════════════════════════════════════
#  PROGRAMA PRINCIPAL
# ══════════════════════════════════════════════════════

def main():
    from moku.instruments import LockInAmp, MultiInstrument, WaveformGenerator
    pm = PowerMeter(633)
    slm = SLMDisplay()
    
    _xs = np.arange(slm.width) - slm.width//2
    _ys = np.arange(slm.height) - slm.height//2
    xx, yy = np.meshgrid(_xs, _ys)

    input = hg(xx,yy,0,0,3)

    # ── Modos a varrer: lista de tuplas (slm, m, n) ──────
    MODOS = [
        (slm, 0, 0),
        (slm, 1, 0),
        (slm, 2, 0),
        (slm, 3, 0),
        (slm, 4, 0),
        (slm, 5, 0),
        (slm, 6, 0),
        (slm, 7, 0),
        (slm, 8, 0),
        (slm, 9, 0),
        (slm, 10, 0)
    ]

    print("=" * 60)
    print("  Moku:Go — Varredura de Modos com Lock-in Amplifier")
    print("=" * 60)
    print(f"  f_ref  = {F_REF/1e3:.3f} kHz   (demodulação LIA)")
    print(f"  f_PZT  = {F_PZT/1e3:.3f} kHz   (modulação PZT = f_ref/2)")
    print(f"  LPF    = {LPF_BW} Hz  |  {LPF_SLOPE}")
    print(f"  Modos  : {len(MODOS)}")
    print(f"  Saída  : {OUTPUT_FILE}")
    print("-" * 60)
    print("Calibrando intensidades...")

    intensities = np.zeros()
    for i, (slm_dev, m_ord, n_ord) in enumerate(MODOS):
        label = f"HG({m_ord},{n_ord})"
        print(f"[{i+1:02d}/{len(MODOS)}] Modo {label}")
        att_mode_hg(xx,yy,slm_dev, m_ord, n_ord)

        intensities_cache = np.zeros(mean_samples)
        for j in range(mean_samples):
            intensities_cache[j] = pm.measure()
        intensities[i] = intensities_cache.mean()
    
    print("Calibração finalizada!" \
          f"{intensities:.2e}" \
          "Remova o espelho!")
    print('5s')
    time.sleep(1)
    print('4s')
    time.sleep(1)
    print('3s')
    time.sleep(1)
    print('2s')
    time.sleep(1)
    print('1s')
    time.sleep(1)
    print('Iniciando Moku...')

    # ── Conecta ao Moku:Go em Multi-Instrument Mode ───
    m = MultiInstrument(MOKU_IP, platform_id=2, force_connect=True)

    try:
        # ── Instancia instrumentos ─────────────────────
        wg  = m.set_instrument(1, WaveformGenerator)  # Slot 1 → PZT
        lia = m.set_instrument(2, LockInAmp)           # Slot 2 → detector

        # ── Roteamento interno do MIM ──────────────────
        #   Input1      → Slot2InA  (detector → LIA)
        #   Slot1OutA   → Output1   (WG → saída física para PZT)
        connections = [
            dict(source="Input1",    destination="Slot2InA"),
            dict(source="Slot1OutA", destination="Output1"),
        ]
        m.set_connections(connections=connections)
        print("[MIM] Conexões configuradas.")

        # ── WaveformGenerator: sinal de modulação PZT ─
        wg.generate_waveform(
            channel=1,
            type="Sine",
            frequency=F_PZT,
            amplitude=AMP_PZT
        )
        print(f"[WG]  PZT: {F_PZT/1e3:.3f} kHz  {AMP_PZT} Vpp → Output1")

        # ── Lock-in Amplifier ──────────────────────────
        # Frontend: acoplamento DC, 1 MΩ, sem atenuação
        m.set_frontend(channel=1, coupling='DC', impedance='1MOhm', attenuation='0dB')

        # Oscilador interno na frequência de referência
        lia.set_demodulation("Internal", frequency=F_REF, phase=LIA_PHASE)

        # Filtro passa-baixa
        lia.set_filter(LPF_BW, slope=LPF_SLOPE)

        # Saídas: componente X → Output principal
        #         oscilador auxiliar → Output2 (referência de 500 mVpp para monitoria)
        lia.set_outputs("R", "Aux")
        #lia.set_outputs("X", "Y")
        lia.set_aux_output(F_REF, 0.5)
        lia.set_monitor(1, 'MainOutput')

        print(f"[LIA] Demodulação: {F_REF/1e3:.3f} kHz | LPF: {LPF_BW} Hz\n")

        # ── CSV de resultados ──────────────────────────
        with open(OUTPUT_FILE, "w", newline="") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow([
                "timestamp", "m", "n","R_V",
                "n_amostras", "f_ref_Hz", "f_pzt_Hz",
            ])

            # ── Loop principal: varre cada modo ────────
            for idx, (slm_dev, m_ord, n_ord) in enumerate(MODOS):
                label = f"HG({m_ord},{n_ord})"
                print(f"[{idx+1:02d}/{len(MODOS)}] Modo {label}")

                # 1. Aplica modo no SLM / modulador
                att_mode_hg(xx,yy,slm_dev, m_ord, n_ord)

                # 2. Aguarda estabilização óptica e mecânica
                print(f"    Aguardando {T_SETTLE:.2f} s...")
                time.sleep(T_SETTLE)

                # 3. Coleta amostras e extrai componente em f_ref
                print(f"    Coletando {N_SAMPLES} amostras @ {STREAM_RATE:.0f} Sa/s...")
                sig_r = coletar_amostras(lia, N_SAMPLES, STREAM_RATE)

                ts = datetime.now().isoformat(timespec="milliseconds")
                print(f"    R = {sig_r*1e3:.4f} mV")

                # 4. Salva linha no CSV
                writer.writerow([
                    ts, m_ord, n_ord,
                    f"{sig_r:.8f}",
                    N_SAMPLES, F_REF, F_PZT,
                ])
                csvfile.flush()
                print()

        print("=" * 60)
        print(f"  Varredura concluída. Resultados em: {OUTPUT_FILE}")
        print("=" * 60)

    except Exception as e:
        m.relinquish_ownership()
        raise e
    finally:
        m.relinquish_ownership()


if __name__ == "__main__":
    #import matplotlib.pyplot as plt
    main()
