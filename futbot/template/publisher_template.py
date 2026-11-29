#!/usr/bin/env python3
"""
Modello di nodo PUBLISHER in Python (ROS 2 Humble)
==============================================================
Pubblica un messaggio a intervalli regolari su un topic.
Copialo e cambia quello che ti serve: nome del nodo, nome del
topic, tipo di messaggio e contenuto.

Per usarlo in un pacchetto Python (ament_python):

  1. copia il file nella cartella interna del pacchetto, quella
     che contiene __init__.py:
         ~/exchange/ros2_ws/src/NOME_PACCHETTO/NOME_PACCHETTO/

  2. in setup.py, dentro entry_points, aggiungi una riga alla
     lista 'console_scripts':
         'publisher = NOME_PACCHETTO.publisher_template:main',

  3. in package.xml aggiungi una riga per ogni pacchetto che
     importi, per esempio:
         <depend>rclpy</depend>
         <depend>std_msgs</depend>

  4. compila e fai il source:
         cd ~/exchange/ros2_ws
         colcon build
         source install/setup.bash

  5. avvialo:
         ros2 run NOME_PACCHETTO publisher
==============================================================
"""

import rclpy
from rclpy.node import Node

# Il tipo di messaggio. Per usarne un altro cambia questa riga:
#   from PACCHETTO.msg import TIPO
from std_msgs.msg import String


class MioPublisher(Node):

    def __init__(self):
        # il nome del nodo, come compare in "ros2 node list"
        super().__init__("mio_publisher")

        # il publisher: tipo di messaggio, nome del topic, lunghezza
        # della coda dei messaggi in uscita
        self.publisher = self.create_publisher(String, "topic_prova", 10)

        # il timer chiama self.pubblica ogni 0.5 secondi
        self.timer = self.create_timer(0.5, self.pubblica)
        self.contatore = 0

    def pubblica(self):
        # si crea il messaggio, si riempiono i suoi campi, si pubblica
        msg = String()
        msg.data = f"messaggio numero {self.contatore}"
        self.publisher.publish(msg)

        self.get_logger().info(f"pubblicato: {msg.data}")
        self.contatore += 1


def main(args=None):
    rclpy.init(args=args)
    nodo = MioPublisher()
    try:
        # spin tiene vivo il nodo e fa scattare il timer
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
