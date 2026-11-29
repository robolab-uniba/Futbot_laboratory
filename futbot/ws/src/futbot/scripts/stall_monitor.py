#!/usr/bin/env python3
"""
stall_monitor.py
==============================================================
Scopre CHI si ferma quando la partita "lagga". Niente video da
registrare: una sola esecuzione e alla fine una diagnosi.

    ros2 run futbot stall_monitor.py
    oppure, senza ricompilare:   python3 stall_monitor.py

Mentre il robot si muove, guarda quattro cose insieme:

  1. il tempo simulato (/clock)
        se smette di avanzare, il simulatore e' fermo
  2. la posizione vera del robot (/model/<robot>/pose)
        se resta ferma mentre il tempo simulato avanza, il robot
        si e' inchiodato per motivi fisici, non di prestazioni
  3. un battito interno, ogni 20 ms
        se salta, era fermo l'intero container (o il computer),
        non soltanto Gazebo
  4. la pressione su CPU, memoria e disco (/proc/pressure, /proc/vmstat)
        quanto tempo i processi passano in attesa di risorse, e se
        il sistema sta usando lo swap

Ogni evento viene stampato con l'ora, cosi' lo si confronta con
quello che si vede sullo schermo. Ctrl+C stampa riepilogo e diagnosi.

Opzioni:   --robot gold    per seguire l'altro robot
==============================================================
"""

import argparse
import math
import os
import sys
import threading
import time
from collections import deque

GAP = 0.20        # pausa minima da segnalare (s)
WINDOW = 2.0      # finestra per il Real Time Factor (s)
BEAT = 0.02       # periodo del battito interno (s)

_print_lock = threading.Lock()


def say(text):
    with _print_lock:
        print(text, flush=True)


def clock_str():
    return time.strftime("%H:%M:%S")


# ===========================================================================
# 1. battito interno
# ===========================================================================
class Heartbeat(threading.Thread):
    """Un thread che si sveglia ogni 20 ms e annota l'istante.

    Se il processo viene congelato - CPU negata, memoria in swap, macchina
    virtuale in pausa - i battiti mancano. E' cosi' che si distingue un
    blocco di Gazebo, durante il quale questo processo continua a battere,
    da un blocco dell'intero container.
    """

    def __init__(self, period=BEAT):
        super().__init__(daemon=True)
        self.period = period
        self.beats = deque(maxlen=3000)      # circa 60 s di storia
        self.lock = threading.Lock()

    def run(self):
        while True:
            time.sleep(self.period)
            with self.lock:
                self.beats.append(time.monotonic())

    def alive_during(self, t0, t1):
        """Vero se fra t0 e t1 il processo ha battuto con regolarita'."""
        a, b = t0 + 0.05, t1 - 0.05
        if b <= a:
            return True
        with self.lock:
            n = sum(1 for t in self.beats if a < t < b)
        return n >= 0.5 * (b - a) / self.period


# ===========================================================================
# 2. tempo simulato
# ===========================================================================
class ClockTracker:
    """Confronta il tempo simulato con l'orologio vero."""

    def __init__(self, gap=GAP, window=WINDOW, alive=None):
        self.gap = gap
        self.window = window
        self.alive = alive or (lambda t0, t1: True)
        self.start = None
        self.prev = None
        self.win = None
        self.ref_rtf = 1.0
        self.latest_sim = None
        self.stalls = []            # (wall_fine, durata, avanz_sim, tipo)
        self.rtfs = []

    def feed(self, wall, sim):
        out = []
        self.latest_sim = sim
        if self.prev is None:
            self.start = wall
            self.prev = self.win = (wall, sim)
            return out

        dw = wall - self.prev[0]
        ds = sim - self.prev[1]

        if ds < -1e-6:                         # reset del mondo
            self.prev = self.win = (wall, sim)
            out.append(("reset",))
            return out

        if dw > self.gap:
            if ds >= 0.3 * self.ref_rtf * dw:
                kind = "flusso"                # la simulazione e' andata avanti
            elif self.alive(self.prev[0], wall):
                kind = "sim"                   # fermo Gazebo, il resto viveva
            else:
                kind = "tutto"                 # fermo anche questo processo
            self.stalls.append((wall, dw, ds, kind))
            out.append(("stallo", dw, ds, kind))

        if wall - self.win[0] >= self.window:
            rtf = (sim - self.win[1]) / (wall - self.win[0])
            self.rtfs.append(rtf)
            if rtf > 0.05:
                self.ref_rtf = rtf
            out.append(("rtf", rtf))
            self.win = (wall, sim)

        self.prev = (wall, sim)
        return out


# ===========================================================================
# 3. posizione vera del robot
# ===========================================================================
def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class RobotTracker:
    """Segue il robot nel tempo simulato e segnala quando si inchioda.

    Una fermata conta solo se il robot riparte dopo: un robot fermo perche'
    nessuno lo comanda non e' un problema. Le fermate piu' lunghe di 5 s di
    simulazione vengono considerate volute e ignorate.
    """

    def __init__(self, still_pos=0.01, still_yaw=0.02, min_stop=0.35,
                 max_stop=5.0, gap=0.4):
        self.still_pos = still_pos
        self.still_yaw = still_yaw
        self.min_stop = min_stop
        self.max_stop = max_stop
        self.gap = gap
        self.anchor = None           # (sim, x, y, yaw) dove il robot e' fermo
        self.last_still = None       # ultimo istante in cui l'abbiamo VISTO fermo li'
        self.prev_wall = None
        self.prev_sim = None
        self.moved_once = False
        self.stops = []              # (wall_fine, durata_sim)
        self.pose_gaps = []          # (wall_fine, durata, sim_avanzata)
        self.count = 0

    def feed(self, wall, sim, x, y, yaw):
        out = []
        self.count += 1
        if sim is None:
            return out

        buco = self.prev_wall is not None and wall - self.prev_wall > self.gap
        if buco:
            dw = wall - self.prev_wall
            ds = sim - (self.prev_sim if self.prev_sim is not None else sim)
            # conta solo i buchi in cui la simulazione e' andata avanti: se era
            # ferma anche lei, l'assenza di posizioni e' una conseguenza, non
            # un problema del flusso dei messaggi
            if ds > 0.25 * dw:
                self.pose_gaps.append((wall, dw, ds))
                out.append(("pose_gap", dw, ds))
        self.prev_wall, self.prev_sim = wall, sim

        # Dopo un buco non sappiamo che cosa abbia fatto il robot nel frattempo:
        # si riparte da zero, invece di scambiare l'assenza di notizie per
        # immobilita'.
        if self.anchor is None or buco:
            self.anchor = (sim, x, y, yaw)
            self.last_still = sim
            return out

        s0, x0, y0, w0 = self.anchor
        dpos = math.hypot(x - x0, y - y0)
        dyaw = abs(math.atan2(math.sin(yaw - w0), math.cos(yaw - w0)))
        if dpos <= self.still_pos and dyaw <= self.still_yaw:
            self.last_still = sim                # ancora fermo, osservato
            return out

        # si e' mosso: la fermata dura quanto l'abbiamo effettivamente osservata
        fermo = self.last_still - s0
        if self.moved_once and self.min_stop <= fermo <= self.max_stop:
            self.stops.append((wall, fermo))
            out.append(("robot_fermo", fermo))
        self.moved_once = True
        self.anchor = (sim, x, y, yaw)
        self.last_still = sim
        return out


# ===========================================================================
# 4. risorse del sistema
# ===========================================================================
def read_first(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def meminfo_mb(key):
    txt = read_first("/proc/meminfo")
    if not txt:
        return None
    for line in txt.splitlines():
        if line.startswith(key + ":"):
            return int(line.split()[1]) / 1024.0
    return None


def vmstat():
    txt = read_first("/proc/vmstat")
    out = {}
    if txt:
        for line in txt.splitlines():
            k, _, v = line.partition(" ")
            if k in ("pswpin", "pswpout", "pgmajfault"):
                out[k] = int(v)
    return out


def psi(name):
    txt = read_first("/proc/pressure/" + name)
    if not txt:
        return None
    out = {}
    for line in txt.splitlines():
        parts = line.split()
        for p in parts[1:]:
            if p.startswith("total="):
                out[parts[0]] = int(p[6:])
    return out


class Resources(threading.Thread):
    """Ogni secondo: millisecondi di attesa su CPU, memoria e disco
    accumulati nell'ultimo intervallo, piu' l'attivita' dello swap."""

    def __init__(self, period=1.0):
        super().__init__(daemon=True)
        self.period = period
        self.rows = deque(maxlen=600)
        self.lock = threading.Lock()
        self.prev = {}

    def _sample(self):
        now = time.monotonic()
        row = {"wall": now}
        for name in ("cpu", "memory", "io"):
            values = psi(name)
            if values is None:
                continue
            for kind, total in values.items():
                key = "%s_%s" % (name, kind)
                if key in self.prev:
                    row[key] = (total - self.prev[key]) / 1000.0   # ms
                self.prev[key] = total
        for k, v in vmstat().items():
            if k in self.prev:
                row[k] = v - self.prev[k]
            self.prev[k] = v
        row["avail_mb"] = meminfo_mb("MemAvailable")
        st, sf = meminfo_mb("SwapTotal"), meminfo_mb("SwapFree")
        row["swap_used_mb"] = (st - sf) if (st is not None and sf is not None) else None
        with self.lock:
            self.rows.append(row)

    def run(self):
        while True:
            self._sample()
            time.sleep(self.period)

    def around(self, t0, t1):
        """Valori peggiori negli intervalli che toccano [t0, t1]."""
        worst = {}
        with self.lock:
            rows = list(self.rows)
        for i, r in enumerate(rows):
            start = rows[i - 1]["wall"] if i > 0 else r["wall"] - self.period
            if r["wall"] < t0 - 0.2 or start > t1 + 1.2:
                continue
            for k, v in r.items():
                if k == "wall" or v is None:
                    continue
                if k == "avail_mb":
                    worst[k] = min(worst.get(k, v), v)
                else:
                    worst[k] = max(worst.get(k, v), v)
        return worst

    def overall(self):
        with self.lock:
            rows = list(self.rows)
        if not rows:
            return {}
        return self.around(rows[0]["wall"] - 1, rows[-1]["wall"] + 1)


def system_info():
    righe = []
    try:
        ncpu = len(os.sched_getaffinity(0))
    except Exception:
        ncpu = os.cpu_count()
    righe.append("CPU utilizzabili dal container: %s" % ncpu)
    q = read_first("/sys/fs/cgroup/cpu.max")
    if q and not q.startswith("max"):
        quota, period = q.split()[:2]
        righe.append("   limite di CPU del container: %.1f" % (int(quota) / int(period)))
    mt, ma = meminfo_mb("MemTotal"), meminfo_mb("MemAvailable")
    if mt:
        righe.append("memoria vista dal container: %.1f GB, disponibile ora %.1f GB"
                     % (mt / 1024, (ma or 0) / 1024))
    mm = read_first("/sys/fs/cgroup/memory.max")
    if mm and mm != "max":
        righe.append("   limite di memoria del container: %.1f GB" % (int(mm) / 2 ** 30))
    st, sf = meminfo_mb("SwapTotal"), meminfo_mb("SwapFree")
    if st:
        righe.append("swap: %.1f GB, gia' in uso %.2f GB" % (st / 1024, (st - (sf or st)) / 1024))
    if psi("cpu") is None:
        righe.append("(questo kernel non espone /proc/pressure: niente misura della pressione)")
    return righe


# ===========================================================================
# diagnosi
# ===========================================================================
def fmt_res(w):
    parts = []
    if "cpu_some" in w:
        parts.append("attesa CPU %d ms/s" % w["cpu_some"])
    if "memory_some" in w:
        parts.append("attesa memoria %d ms/s" % w["memory_some"])
    if "memory_full" in w and w["memory_full"] > 0:
        parts.append("memoria bloccante %d ms/s" % w["memory_full"])
    if "io_some" in w:
        parts.append("attesa disco %d ms/s" % w["io_some"])
    if w.get("pswpin") or w.get("pswpout"):
        parts.append("swap %d pagine in, %d fuori" % (w.get("pswpin", 0), w.get("pswpout", 0)))
    if w.get("avail_mb") is not None:
        parts.append("memoria libera %.0f MB" % w["avail_mb"])
    return ", ".join(parts)


def diagnosis(clock, robot, res, robot_name):
    righe = ["", "=================== RIEPILOGO ===================="]
    if clock.start is None or clock.prev is None:
        righe.append("nessun messaggio su /clock: la partita era avviata?")
        return "\n".join(righe)

    durata = clock.prev[0] - clock.start
    righe.append("osservazione: %.0f s" % durata)
    if clock.rtfs:
        righe.append("Real Time Factor: medio %.2f, minimo %.2f"
                     % (sum(clock.rtfs) / len(clock.rtfs), min(clock.rtfs)))

    gruppi = {"sim": [], "tutto": [], "flusso": []}
    for s in clock.stalls:
        gruppi[s[3]].append(s)
    nomi = {
        "sim": "blocchi di GAZEBO (il resto del container viveva)",
        "tutto": "blocchi dell'INTERO CONTAINER",
        "flusso": "interruzioni del FLUSSO dei messaggi (la simulazione girava)",
    }
    for k in ("sim", "tutto", "flusso"):
        g = gruppi[k]
        if g:
            righe.append("%s: %d, il piu' lungo %.2f s, in totale %.1f s"
                         % (nomi[k], len(g), max(s[1] for s in g), sum(s[1] for s in g)))
    if robot.count == 0:
        righe.append("posizione del robot: nessun messaggio su /model/%s/pose" % robot_name)
    elif robot.stops:
        righe.append("fermate del ROBOT a simulazione in corso: %d, la piu' lunga %.2f s"
                     % (len(robot.stops), max(s[1] for s in robot.stops)))
    if robot.pose_gaps:
        righe.append("interruzioni dei messaggi di posizione: %d" % len(robot.pose_gaps))

    tot = res.overall()
    if tot:
        righe.append("risorse, valori peggiori: " + fmt_res(tot))

    # --- verdetto -----------------------------------------------------------
    righe.append("")
    righe.append("DIAGNOSI")
    peso = {k: sum(s[1] for s in g) for k, g in gruppi.items()}
    robot_tot = sum(s[1] for s in robot.stops)

    def risorse_tese(w):
        return (w.get("memory_some", 0) > 100 or w.get("memory_full", 0) > 50
                or w.get("pswpin", 0) > 50 or w.get("pswpout", 0) > 50
                or (w.get("avail_mb") is not None and w["avail_mb"] < 300))

    if peso["tutto"] >= max(peso["sim"], robot_tot, 0.2):
        righe.append("Si ferma l'INTERO container, non solo Gazebo. E' un problema di")
        righe.append("risorse: CPU, memoria, o la macchina virtuale di Docker.")
        w = {}
        for (wall, dw, _, k) in gruppi["tutto"]:
            for kk, v in res.around(wall - dw, wall).items():
                if kk == "avail_mb":
                    w[kk] = min(w.get(kk, v), v)
                else:
                    w[kk] = max(w.get(kk, v), v)
        if w:
            righe.append("Durante i blocchi: " + fmt_res(w))
        if risorse_tese(w):
            righe.append("La memoria e' sotto pressione: il sistema rallenta per liberarla")
            righe.append("o la sposta nello swap. Va data piu' memoria al container.")
        elif w.get("cpu_some", 0) > 300:
            righe.append("La CPU e' contesa: troppi processi per i core disponibili.")
        else:
            righe.append("Dentro il container le risorse non mostrano tensione: a fermarsi")
            righe.append("e' probabilmente la macchina virtuale di Docker, o il computer")
            righe.append("stesso. Per verificarlo lancia tools/heartbeat_host.py fuori da")
            righe.append("Docker e confronta gli orari.")
    elif peso["sim"] >= max(robot_tot, 0.2):
        righe.append("Si ferma GAZEBO mentre il resto del container continua a girare:")
        righe.append("il blocco e' dentro il simulatore. Ripeti la prova con gui:=false")
        righe.append("e con camera:=false per capire quale parte lo provoca.")
    elif robot_tot >= 0.2:
        righe.append("La simulazione scorre regolare, ma il ROBOT si inchioda mentre il")
        righe.append("tempo avanza. Non e' un problema di prestazioni: e' il comportamento")
        righe.append("fisico del modello (contatti, ruote, pattino).")
    elif gruppi["flusso"] or robot.pose_gaps:
        righe.append("Gazebo gira regolare, ma i messaggi verso ROS a tratti si fermano:")
        righe.append("e' il ponte ros_gz_bridge o il trasporto DDS.")
    else:
        righe.append("Nessun blocco misurato: simulazione, container e robot sono regolari.")
        righe.append("Se sullo schermo vedi comunque scatti, sono nella catena di")
        righe.append("visualizzazione: finestra 3D in software, VNC o browser.")
    righe.append("==================================================")
    return "\n".join(righe)


# ===========================================================================
# nodo ROS
# ===========================================================================
def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--robot", default="blue")
    args, _ = ap.parse_known_args()

    import rclpy
    from rclpy.node import Node
    from rclpy.qos import QoSProfile, ReliabilityPolicy
    from rosgraph_msgs.msg import Clock
    from geometry_msgs.msg import Pose

    hb = Heartbeat()
    hb.start()
    res = Resources()
    res.start()
    clock = ClockTracker(alive=hb.alive_during)
    robot = RobotTracker()

    class Monitor(Node):
        def __init__(self):
            super().__init__("stall_monitor")
            # best effort: compatibile con publisher affidabili e non
            qos = QoSProfile(depth=50, reliability=ReliabilityPolicy.BEST_EFFORT)
            self.create_subscription(Clock, "/clock", self.on_clock, qos)
            self.create_subscription(Pose, "/model/%s/pose" % args.robot, self.on_pose, qos)
            self.create_timer(5.0, self.check_alive)
            self.n_clock = 0

        def on_clock(self, msg):
            self.n_clock += 1
            sim = msg.clock.sec + msg.clock.nanosec * 1e-9
            for ev in clock.feed(time.monotonic(), sim):
                if ev[0] == "rtf":
                    barra = "#" * max(0, min(40, int(round(ev[1] * 30))))
                    say("%s   RTF %5.2f  %s" % (clock_str(), ev[1], barra))
                elif ev[0] == "stallo":
                    _, dw, ds, kind = ev
                    testo = {
                        "sim": "GAZEBO FERMO per %.2f s  (il container viveva)" % dw,
                        "tutto": "TUTTO FERMO per %.2f s  (anche questo processo)" % dw,
                        "flusso": "MESSAGGI FERMI per %.2f s  (ma la simulazione e' "
                                  "avanzata di %.2f s)" % (dw, ds),
                    }[kind]
                    say("%s   >>> %s" % (clock_str(), testo))
                elif ev[0] == "reset":
                    say("%s   --- reset del mondo" % clock_str())

        def on_pose(self, msg):
            for ev in robot.feed(time.monotonic(), clock.latest_sim,
                                 msg.position.x, msg.position.y, yaw_of(msg.orientation)):
                if ev[0] == "robot_fermo":
                    say("%s   >>> ROBOT INCHIODATO per %.2f s di simulazione, "
                        "mentre il tempo scorreva" % (clock_str(), ev[1]))
                elif ev[0] == "pose_gap":
                    say("%s   >>> POSIZIONE NON AGGIORNATA per %.2f s" % (clock_str(), ev[1]))

        def check_alive(self):
            if self.n_clock == 0:
                say("   nessun messaggio su /clock: la partita e' avviata?")
            elif robot.count == 0:
                say("   nessun messaggio su /model/%s/pose: il robot si chiama "
                    "davvero '%s'?" % (args.robot, args.robot))

    for riga in system_info():
        say(riga)
    say("")
    say("in ascolto. Fai muovere il robot e lascia girare almeno un minuto;")
    say("quando vedi uno scatto sullo schermo, guarda l'ora. Ctrl+C per finire.")
    say("")

    rclpy.init()
    node = Monitor()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    except Exception as e:
        # nelle versioni piu' recenti di rclpy Ctrl+C arriva come
        # ExternalShutdownException: e' un'uscita normale, non un errore
        if type(e).__name__ != "ExternalShutdownException":
            raise
    finally:
        say(diagnosis(clock, robot, res, args.robot))
        try:
            node.destroy_node()
            if rclpy.ok():
                rclpy.shutdown()
        except Exception:
            pass


if __name__ == "__main__":
    main()
