#!/usr/bin/env python3
"""
match.launch.py - avvia la partita completa.

    ros2 launch futbot match.launch.py                     # 2 robot, telecamere accese
    ros2 launch futbot match.launch.py rviz:=blue          # con la vista in prima persona
    ros2 launch futbot match.launch.py robots:=1           # 1 robot: macchine lente
    ros2 launch futbot match.launch.py cam_quality:=low    # telecamera a 192x144
    ros2 launch futbot match.launch.py camera:=false       # nessuna telecamera
    ros2 launch futbot match.launch.py gui:=false          # solo server, senza finestra
    ros2 launch futbot match.launch.py lidar:=true         # accende anche il lidar 2D

I DUE MOTORI DI RENDERING SONO SEPARATI:
  render_engine  disegna la finestra di Gazebo         (default ogre2)
  sensor_engine  disegna le immagini della telecamera  (default ogre2)

PERCHE' OGRE2 E NON OGRE. All'inizio il default era "ogre", la versione 1,
scelta pensando che fosse piu' leggera senza scheda video. Misurato su
un portatile, in disegno software:
  - con la telecamera accesa la simulazione si bloccava fino a 14 secondi
    alla volta, 22 secondi fermi su 107: Gazebo ferma la fisica finche'
    l'immagine del sensore non e' disegnata, e con ogre quel disegno a
    volte non finiva per secondi;
  - la finestra si fermava per 0,6-1 secondo anche a simulazione regolare.
Con ogre2 entrambi i problemi sono spariti. Su Harmonic ogre2 e' il
motore principale e collaudato; ogre resta disponibile per confronto.

COSTO DELLA TELECAMERA, in pixel al secondo per robot:
  low    192x144 @  6 Hz  =  0,17 Mpx/s
  med    320x240 @ 10 Hz  =  0,77 Mpx/s   <- default
  high   640x480 @ 15 Hz  =  4,61 Mpx/s
Per confronto, una camera lasciata ai valori tipici di 1280x960 a 30 Hz
sarebbe 36,9 Mpx/s: quarantotto volte il default scelto qui.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    ExecuteProcess,
    OpaqueFunction,
    SetEnvironmentVariable,
    TimerAction,
)
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


# Squadre: nome, colore maglia, colore dettagli, x di partenza, imbardata
TEAMS = [
    ("blue", "0.05 0.25 0.85 1", "1.0 0.85 0.10 1", -2.0, 0.0),
    ("gold", "0.95 0.75 0.05 1", "0.05 0.45 0.20 1", 2.0, 3.14159),
]

# SIM_CLOCK_NODES
# Gazebo pubblica il tempo della simulazione su /clock a ogni passo di
# fisica, cioe' 500 volte al secondo. Ogni nodo con use_sim_time li riceve
# tutti, e in Python costa: misurato circa il 35-50% di un core per nodo,
# anche a robot fermo. Per questo l'arbitro usa l'orologio normale: per
# aspettare la ripartenza dopo un gol va benissimo. Lo stesso vale per i
# nodi che non hanno bisogno di misurare il tempo della simulazione.

SPAWN_Z = 0.23         # altezza del bacino da terra + un po' d'aria

# preset della telecamera: larghezza, altezza, frequenza
CAM_PRESETS = {
    "low":  ("192", "144", "6"),
    "med":  ("320", "240", "10"),
    "high": ("640", "480", "15"),
}


def _spawn_team(team, urdf_xacro, use_lidar, use_camera, cam):
    """Tutti i nodi di una squadra."""
    name, shirt, trim, x, yaw = team
    prefix = f"{name}_"
    cam_w, cam_h, cam_fps = cam

    # ParameterValue con value_type=str e' OBBLIGATORIO.
    # Senza, launch prova a dedurre il tipo del parametro dal contenuto
    # della stringa prodotta da xacro: su un URDF lungo la deduzione
    # fallisce, robot_state_publisher non parte, nessuno pubblica
    # /<ns>/robot_description e "create" resta in attesa di un topic che
    # non arrivera' mai. Gazebo si apre regolarmente ma i robot non entrano.
    robot_description = ParameterValue(Command([
        "xacro ", urdf_xacro,
        " prefix:=", prefix,
        " ns:=", name,
        " shirt:='", shirt, "'",
        " trim:='", trim, "'",
        " use_lidar:=", use_lidar,
        " use_camera:=", use_camera,
        " cam_w:=", cam_w,
        " cam_h:=", cam_h,
        " cam_fps:=", cam_fps,
    ]), value_type=str)

    nodes = []

    # 1. descrizione del robot: serve a Gazebo per lo spawn e a RViz per il TF.
    #    I rimappaggi di /tf portano le trasformate sul canale globale, quello
    #    che RViz legge: senza, finirebbero in /blue/tf e RViz non le vedrebbe.
    nodes.append(Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        namespace=name,
        name="robot_state_publisher",
        # su schermo e non nel log: se questo nodo non parte, non entra
        # nessun robot, ed e' bene vederlo subito
        output="screen",
        parameters=[{
            "robot_description": robot_description,
            "use_sim_time": True,
        }],
        remappings=[("/tf", "/tf"), ("/tf_static", "/tf_static")],
    ))

    # 2. ancora il riferimento di odometria al mondo, cosi' in RViz i due
    #    robot compaiono nelle posizioni giuste e si puo' usare un solo
    #    frame fisso
    nodes.append(Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        name=f"anchor_{name}",
        output="log",
        arguments=[
            "--x", str(x), "--y", "0.0", "--z", str(SPAWN_Z),
            "--yaw", str(yaw), "--pitch", "0.0", "--roll", "0.0",
            "--frame-id", "world",
            "--child-frame-id", f"{prefix}odom",
        ],
    ))

    # 3. inserisce il robot nel mondo, dopo che Gazebo e' su
    nodes.append(TimerAction(period=8.0, actions=[Node(
        package="ros_gz_sim",
        executable="create",
        name=f"spawn_{name}",
        output="screen",
        arguments=[
            "-topic", f"/{name}/robot_description",
            "-name", name,
            "-x", str(x), "-y", "0.0", "-z", str(SPAWN_Z),
            "-Y", str(yaw),
        ],
    )]))

    # 4. ponte fra i topic di Gazebo e quelli di ROS 2
    bridge = [
        f"/{name}/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist",
        f"/{name}/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry",
        f"/{name}/imu@sensor_msgs/msg/Imu[gz.msgs.IMU",
        f"/{name}/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model",
        f"/{name}/boot_cmd@std_msgs/msg/Float64]gz.msgs.Double",
        f"/{name}/neck_pan_cmd@std_msgs/msg/Float64]gz.msgs.Double",
        f"/{name}/neck_tilt_cmd@std_msgs/msg/Float64]gz.msgs.Double",
        f"/model/{name}/pose@geometry_msgs/msg/Pose[gz.msgs.Pose",
    ]
    if use_camera == "true":
        bridge.append(f"/{name}/camera@sensor_msgs/msg/Image[gz.msgs.Image")
        bridge.append(
            f"/{name}/camera/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo")
    if use_lidar == "true":
        bridge.append(f"/{name}/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan")

    nodes.append(TimerAction(period=4.0, actions=[Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        name=f"bridge_{name}",
        output="log",
        arguments=bridge,
        parameters=[{"use_sim_time": True}],
    )]))

    # 5. le trasformate dell'odometria calcolate da Gazebo, portate su /tf
    nodes.append(TimerAction(period=4.0, actions=[Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        name=f"bridge_tf_{name}",
        output="log",
        arguments=[f"/{name}/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V"],
        parameters=[{"use_sim_time": True}],
        remappings=[(f"/{name}/tf", "/tf")],
    )]))

    return nodes


def _setup(context, *args, **kwargs):
    pkg = get_package_share_directory("futbot")
    world = os.path.join(pkg, "worlds", "football.sdf")
    urdf_xacro = os.path.join(pkg, "urdf", "futbot.urdf.xacro")

    n_robots = int(LaunchConfiguration("robots").perform(context))
    gui = LaunchConfiguration("gui").perform(context).lower() == "true"
    engine = LaunchConfiguration("render_engine").perform(context)
    sengine = LaunchConfiguration("sensor_engine").perform(context)
    use_lidar = LaunchConfiguration("lidar").perform(context).lower()
    use_camera = LaunchConfiguration("camera").perform(context).lower()
    quality = LaunchConfiguration("cam_quality").perform(context).lower()
    which_rviz = LaunchConfiguration("rviz").perform(context).lower()

    cam = CAM_PRESETS.get(quality, CAM_PRESETS["med"])

    gz_cmd = ["gz", "sim", "-r", "-v", "2"]
    if not gui:
        gz_cmd.append("-s")                  # solo server, nessuna finestra
    gz_cmd += [world, "--render-engine-server", sengine]
    if gui:
        gz_cmd += ["--render-engine-gui", engine]

    # Thread di llvmpipe. Di default ne apre uno per ogni thread del
    # processore in ogni processo che disegna: misurato su un portatile da
    # 28 thread, la finestra di Gazebo saliva a 113 thread e al 939% di CPU,
    # con blocchi di un secondo; con 4 thread e' scesa al 254% e il
    # container da 1373% a 278%. Le shell del container lo impostano gia'
    # (/etc/futbot-env.sh); qui e' una rete di sicurezza per chi lancia
    # da un ambiente diverso. Un valore gia' presente viene rispettato.
    actions = []
    if not os.environ.get("LP_NUM_THREADS"):
        try:
            ncpu = len(os.sched_getaffinity(0))
        except (AttributeError, OSError):
            ncpu = os.cpu_count() or 4
        actions.append(SetEnvironmentVariable("LP_NUM_THREADS", str(min(4, ncpu))))

    actions += [
        ExecuteProcess(cmd=gz_cmd, output="screen"),

        # orologio della simulazione e posizione della palla, condivisi
        TimerAction(period=4.0, actions=[Node(
            package="ros_gz_bridge",
            executable="parameter_bridge",
            name="bridge_world",
            output="log",
            arguments=[
                "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock",
                "/model/ball/pose@geometry_msgs/msg/Pose[gz.msgs.Pose",
            ],
        )]),

        # arbitro: conta i gol e dopo ogni rete rimette tutto al centro
        TimerAction(period=6.0, actions=[Node(
            package="futbot",
            executable="referee.py",
            name="referee",
            output="screen",
            parameters=[{
                # orologio normale: vedi SIM_CLOCK_NODES in testa al file
                "use_sim_time": False,
                "ball_topic": "/model/ball/pose",
                "world_name": "football",
                "goal_line_x": 5.20,
                "goal_half_width": 0.78,
            }],
        )]),
    ]

    teams = TEAMS[:max(1, min(2, n_robots))]
    for team in teams:
        actions += _spawn_team(team, urdf_xacro, use_lidar, use_camera, cam)

    # RViz con la vista in prima persona, se richiesta
    if which_rviz in ("blue", "gold"):
        cfg = os.path.join(pkg, "rviz", f"fpv_{which_rviz}.rviz")
        actions.append(TimerAction(period=9.0, actions=[Node(
            package="rviz2",
            executable="rviz2",
            name="rviz2",
            output="log",
            arguments=["-d", cfg],
            parameters=[{"use_sim_time": True}],
        )]))

    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("robots", default_value="2",
                              description="Numero di robot: 1 o 2"),
        DeclareLaunchArgument("gui", default_value="true",
                              description="Mostra la finestra di Gazebo"),
        DeclareLaunchArgument("render_engine", default_value="ogre2",
                              description="Finestra di Gazebo: ogre2 (default) o ogre"),
        DeclareLaunchArgument("sensor_engine", default_value="ogre2",
                              description="Immagini della telecamera: ogre2 (default) o ogre. "
                                          "Con ogre la simulazione si blocca per secondi"),
        DeclareLaunchArgument("camera", default_value="true",
                              description="Telecamera negli occhi del robot"),
        DeclareLaunchArgument("cam_quality", default_value="med",
                              description="low 192x144 | med 320x240 | high 640x480"),
        DeclareLaunchArgument("lidar", default_value="false",
                              description="Lidar 2D: costa rendering in piu'"),
        DeclareLaunchArgument("rviz", default_value="none",
                              description="Apre RViz in prima persona: none | blue | gold"),
        OpaqueFunction(function=_setup),
    ])
