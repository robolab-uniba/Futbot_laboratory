# futbot — partita di calcio teleoperata in ROS 2

Due robot calciatori in un campo con porte e palla, simulati in Gazebo Sim. Ogni robot ha una **telecamera fra gli occhi** e un **collo articolato** su due assi: quello che vede il robot si guarda in RViz.

Funziona su **Linux, Windows e macOS** con la stessa immagine Docker, in due modi:

- **Linux**: Gazebo e RViz si aprono come finestre normali sulla tua scrivania, disegnate dalla scheda video.
- **Windows e macOS**: Docker gira dentro una macchina virtuale che non vede né lo schermo né la scheda video, quindi la grafica passa da un desktop dentro il container, servito nel browser.

---

## Requisiti

| | |
|---|---|
| **Docker** | Docker Desktop (Windows/macOS) o Docker Engine (Linux) |
| **RAM** | 8 GB minimo |
| **Disco** | 15 GB liberi (l'immagine finita occupa 4-5 GB) |
| **Browser** | solo Windows e macOS: Chrome, Edge, Firefox o Safari |
| **GPU** | su Linux viene usata se c'è; su Windows e macOS non serve e non viene usata |

Non serve installare ROS 2 né Gazebo: sono dentro l'immagine.

---

## 1. Installare Docker

### Linux (Ubuntu e derivate)

```bash
sudo apt update
sudo apt install -y docker.io docker-compose-v2
sudo usermod -aG docker $USER
```

Esci e rientra nella sessione perché il gruppo `docker` abbia effetto, poi verifica:

```bash
docker run hello-world
```

Serve anche `xhost`, che autorizza il container ad aprire finestre sul tuo schermo. Su Ubuntu desktop c'è già; se manca: `sudo apt install x11-xserver-utils`.

### Windows 10 e 11

**a. Virtualizzazione.** Apri Gestione attività (`Ctrl+Shift+Esc`) → **Prestazioni → CPU** e controlla in basso a destra la voce *Virtualizzazione*. Se è **Disabilitata**, va attivata nel BIOS: spegni, riaccendi e premi ripetutamente il tasto di accesso (HP `F10`, Lenovo `F1`/`F2`, Dell `F2`, Asus e Acer `F2` o `Canc`). La voce si chiama **Virtualization Technology** sui processori Intel e **SVM Mode** sugli AMD: portala su *Enabled*, salva con `F10`.

**b. WSL2.** Apri PowerShell **come amministratore** e controlla prima se c'è già:

```powershell
wsl --status
```

Se compaiono la versione predefinita e quella del kernel, è già installato: passa al punto c. Se non restituisce niente, oppure stampa l'elenco di tutte le opzioni disponibili, WSL non c'è — Windows include un `wsl.exe` segnaposto che risponde solo a pochi comandi ed è facile scambiarlo per un'installazione funzionante. In quel caso:

```powershell
wsl --install --no-distribution
```

Poi **riavvia il computer**. Il flag `--no-distribution` installa solo il motore: Docker si crea le proprie distribuzioni e non serve averne una personale.

**c. Docker Desktop.** Scaricalo da `docker.com`, versione **Windows – AMD64**, lasciando spuntata l'opzione *Use WSL 2 instead of Hyper-V*. Al primo avvio accetta i termini; quando propone di creare un account cerca *Continue without signing in*, non serve registrarsi.

Verifica in PowerShell:

```powershell
docker run hello-world
```

### macOS

Scarica Docker Desktop da `docker.com` scegliendo la versione giusta: **Apple Silicon** per i Mac M1, M2, M3 e successivi, **Intel chip** per i Mac più vecchi. Se non sai quale hai, menu Apple → *Informazioni su questo Mac*.

Trascina nella cartella Applicazioni, avvia, accetta i termini e salta la creazione dell'account. Poi dal Terminale:

```bash
docker run hello-world
```

> Sui Mac Apple Silicon l'immagine viene costruita in locale, quindi risulta nativa arm64: nessuna emulazione e nessun rallentamento.

> **Perché sul Mac si passa dal browser.** Docker per Mac gira dentro una macchina virtuale che non ha accesso alla scheda video. L'alternativa sarebbe XQuartz, il server X11 per macOS, che però offre solo OpenGL 2.1 in modalità indiretta, mentre Gazebo ne richiede almeno la 3.3. E anche facendo disegnare il container e spedendo i pixel a XQuartz, il protocollo X11 non comprime nulla: andrebbe peggio del browser.

---

## 2. Costruire l'immagine

Da qui i comandi sono **identici sui tre sistemi**. Apri un terminale (PowerShell su Windows) nella cartella del progetto, quella che contiene `docker-compose.yml`:

```bash
docker compose build
```

La prima costruzione scarica circa **2 GB** di pacchetti, che diventano 4-5 GB su disco. Su una macchina recente con una connessione decente sono **circa 10 minuti**; su una connessione lenta o con un disco meccanico si arriva a 30-40.

Non sta compilando quasi nulla: tre quarti del tempo è il singolo passaggio di `apt-get`, che scarica e scompatta Gazebo, RViz e il driver grafico software. Scorreranno centinaia di righe: è normale. Il segnale che qualcosa non va sarebbe uno stop netto con la scritta `ERROR`.

Se la build si interrompe e la rilanci, i passaggi già completati sono in cache e riprende da dove si era fermata.

---

## 3. Avviare

Qui i percorsi si separano. In tutti, però, **i comandi si danno da un terminale del tuo computer**: il terminale su Linux, PowerShell su Windows, il Terminale su macOS. Per entrare nel container:

```bash
docker compose exec futbot bash
```

Ti ritrovi dentro come utente `user`, non root, con ROS già caricato e la copia e incolla di sempre. Per i comandi da amministratore c'è `sudo`, senza password. Per avere più terminali nel container, ad esempio uno per il launch e uno per i comandi, apri più schede del tuo terminale e ripeti il comando in ognuna.

### La cartella exchange

Il container vede una cartella del tuo computer: **exchange**, nella tua home. Dentro il container sta nello stesso posto, `~/exchange`: quello che ci metti da una parte compare subito dall'altra, e resta sul tuo computer anche dopo `docker compose down`. Va creata una volta sola, **prima del primo avvio**.

Linux e macOS:

```bash
mkdir -p ~/exchange
```

Windows, in PowerShell:

```powershell
mkdir -Force $HOME\exchange
```

La home è `/home/NOME` su Linux, `/Users/NOME` su macOS e `C:\Users\NOME` su Windows. Se dimentichi di crearla, Docker la crea da solo all'avvio, ma su Linux la crea di proprietà di root e il container non può scriverci: rimedia con `sudo chown $USER: ~/exchange`.

> **Solo su Linux.** L'utente del container ha UID 1000, che di solito è anche il tuo: controlla con `id -u`. Se coincide, i file creati in `~/exchange` dal container sono tuoi. Se è diverso, ricostruisci l'immagine con il tuo numero: `docker compose build --build-arg USER_UID=$(id -u) --build-arg USER_GID=$(id -g)`. Su Windows e macOS non serve.

### Linux: finestre native, niente VNC

Gazebo e RViz si aprono come finestre normali sulla tua scrivania, disegnate dalla scheda video. Due varianti, a seconda di quale scheda vuoi usare.

#### Con la scheda integrata (Intel o AMD)

Dalla cartella del progetto:

```bash
xhost +local:docker
docker compose -f docker-compose.yml -f docker-compose.linux.yml up -d
```

`xhost` autorizza il container ad aprire finestre sul tuo schermo e va ridato a ogni nuova sessione grafica, cioè dopo un riavvio o un logout. Solo `up` ha bisogno dei file `-f`: tutti gli altri comandi funzionano con il file principale da solo.

Per sapere chi sta disegnando:

```bash
docker compose exec futbot bash -c "glxinfo -B | grep -i renderer"
```

Deve comparire **Intel** o **AMD**. Se compare **llvmpipe**, la scheda integrata non è raggiungibile e sta disegnando la CPU: succede sui computer con la sola NVIDIA, o sui portatili impostati per usare solo la NVIDIA. In quel caso usa la variante qui sotto.

#### Con la scheda NVIDIA

Servono due cose sul tuo Linux. La prima è il driver proprietario NVIDIA: `nvidia-smi` deve rispondere con una tabella che nomina la tua scheda. La seconda, da installare una volta sola, è il **NVIDIA Container Toolkit**, che permette a Docker di usare la scheda. Questi sono i comandi della documentazione ufficiale NVIDIA:

```bash
sudo apt-get update && sudo apt-get install -y --no-install-recommends ca-certificates curl gnupg2

curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | \
  sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg

curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | \
  sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
  sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list

sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

Verifica che Docker veda la scheda:

```bash
docker run --rm --gpus all ubuntu nvidia-smi
```

Deve stampare la stessa tabella di `nvidia-smi`. Poi si avvia con un terzo file:

```bash
xhost +local:docker
docker compose -f docker-compose.yml -f docker-compose.linux.yml -f docker-compose.nvidia.yml up -d
```

e la verifica di chi disegna deve nominare la tua scheda, per esempio **NVIDIA GeForce RTX**.

> **Portatili con due schede.** Di solito lo schermo è collegato alla integrata. `docker-compose.nvidia.yml` chiede alla NVIDIA di disegnare comunque e di passare l'immagine alla integrata per mostrarla, il cosiddetto *PRIME render offload*. Tieni il portatile collegato alla corrente: in batteria la NVIDIA viene limitata.

### Windows e macOS: desktop nel browser

```bash
docker compose up -d
```

Poi apri **http://localhost:6080** nel browser. Dopo una ventina di secondi compare una scrivania con lo sfondo del campo. Serve solo da schermo: lì compaiono le finestre di Gazebo e di RViz, mentre i comandi li dai dal terminale del tuo computer con `docker compose exec futbot bash`, come sopra.

### Linux con il browser

È la quarta opzione: lo stesso percorso di Windows e macOS, con tutto il disegno fatto in software dentro il container e mostrato nel browser. Su Linux serve in due casi: per vedere **esattamente** quello che vedranno gli studenti con Windows e macOS, e come ripiego se le finestre native non partono, per esempio su una macchina remota senza schermo.

```bash
docker compose up -d
```

Poi apri **http://localhost:6080**. Se prima usavi le finestre native, ferma prima il container con `docker compose down`: sono i file `-f` aggiuntivi a togliere il desktop virtuale, e vanno lasciati fuori.

### Fermare tutto

Su tutti i sistemi:

```bash
docker compose down
```

---

## 4. Lanciare la simulazione

Apri un terminale sul tuo computer, entra nel container con `docker compose exec futbot bash` e lancia la simulazione:

```bash
ros2 launch futbot match.launch.py
```

Su Linux con la scheda video la finestra compare in pochi secondi. Su Windows e macOS **il primo avvio richiede uno o due minuti**, perché il motore grafico si inizializza via software: non è bloccato.

La simulazione è pronta quando vedi il campo con i due robot. Per vedere i topic disponibili, apri un'altra scheda del tuo terminale, entra nel container con lo stesso comando e scrivi:

```bash
ros2 topic list
```

La palla si spinge con il corpo. L'arbitro conta i gol e li annuncia nel terminale del launch; dopo una rete rimette palla e robot al centro da solo.

### Varianti di avvio

```bash
ros2 launch futbot match.launch.py rviz:=blue          # con la vista in prima persona
ros2 launch futbot match.launch.py robots:=1           # un solo robot: macchine lente
ros2 launch futbot match.launch.py cam_quality:=low    # telecamera a 192x144
ros2 launch futbot match.launch.py camera:=false       # nessuna telecamera
ros2 launch futbot match.launch.py gui:=false          # senza finestra: solo i topic
ros2 launch futbot match.launch.py lidar:=true         # accende anche il lidar 2D
```

---

## 5. Vedere con gli occhi del robot

Il robot ha una telecamera montata fra i due occhi, su una testa che ruota su due assi: imbardata (destra e sinistra) e beccheggio (su e giù). L'immagine si guarda in **RViz**.

### Avviare RViz

Il modo più rapido è farlo partire insieme alla partita:

```bash
ros2 launch futbot match.launch.py rviz:=blue
```

Oppure a mano, da un terminale a partita già avviata:

```bash
rviz2 -d $(ros2 pkg prefix futbot)/share/futbot/rviz/fpv_blue.rviz
```

Per il robot gold, `fpv_gold.rviz`. La configurazione contiene:

- **Occhi del robot** — il riquadro con l'immagine della telecamera: è la vista in prima persona
- **RobotModel** — il modello 3D, in cui si vede la testa muoversi davvero
- **Lidar** e **Odometria** — spenti, si accendono con la spunta

---

## 6. Esercizio per la lezione del 2 dicembre

### Guidare il robot da tastiera

Il compito è scrivere un programma che, premendo dei tasti, muova **le ruote** del robot e **la sua testa**. Quali tasti usare, quanto va veloce il robot, quanto ruota la testa a ogni pressione: lo decidete voi. I movimenti potete personalizzarli come preferite.

### I topic giusti li trovate voi

Il simulatore espone parecchi topic e questa guida non vi dice quali sono quelli giusti: **scoprirlo fa parte dell'esercizio**. Alcuni topic portano i dati dei sensori, altri aspettano dei comandi. Il metodo è sperimentale: elencate i topic, guardate di che tipo è ognuno, provate a pubblicarci sopra un messaggio e guardate in Gazebo o in RViz che cosa succede.

### Comandi utili

Tutti si danno in un terminale del container.

| Comando | Che cosa fa |
|---|---|
| `ros2 topic list` | elenca i topic attivi |
| `ros2 topic list -t` | li elenca con il tipo di messaggio accanto |
| `ros2 topic info -v /nome_topic` | tipo del messaggio, chi pubblica e chi ascolta |
| `ros2 topic echo /nome_topic` | mostra i messaggi che passano sul topic, finché non premi `Ctrl+C` |
| `ros2 topic hz /nome_topic` | quanti messaggi al secondo arrivano |
| `ros2 interface show pacchetto/msg/Tipo` | com'è fatto un messaggio: i campi e il loro tipo |
| `ros2 interface proto pacchetto/msg/Tipo` | un messaggio d'esempio già compilato, da copiare nel comando sotto |
| `ros2 topic pub --once /nome_topic pacchetto/msg/Tipo "{campo: valore}"` | pubblica un messaggio, una volta sola |
| `ros2 topic pub -r 10 /nome_topic pacchetto/msg/Tipo "{campo: valore}"` | lo ripubblica 10 volte al secondo, finché non premi `Ctrl+C` |

### Dove scrivere il programma

Nella cartella `exchange` (passaggio 3), che potete modificare con l'editor del vostro computer.

### Ripasso: workspace, pacchetto, build e source

**1. Creare il workspace**, dentro `exchange`:

```bash
mkdir -p ~/exchange/ros2_ws/src
```

**2. Creare un pacchetto Python**, nella cartella `src`:

```bash
cd ~/exchange/ros2_ws/src
ros2 pkg create --build-type ament_python --license Apache-2.0 nome_pacchetto --dependencies rclpy
```

**3. Compilare**, sempre dalla cartella principale del workspace:

```bash
cd ~/exchange/ros2_ws
colcon build
```

**4. Fare il source**, in ogni terminale in cui usate il pacchetto e di nuovo dopo ogni build:

```bash
source ~/exchange/ros2_ws/install/setup.bash
```

### Due modelli da cui partire

Cliccate sul nome per aprire il file. Li trovate nella cartella `template` del progetto e, dentro il container, in `~/template`:

- [`publisher_template.py`](../template/publisher_template.py) — un nodo che pubblica un messaggio a intervalli regolari
- [`subscriber_template.py`](../template/subscriber_template.py) — un nodo che ascolta un topic e stampa quello che riceve

In testa a ogni file c'è scritto come aggiungerlo al pacchetto.

---

## 7. Se qualcosa non funziona

| Sintomo | Soluzione |
|---|---|
| **Linux: la finestra di Gazebo non compare**, nel terminale `could not connect to display` | Manca l'autorizzazione: `xhost +local:docker` dal tuo terminale, poi rilancia. Va ridato dopo ogni riavvio o logout. |
| **Linux NVIDIA: `could not select device driver "nvidia"`** | Docker non sa ancora usare la scheda: manca il NVIDIA Container Toolkit, oppure dopo l'installazione non è stato dato `sudo nvidia-ctk runtime configure --runtime=docker` seguito da `sudo systemctl restart docker`. |
| **Linux NVIDIA: `glxinfo` dice ancora llvmpipe o Intel** | Verifica sul tuo Linux che `nvidia-smi` risponda e che la prova `docker run --rm --gpus all ubuntu nvidia-smi` stampi la tabella. Poi controlla di aver avviato con **tutti e tre** i file `-f`. |
| **Linux: le finestre sono lente** | Controlla chi disegna con `glxinfo -B \| grep -i renderer` nel container. Se dice llvmpipe, la scheda video non è raggiungibile: verifica che esista `/dev/dri` sul tuo Linux e di aver avviato con entrambi i file `-f`. Poi, nel container, `id` deve elencare anche i gruppi della scheda video, di solito `video` e `render`: all'avvio vengono aggiunti da soli, quindi chiudi e riapri il terminale del container. |
| Errore `0x80370102` all'avvio di WSL | Virtualizzazione disattivata nel BIOS. |
| `wsl --status` stampa l'elenco delle opzioni | WSL non installato: `wsl --install --no-distribution` da amministratore. |
| `localhost:6080` non risponde | Attendi 30 secondi. Poi `docker compose ps` per lo stato e `docker compose logs` per l'output. |
| **La simulazione va assurdamente piano** (Real Time Factor sotto 0,01) | Non è lentezza, è più di una simulazione in esecuzione. Succede quando si chiude il launch con `Ctrl+C` e si rilancia senza che il vecchio Gazebo sia morto. Conta con `pgrep -c -f "gz sim server"`: deve dare **1**. Se dà di più, `pkill -f "gz sim"` e rilancia. Nota che `pgrep -af "gz sim"` mostra **tre** righe per una sola simulazione — lanciatore, server e finestra — ed è normale. |
| **Gazebo si apre ma non ci sono i robot** | Il campo c'è, i robot no: significa che `robot_state_publisher` non sta pubblicando la descrizione e `create` aspetta un topic che non arriva. Controlla con `ros2 node list` che ci sia `/blue/robot_state_publisher`, e con `ros2 topic echo /blue/robot_description --once` che pubblichi qualcosa. Se manca, guarda l'errore nel terminale del launch. |
| La finestra di Gazebo non compare | Aspetta due minuti. Controlla anche la barra in basso: potrebbe essere minimizzata. |
| **Tutto va a scatti su un portatile modesto** | In ordine: `robots:=1` dimezza fisica e telecamere; `cam_quality:=low` porta la telecamera a 192×144, `camera:=false` la spegne; rimpicciolisci la finestra di Gazebo, perché il disegno in software costa in proporzione all'area. Su Windows e macOS, in Docker Desktop → **Settings → Resources**, assegna almeno 4 CPU e 5 GB di memoria. |
| Gazebo parte ma lo schermo resta nero | Memoria condivisa insufficiente: verifica che `shm_size: "512m"` sia presente in `docker-compose.yml`. |
| Il robot si ribalta | Il margine di stabilità dipende da due numeri che devono restare coerenti: `hip_com_x` nel file xacro e `max_linear_acceleration` nella trazione. I commenti nel file spiegano il legame. |
| **La simulazione si blocca per secondi** | Verifica di non aver lanciato con `sensor_engine:=ogre`: con quel motore la telecamera ferma la fisica. Il default `ogre2` non ha il problema. Per misurare i blocchi uno per uno: `ros2 run futbot stall_monitor.py`. |
| **L'immagine della telecamera è nera** | Controlla che arrivi: `ros2 topic hz /blue/camera` deve dare circa 10. Se arriva ma è nera, prova `sensor_engine:=ogre`. |
| **Il riquadro in RViz resta vuoto** | Verifica che l'immagine arrivi: `ros2 topic hz /blue/camera`. Se non arriva nulla, è il problema della riga sopra. Se arriva, controlla il topic nel display *Occhi del robot*. |
| **In RViz il modello 3D non compare** | Serve il frame fisso `world`: in *Global Options → Fixed Frame* deve esserci `world`. Se è vuoto, il launch non ha avviato le trasformate statiche: aspetta qualche secondo e riapri RViz. |
| **In `~/exchange` nel container non c'è niente** | La cartella deve chiamarsi esattamente `exchange` e stare nella home: `ls ~/exchange` su Linux e macOS, `dir $HOME\exchange` in PowerShell. Se l'hai creata dopo l'avvio, `docker compose up -d` ricrea il container e la collega. |
| **Linux: `Permission denied` scrivendo in exchange** | Se la cartella l'ha creata Docker, è di root: `sudo chown -R $USER: ~/exchange`. Se `id -u` sul tuo Linux non dà 1000, ricostruisci con `docker compose build --build-arg USER_UID=$(id -u) --build-arg USER_GID=$(id -g)`. |
| `pull access denied for futbot` durante `up` | Innocuo: Compose cerca l'immagine su Docker Hub prima di costruirla. La riga `pull_policy: build` nel compose lo evita. |
| Un processo viene terminato con `Killed` | Memoria esaurita. Su Windows crea `C:\Users\NOME\.wslconfig` con `[wsl2]` e `swap=4GB` su due righe, poi `wsl --shutdown`. |

---

## Comandi di gestione

| Comando | Cosa fa |
|---|---|
| `docker compose up -d` | avvia il container |
| `docker compose down` | lo ferma e lo rimuove |
| `docker compose logs -f` | mostra l'output |
| `docker compose exec futbot bash` | apre un terminale nel container |
| `docker compose build --no-cache` | ricostruisce da zero |
| `wsl --shutdown` | (solo Windows) libera la memoria dopo aver chiuso Docker Desktop |

### Dentro il container

| Comando | Cosa fa |
|---|---|
| `pgrep -c -f "gz sim server"` | quante simulazioni sono in esecuzione: deve dare **1** |
| `pkill -f "gz sim"` | chiude le simulazioni rimaste appese dopo un `Ctrl+C` |
| `gz topic -e -t /world/football/stats -n 1 \| grep real_time_factor` | legge il Real Time Factor da riga di comando |
| `ros2 node list --no-daemon` | elenca i nodi scavalcando il demone della CLI, che a volte risponde vuoto |

Se la palla si incastra contro una sponda, questo comando rimette palla e robot al centro, come dopo un gol:

```bash
gz service -s /world/football/control --reqtype gz.msgs.WorldControl \
  --reptype gz.msgs.Boolean --timeout 3000 --req 'reset: {all: true}'
```

---

## Struttura del progetto

```
futbot/
├── docker-compose.yml          avvio del container
├── docker-compose.linux.yml    solo Linux: finestre native con la scheda integrata
├── docker-compose.nvidia.yml   solo Linux: in aggiunta al precedente, per la NVIDIA
├── docker/
│   ├── Dockerfile              ROS 2 Humble + Gazebo Harmonic + noVNC
│   ├── entrypoint.sh
│   ├── supervisord.conf        Xvfb, fluxbox, x11vnc, websockify (solo browser)
│   ├── fluxbox-menu            voci del menu della scrivania
│   ├── fluxbox-init            sfondo e barra delle finestre
│   ├── fbsetbg                 imposta lo sfondo senza finestre di avviso
│   ├── futbot-env.sh           ROS, workspace e thread di disegno per ogni shell
│   └── wallpaper.png           lo sfondo della scrivania, sostituibile
├── guida/                      questo documento
├── template/
│   ├── publisher_template.py   modello di nodo che pubblica
│   └── subscriber_template.py  modello di nodo che ascolta
├── tools/
│   └── heartbeat_host.py       battito fuori da Docker, per la diagnosi dei blocchi
└── ws/src/futbot/
    ├── urdf/
    │   └── futbot.urdf.xacro   il robot, con i numeri da regolare in testa
    ├── worlds/
    │   └── football.sdf        campo, porte, palla
    ├── launch/
    │   └── match.launch.py     avvia tutto
    ├── rviz/
    │   ├── fpv_blue.rviz       vista in prima persona, robot blue
    │   └── fpv_gold.rviz       idem, robot gold
    └── scripts/
        ├── referee.py          gol, punteggio, ripartenza
        └── stall_monitor.py    scopre chi si ferma quando la simulazione va a scatti
```

I file sono commentati in italiano. Nel file xacro del robot tutte le misure e le masse sono raccolte in testa, quindi si possono cambiare senza cercarle nel corpo del modello.

---

*ROS 2 Humble · Gazebo Harmonic · Docker*
