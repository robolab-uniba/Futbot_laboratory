# ---------------------------------------------------------------------------
#  Ambiente di futbot, caricato da OGNI shell del container:
#    - terminali interattivi (docker compose exec futbot bash)
#      tramite ~/.bashrc, dove questo file e' richiamato in cima;
#    - shell di login non interattive (bash -lc)
#      tramite /etc/profile.d/futbot.sh.
#
#  Sta in un file separato perche' il .bashrc di Ubuntu si interrompe alla
#  prima riga quando la shell non e' interattiva: quello che ci si aggiunge
#  in fondo non viene mai eseguito dalle shell non interattive.
# ---------------------------------------------------------------------------

# evita di ripetere tutto quando la stessa shell lo carica due volte
if [ -z "${FUTBOT_ENV_LOADED:-}" ]; then
    FUTBOT_ENV_LOADED=1
    export FUTBOT_ENV_LOADED

    . /opt/ros/humble/setup.bash
    [ -f /home/user/ws/install/setup.bash ] && . /home/user/ws/install/setup.bash

    # Thread di llvmpipe, il programma che disegna senza scheda video.
    # Di default ne apre uno per ogni thread del processore, in ogni
    # processo che disegna: su un portatile da 28 thread, la finestra di
    # Gazebo da sola arrivava a 113 thread e al 939% di CPU, con blocchi
    # di un secondo. Quattro bastano per disegnare questa scena a trenta
    # fotogrammi al secondo. Sulle macchine con meno core si usano tutti.
    # Si puo' sempre forzare un valore:  LP_NUM_THREADS=2 ros2 launch ...
    if [ -z "${LP_NUM_THREADS:-}" ]; then
        _n=$(nproc 2>/dev/null || echo 4)
        if [ "$_n" -gt 4 ]; then _n=4; fi
        export LP_NUM_THREADS=$_n
        unset _n
    fi

    # NOTA: qui NON si imposta LIBGL_ALWAYS_SOFTWARE. Il valore arriva dal
    # Dockerfile (1, disegno in software) oppure da docker-compose.linux.yml
    # (0, scheda video). Riscriverlo qui annullerebbe la variante Linux.
fi
