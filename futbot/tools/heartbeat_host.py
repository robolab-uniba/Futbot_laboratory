#!/usr/bin/env python3
"""
heartbeat_host.py
==============================================================
Battito sul computer, FUORI da Docker.

    python3 tools/heartbeat_host.py

Da usare insieme a stall_monitor.py quando la sua diagnosi dice
"si ferma l'intero container". Questo script gira direttamente sul
tuo sistema operativo e si sveglia ogni 20 ms: se a una certa ora
stampa "COMPUTER FERMO", allora a bloccarsi era il computer intero
e non solo Docker. Se invece resta muto mentre stall_monitor.py
segnala blocchi, il problema e' confinato a Docker: tipicamente la
sua macchina virtuale ha troppo poca CPU o memoria.

Confronta gli orari stampati dai due strumenti.
==============================================================
"""

import time


def main():
    prev = time.monotonic()
    peggiore = 0.0
    print("battito attivo sul computer. Ctrl+C per finire.", flush=True)
    try:
        while True:
            time.sleep(0.02)
            now = time.monotonic()
            gap = now - prev
            if gap > 0.2:
                peggiore = max(peggiore, gap)
                print("%s   COMPUTER FERMO per %.2f s" % (time.strftime("%H:%M:%S"), gap),
                      flush=True)
            prev = now
    except KeyboardInterrupt:
        pass
    if peggiore:
        print("\nblocco piu' lungo del computer: %.2f s" % peggiore)
    else:
        print("\nnessun blocco del computer misurato")


if __name__ == "__main__":
    main()
