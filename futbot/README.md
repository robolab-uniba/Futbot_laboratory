# futbot

Partita di calcio teleoperata in **ROS 2 Humble + Gazebo Harmonic**.

Due robot calciatori in un campo con porte e palla, simulati in Gazebo Sim.
Il robot ha una **telecamera fra gli occhi** e un **collo articolato** su due
assi: quello che vede il robot si guarda in RViz.

Gira su **Linux, Windows e macOS** con la stessa immagine Docker, in due modi:

- **Linux**: Gazebo e RViz si aprono come finestre normali sulla scrivania,
  disegnate dalla scheda video. Niente VNC.
- **Windows e macOS**: Docker gira in una macchina virtuale che non vede né
  lo schermo né la scheda video, quindi la grafica passa da un desktop dentro
  il container, servito nel browser via noVNC. Lo stesso percorso si può usare
  anche su Linux, per vedere quello che vedranno gli studenti.

---

## Avvio rapido

Costruzione, uguale ovunque (una volta sola, circa 10 minuti):

```bash
docker compose build
```

La build scarica circa 2 GB di pacchetti (4-5 GB su disco) e non compila
quasi nulla: tre quarti del tempo e' il singolo passaggio di `apt-get`.

**Linux, finestre native con la scheda integrata (Intel o AMD):**

```bash
xhost +local:docker
docker compose -f docker-compose.yml -f docker-compose.linux.yml up -d
```

**Linux, finestre native con la scheda NVIDIA** (serve il NVIDIA Container
Toolkit sul computer: la guida ha i comandi):

```bash
xhost +local:docker
docker compose -f docker-compose.yml -f docker-compose.linux.yml -f docker-compose.nvidia.yml up -d
```

Prima del primo avvio, crea nella tua home la cartella `exchange`: nel
container compare allo stesso posto, `~/exchange`, in lettura e scrittura.

```bash
mkdir -p ~/exchange                # Linux e macOS
mkdir -Force $HOME\exchange        # Windows, in PowerShell
```

**Windows, macOS, o Linux con il browser:**

```bash
docker compose up -d
# apri http://localhost:6080
```

I comandi si danno sempre da un terminale del proprio computer (terminale
Linux, PowerShell, Terminale macOS), entrando nel container con:

```bash
docker compose exec futbot bash
```

Nel container si lavora come utente `user`, non root; per i comandi da
amministratore c'è `sudo`, senza password. Il desktop nel browser serve solo da
schermo per le finestre grafiche. Dentro il container:

```bash
ros2 launch futbot match.launch.py rviz:=blue
```

La palla si spinge con il corpo; dopo un gol l'arbitro rimette tutto al
centro da solo.

**La guida completa, con l'installazione per i tre sistemi operativi e
l'esercizio della lezione del 2 dicembre, è in `guida/guida-futbot.html`.**

---

## Scelte di progetto

**Il robot non si autobilancia.** Le gambe sono rigide e terminano in due ruote
motrici; dietro c'è un pattino che fa da terzo punto d'appoggio. Si guida come
un differential drive e non cade mai. Un bipede che si bilancia davvero
richiede un controllore di equilibrio, cade continuamente e costa molta CPU:
inadatto a un laboratorio dove deve funzionare su qualunque portatile.

La stabilità dipende da due numeri che devono restare coerenti: `hip_com_x`
nel file xacro arretra il baricentro di 34 mm rispetto all'asse delle ruote, e
questo fissa la soglia di ribaltamento a circa 1,6 m/s²; per questo
`max_linear_acceleration` nella trazione è limitata a 1,0. Se cambi uno dei
due, ricontrolla l'altro — i commenti nel file spiegano il legame.

**Motore di disegno `ogre2`, al massimo quattro thread.** Due impostazioni
trovate misurando, non a tavolino. Con `ogre`, la versione 1, la telecamera
bloccava la fisica fino a 14 secondi alla volta: Gazebo ferma la simulazione
finché l'immagine di un sensore non è disegnata. Con `ogre2` i blocchi sono
spariti. E llvmpipe, il programma che disegna senza scheda video, apre di
default un thread per ogni thread del processore: su un portatile da 28
thread il container arrivava al 1373% di CPU, sceso al 278% limitandoli a
quattro (`/etc/futbot-env.sh`, `LP_NUM_THREADS`). Per diagnosticare i blocchi
c'è `ros2 run futbot stall_monitor.py`.

**La telecamera è dimensionata, non eliminata.** Nel container la grafica è
disegnata dalla CPU, e il costo di una camera simulata si misura in pixel al
secondo. Il default è 320×240 a 10 Hz, cioè 0,77 Mpx/s: quarantotto volte meno
di una camera lasciata ai valori tipici di 1280×960 a 30 Hz, che sarebbero
36,9 Mpx/s. A quella risoluzione la vista in prima persona è perfettamente
guardabile. `cam_quality:=low|med|high` per cambiarla, `camera:=false` per
spegnerla.

Tutti gli altri sensori sono di pura fisica e non toccano il rendering: IMU,
stato dei giunti, odometria, posizione vera del robot e della palla. Il lidar
2D esiste ma è spento, perché è il secondo sensore in ordine di costo:
`lidar:=true` per accenderlo.

**Gazebo Harmonic, non Fortress.** Su ROS 2 Humble l'abbinamento predefinito
sarebbe Fortress, che però usa ancora i comandi `ign gazebo`. Harmonic arriva
dai pacchetti binari di `packages.osrfoundation.org`
(`ros-humble-ros-gzharmonic`), ha i comandi `gz sim` e un supporto LTS più
lungo.

---

## Struttura

```
docker/            immagine: ROS 2 + Gazebo + desktop noVNC
guida/             guida per Linux, Windows e macOS
template/          modelli di nodo publisher e subscriber per l'esercizio
tools/             heartbeat_host.py, per la diagnosi dei blocchi
ws/src/futbot/
  urdf/            il robot (misure e masse raccolte in testa al file)
  worlds/          campo, porte, palla
  launch/          match.launch.py
  rviz/            viste in prima persona per i due robot
  scripts/         arbitro, stall_monitor
```

## Varianti di avvio

```bash
ros2 launch futbot match.launch.py rviz:=blue             # vista in prima persona
ros2 launch futbot match.launch.py robots:=1              # un solo robot
ros2 launch futbot match.launch.py cam_quality:=low       # telecamera a 192x144
ros2 launch futbot match.launch.py camera:=false          # nessuna telecamera
ros2 launch futbot match.launch.py gui:=false             # solo topic, senza finestra
ros2 launch futbot match.launch.py lidar:=true            # lidar 2D attivo
```

## Modificare il codice

Nel `docker-compose.yml` togli il commento alla riga `./ws/src:/home/user/ws/src:rw`
nel blocco `volumes`, così la cartella locale `ws/src` sostituisce quella
interna. Poi, da un terminale del
container:

```bash
cd ~/ws && colcon build && source install/setup.bash
```

---

Licenza MIT.
