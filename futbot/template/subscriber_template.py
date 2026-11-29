#!/usr/bin/env python3
"""
Modello di nodo SUBSCRIBER in Python (ROS 2 Humble)
==============================================================
Ascolta un topic e stampa ogni messaggio che riceve.
Copialo e cambia quello che ti serve: nome del nodo, nome del
topic, tipo di messaggio e cosa fare quando arriva.

Per usarlo in un pacchetto Python (ament_python):

  1. copia il file nella cartella interna del pacchetto, quella
     che contiene __init__.py:
         ~/exchange/ros2_ws/src/NOME_PACCHETTO/NOME_PACCHETTO/

  2. in setup.py, dentro entry_points, aggiungi una riga alla
     lista 'console_scripts':
         'subscriber = NOME_PACCHETTO.subscriber_template:main',

  3. in package.xml aggiungi una riga per ogni pacchetto che
     importi, per esempio:
         <depend>rclpy</depend>
         <depend>std_msgs</depend>

  4. compila e fai il source:
         cd ~/exchange/ros2_ws
         colcon build
         source install/setup.bash

  5. avvialo:
         ros2 run NOME_PACCHETTO subscriber

Con il publisher di prova acceso in un altro terminale, qui
compaiono i suoi messaggi.
==============================================================
"""

import rclpy
from rclpy.node import Node

# Il tipo di messaggio: deve essere lo stesso di chi pubblica sul topic.
# Per usarne un altro cambia questa riga:
#   from PACCHETTO.msg import TIPO
from std_msgs.msg import String


class MioSubscriber(Node):

    def __init__(self):
        # il nome del nodo, come compare in "ros2 node list"
        super().__init__("mio_subscriber")

        # la subscription: tipo di messaggio, nome del topic, funzione
        # da chiamare a ogni messaggio, lunghezza della coda in entrata
        self.subscription = self.create_subscription(
            String, "topic_prova", self.ricevuto, 10)

    def ricevuto(self, msg):
        # chiamata automaticamente ogni volta che arriva un messaggio
        self.get_logger().info(f"ricevuto: {msg.data}")


def main(args=None):
    rclpy.init(args=args)
    nodo = MioSubscriber()
    try:
        # spin tiene vivo il nodo e consegna i messaggi a self.ricevuto
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
