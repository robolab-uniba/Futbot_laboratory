# =============================================================================
#  futbot - ROS 2 Humble + Gazebo Harmonic + desktop nel browser
# =============================================================================
#  Una sola immagine per Linux, Windows e macOS: la grafica non passa dal
#  sistema operativo dell'host ma da un desktop dentro il container, servito
#  nel browser via noVNC. Niente X11, niente XQuartz, niente configurazioni.
#
#  Si costruisce in locale, quindi su un Mac Apple Silicon viene prodotta
#  un'immagine arm64 nativa: nessuna emulazione, nessun rallentamento.
#
#  Gazebo Harmonic su Humble arriva dai pacchetti binari ospitati da
#  packages.osrfoundation.org (ros-humble-ros-gzharmonic). Non e'
#  l'abbinamento predefinito di Humble, che sarebbe Fortress, ma e' quello
#  con i comandi "gz sim" e con supporto LTS piu' lungo.
# =============================================================================
FROM ros:humble-ros-base-jammy

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    ROS_DISTRO=humble

# -----------------------------------------------------------------------------
# 1. Repository di Gazebo e pacchetti di sistema
# -----------------------------------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl gnupg2 lsb-release ca-certificates \
    && curl -fsSL https://packages.osrfoundation.org/gazebo.gpg \
        -o /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" \
        > /etc/apt/sources.list.d/gazebo-stable.list \
    && rm -rf /var/lib/apt/lists/*

# -----------------------------------------------------------------------------
# 2. Gazebo Harmonic, il ponte ROS, gli strumenti del workspace
# -----------------------------------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
        gz-harmonic \
        ros-humble-ros-gzharmonic \
        ros-humble-xacro \
        ros-humble-robot-state-publisher \
        ros-humble-rqt-graph \
        ros-humble-rviz2 \
        ros-humble-tf2-ros \
        ros-humble-rqt-plot \
        python3-colcon-common-extensions \
        python3-vcstool \
    && rm -rf /var/lib/apt/lists/*

# -----------------------------------------------------------------------------
# 3. Desktop leggero + noVNC
#    fluxbox invece di XFCE: circa 30 MB contro 400, e su un portatile
#    debole ogni ciclo di CPU risparmiato dalla scrivania va a Gazebo.
# -----------------------------------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
        xvfb x11vnc novnc websockify supervisor \
        fluxbox feh xterm x11-utils x11-xserver-utils \
        libgl1-mesa-dri mesa-utils libglu1-mesa \
        fonts-dejavu-core nano less sudo \
    && ln -sf /usr/share/novnc/vnc.html /usr/share/novnc/index.html \
    && rm -rf /var/lib/apt/lists/*

# -----------------------------------------------------------------------------
# 4. L'utente: nel container non si lavora da root
#    "user", UID e GID 1000 come il primo utente di Ubuntu. Su Linux cosi' i
#    file creati in ~/exchange appartengono al tuo utente anche fuori dal
#    container. Se il tuo UID e' diverso (id -u), ricostruisci con
#      docker compose build --build-arg USER_UID=$(id -u) --build-arg USER_GID=$(id -g)
#    sudo funziona senza password, per i comandi da amministratore.
# -----------------------------------------------------------------------------
ARG USER_UID=1000
ARG USER_GID=1000
RUN (getent group ${USER_GID} >/dev/null || groupadd -g ${USER_GID} user) \
    && useradd -m -s /bin/bash -u ${USER_UID} -g ${USER_GID} -G video user \
    && echo 'user ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/user \
    && chmod 0440 /etc/sudoers.d/user \
    && mkdir -p /home/user/ws \
    && chown ${USER_UID}:${USER_GID} /home/user/ws \
    && mkdir -p /tmp/.X11-unix && chmod 1777 /tmp/.X11-unix

# -----------------------------------------------------------------------------
# 5. Il workspace, compilato in fase di build: lo studente trova tutto pronto
# -----------------------------------------------------------------------------
USER user
WORKDIR /home/user/ws
COPY --chown=${USER_UID}:${USER_GID} ws/src /home/user/ws/src
RUN . /opt/ros/humble/setup.sh \
    && colcon build --event-handlers console_direct+ \
    && rm -rf /home/user/ws/build /home/user/ws/log
USER root

# -----------------------------------------------------------------------------
# 6. Avvio
# -----------------------------------------------------------------------------
COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
COPY docker/supervisord.conf /etc/supervisor/futbot.conf
COPY docker/fluxbox-menu /home/user/.fluxbox/menu
COPY docker/fluxbox-init /home/user/.fluxbox/init
# Sostituto di fbsetbg: senza, fluxbox apre una finestra di avviso a ogni
# avvio perche' non trova un programma per lo sfondo. Sta in /usr/local/bin,
# che nel PATH viene prima di /usr/bin.
COPY docker/fbsetbg /usr/local/bin/fbsetbg
# sfondo della scrivania: un disegno originale; per cambiarlo basta
# sostituire docker/wallpaper.png e ricostruire
COPY docker/wallpaper.png /usr/share/futbot/wallpaper.png
RUN chmod +x /usr/local/bin/entrypoint.sh /usr/local/bin/fbsetbg \
    && chown -R ${USER_UID}:${USER_GID} /home/user/.fluxbox

# Rendering software: nessuna GPU viene usata, quindi funziona identico
# su qualunque macchina. E' anche il motivo per cui la simulazione e'
# lenta su CPU modeste.
ENV DISPLAY=:1 \
    VNC_RESOLUTION=1440x900 \
    LIBGL_ALWAYS_SOFTWARE=1 \
    GALLIUM_DRIVER=llvmpipe \
    MESA_GL_VERSION_OVERRIDE=3.3 \
    QT_X11_NO_MITSHM=1 \
    XDG_RUNTIME_DIR=/tmp/runtime-user \
    ROS_DOMAIN_ID=42

# Ambiente comune a tutte le shell: ROS, workspace, thread di llvmpipe.
# Richiamato in CIMA al .bashrc (in fondo non verrebbe eseguito dalle shell
# non interattive) e da /etc/profile.d per le shell di login. Anche root lo
# carica, per chi entra con  docker compose exec -u root futbot bash
COPY docker/futbot-env.sh /etc/futbot-env.sh
RUN echo '[ -n "$BASH_VERSION" ] && . /etc/futbot-env.sh' > /etc/profile.d/futbot.sh \
    && { echo '. /etc/futbot-env.sh'; cat /etc/skel/.bashrc; echo 'cd ~/ws'; } > /home/user/.bashrc \
    && chown ${USER_UID}:${USER_GID} /home/user/.bashrc \
    && { echo '. /etc/futbot-env.sh'; cat /root/.bashrc; } > /tmp/bashrc \
    && mv /tmp/bashrc /root/.bashrc

# I due modelli di nodo dell'esercizio, a portata di mano in ~/template
COPY --chown=${USER_UID}:${USER_GID} template /home/user/template

EXPOSE 6080

# Da qui in poi tutto gira come "user": il desktop del browser, e ogni
# terminale aperto con  docker compose exec futbot bash
USER user
WORKDIR /home/user/ws

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["supervisord", "-c", "/etc/supervisor/futbot.conf"]
