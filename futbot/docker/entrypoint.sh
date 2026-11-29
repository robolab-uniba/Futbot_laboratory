#!/usr/bin/env bash
# =============================================================================
#  Avvio del container futbot
# =============================================================================
set -e

# Tutto gira come "user", non come root (vedi il Dockerfile).
mkdir -p "${XDG_RUNTIME_DIR:-/tmp/runtime-user}" /tmp/futbot-log
chmod 700 "${XDG_RUNTIME_DIR:-/tmp/runtime-user}"

if [ "${FUTBOT_MODE:-}" = "native" ]; then
    # Linux con docker-compose.linux.yml: niente desktop virtuale, le
    # finestre si aprono sullo schermo dell'host.

    # La scheda video arriva in /dev/dri con i gruppi del computer, e il
    # numero del gruppo "render" cambia da una distribuzione all'altra.
    # Da root non servirebbe; da utente bisogna stare in quei gruppi. Si
    # leggono dai dispositivi e si aggiunge l'utente: i terminali aperti
    # dopo con docker compose exec li hanno gia'.
    for dev in /dev/dri/card* /dev/dri/renderD*; do
        [ -e "$dev" ] || continue
        gid=$(stat -c %g "$dev")
        [ "$gid" = 0 ] && continue
        grp=$(getent group "$gid" | cut -d: -f1)
        if [ -z "$grp" ]; then
            grp="gpu$gid"
            sudo groupadd -g "$gid" "$grp" || continue
        fi
        # id -nG con il nome legge /etc/group, quindi vede anche le
        # aggiunte fatte a un avvio precedente
        if ! id -nG "$(id -un)" | tr ' ' '\n' | grep -qx "$grp"; then
            sudo usermod -aG "$grp" "$(id -un)" \
                || echo "attenzione: non riesco ad aggiungere $(id -un) al gruppo $grp di $dev"
        fi
    done

    cat <<BANNER

  ============================================================
    futbot  -  ROS 2 Humble  +  Gazebo Harmonic
    modalita' Linux: finestre native, nessun VNC
  ============================================================

    Da un terminale del tuo computer:

      docker compose exec futbot bash
      ros2 launch futbot match.launch.py

    Utente: $(id -un), non root. Per i comandi da amministratore: sudo
    Cartella condivisa: ~/exchange, sul tuo computer e qui dentro

    Schermo usato: ${DISPLAY:-NON IMPOSTATO}
    Se le finestre non compaiono:  xhost +local:docker
  ============================================================

BANNER
else
    # Il file di lock di un'eventuale sessione precedente impedirebbe a Xvfb
    # di riprendere lo stesso display al riavvio del container.
    # /tmp/.X11-unix esiste gia' nell'immagine, scrivibile da tutti.
    rm -f /tmp/.X1-lock /tmp/.X11-unix/X1 2>/dev/null || true

    cat <<BANNER

  ============================================================
    futbot  -  ROS 2 Humble  +  Gazebo Harmonic
  ============================================================

    Apri nel browser:   http://localhost:6080

    I comandi si danno da un terminale del tuo computer:

      docker compose exec futbot bash
      ros2 launch futbot match.launch.py

    Utente: $(id -un), non root. Per i comandi da amministratore: sudo
    Cartella condivisa: ~/exchange, sul tuo computer e qui dentro

    Risoluzione: ${VNC_RESOLUTION}
  ============================================================

BANNER
fi

exec "$@"
