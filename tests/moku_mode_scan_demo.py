"""
moku_mode_scan_demo.py
======================
Versão de demonstração/teste do moku_mode_scan.py.
Usa moku_mock.py no lugar do hardware real.

Para testar: python moku_mode_scan_demo.py
Para produção: use moku_mode_scan.py (com o Moku:Go conectado)
"""

import csv
import time
from datetime import datetime
from pathlib import Path

# ══════════════════════════════════════════════════════
#  PARÂMETROS
# ══════════════════════════════════════════════════════
MOKU_IP     = "192.168.0.1"    # irrelevante no mock

F_REF       = 10e3
F_PZT       = F_REF / 2
AMP_PZT     = 0.5

LPF_BW      = 100.0
LPF_SLOPE   = "Slope6dB"
LIA_PHASE   = 0.0

STREAM_RATE = 1e3
N_SAMPLES   = 200
T_SETTLE    = 11

OUTPUT_FILE = Path(f"demo_modos_{datetime.now():%Y%m%d_%H%M%S}.csv")

MODOS = [
    (0, 0, 0),
    (0, 1, 0),
    (0, 0, 1),
    (0, 1, 1),
    (0, 2, 0),
    (0, 0, 2),
    (0, 2, 1),
    (0, 1, 2),
]


# ══════════════════════════════════════════════════════
#  STUB DO SLM
# ══════════════════════════════════════════════════════
def att_mode_hg(slm, m, n):
    import tests.moku_mock as moku_mock
    print(f"    att_mode_hg(slm={slm}, m={m}, n={n})")
    moku_mock._set_modo(m, n)


# ══════════════════════════════════════════════════════
#  COLETA DE AMOSTRAS
# ══════════════════════════════════════════════════════
def coletar_amostras(lia_inst, n_amostras, taxa):
    duracao = (n_amostras / taxa) * 1.2 + 1.0
    lia_inst.start_streaming(duration=duracao, rate=taxa)

    buf_x, buf_y = [], []
    while len(buf_x) < n_amostras:
        data = lia_inst.get_stream_data()
        if data:
            buf_x.extend(data.get("ch1", []))
            buf_y.extend(data.get("ch2", []))

    try:
        lia_inst.stop_streaming()
    except Exception:
        pass

    buf_x = buf_x[:n_amostras]
    buf_y = buf_y[:n_amostras] if buf_y else []

    mean_x = sum(buf_x) / len(buf_x)
    mean_y = sum(buf_y) / len(buf_y) if buf_y else None
    mean_r = (mean_x**2 + (mean_y or 0.0)**2) ** 0.5
    return mean_x, mean_y, mean_r


# ══════════════════════════════════════════════════════
#  MAIN  — obrigatório estar dentro de if __name__ == '__main__'
#          no Windows (multiprocessing sem fork)
# ══════════════════════════════════════════════════════
def main():
    # imports feitos DENTRO do main para garantir que ocorrem
    # apenas no processo principal, evitando o erro de bootstrap
    from tests.moku_mock import LockInAmp, MultiInstrument, WaveformGenerator

    print("=" * 60)
    print("  Moku:Go DEMO — Varredura de Modos (simulação)")
    print("=" * 60)
    print(f"  f_ref  = {F_REF/1e3:.3f} kHz")
    print(f"  f_PZT  = {F_PZT/1e3:.3f} kHz")
    print(f"  Modos  : {len(MODOS)}")
    print(f"  Saída  : {OUTPUT_FILE}")
    print("-" * 60)

    m = MultiInstrument(MOKU_IP, platform_id=2, force_connect=True)

    try:
        wg  = m.set_instrument(1, WaveformGenerator)
        lia = m.set_instrument(2, LockInAmp)

        connections = [
            dict(source="Input1",    destination="Slot2InA"),
            dict(source="Slot1OutA", destination="Output1"),
        ]
        m.set_connections(connections=connections)

        wg.generate_waveform(channel=1, type="Sine", frequency=F_PZT, amplitude=AMP_PZT)
        lia.set_frontend(1, coupling="DC", impedance="1MOhm", attenuation="0dB")
        lia.set_demodulation("Internal", frequency=F_REF, phase=LIA_PHASE)
        lia.set_filter(LPF_BW, slope=LPF_SLOPE)
        lia.set_outputs("X", "Aux")
        lia.set_aux_output(F_REF, 0.5)
        print()

        with open(OUTPUT_FILE, "w", newline="") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(["timestamp", "slm", "m", "n", "X_V", "Y_V", "R_V",
                             "n_amostras", "f_ref_Hz", "f_pzt_Hz"])

            for idx, (slm, m_ord, n_ord) in enumerate(MODOS):
                print(f"[{idx+1:02d}/{len(MODOS)}] HG({m_ord},{n_ord})")

                att_mode_hg(slm, m_ord, n_ord)
                print(f"    Aguardando {T_SETTLE:.2f} s...")
                time.sleep(T_SETTLE)

                print(f"    Coletando {N_SAMPLES} amostras...")
                x, y, r = coletar_amostras(lia, N_SAMPLES, STREAM_RATE)

                ts    = datetime.now().isoformat(timespec="milliseconds")
                y_str = f"{y:.8f}" if y is not None else ""
                print(f"    X = {x*1e3:+.4f} mV  |  R = {r*1e3:.4f} mV\n")

                writer.writerow([ts, slm, m_ord, n_ord,
                                 f"{x:.8f}", y_str, f"{r:.8f}",
                                 N_SAMPLES, F_REF, F_PZT])
                csvfile.flush()

        print("=" * 60)
        print(f"  Demo concluído! CSV gerado: {OUTPUT_FILE}")
        print("=" * 60)

    except Exception as e:
        m.relinquish_ownership()
        raise e
    finally:
        m.relinquish_ownership()


# ══════════════════════════════════════════════════════
#  Proteção obrigatória no Windows
# ══════════════════════════════════════════════════════
if __name__ == '__main__':
    main()
