#!/usr/bin/env python3
"""
referee.py
==============================================================
L'arbitro. Ascolta la posizione della palla, conta i gol e dopo
ogni rete rimette palla e robot al centro.

  TOPIC    pubblica  /score         (stringa leggibile)
           ascolta   /model/ball/pose

La ripartenza agisce su Gazebo tramite il suo comando nativo
/world/<mondo>/control, invocato con la riga di comando gz.
==============================================================
"""

import subprocess

import rclpy
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.duration import Duration
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node

from geometry_msgs.msg import Pose
from std_msgs.msg import String


class Referee(Node):

    def __init__(self):
        super().__init__("referee")

        self.declare_parameter("ball_topic", "/model/ball/pose")
        self.declare_parameter("world_name", "football")
        self.declare_parameter("goal_line_x", 5.20)
        self.declare_parameter("goal_half_width", 0.78)
        self.declare_parameter("auto_kickoff", True)
        self.declare_parameter("kickoff_delay", 2.5)

        self.ball_topic = self.get_parameter("ball_topic").value
        self.world = self.get_parameter("world_name").value
        self.line_x = float(self.get_parameter("goal_line_x").value)
        self.half_w = float(self.get_parameter("goal_half_width").value)
        self.auto = bool(self.get_parameter("auto_kickoff").value)
        self.delay = float(self.get_parameter("kickoff_delay").value)

        self.score = {"blue": 0, "gold": 0}
        self._locked = False          # evita di contare lo stesso gol due volte
        self._kickoff_at = None       # istante in cui far ripartire l'azione

        cb = ReentrantCallbackGroup()

        self.score_pub = self.create_publisher(String, "/score", 10)
        self.create_subscription(Pose, self.ball_topic, self._on_ball, 10,
                                 callback_group=cb)

        self.create_timer(5.0, self._announce, callback_group=cb)
        # un solo timer per la ripartenza automatica: creare e distruggere
        # timer dentro una callback e' fragile, meglio un controllo periodico
        self.create_timer(0.25, self._tick_kickoff, callback_group=cb)

        self.get_logger().info(
            f"arbitro in campo. mondo '{self.world}', "
            f"linea di porta a x = +-{self.line_x:.2f}")

    # =====================================================================
    def _text(self):
        return f"BLUE {self.score['blue']} - {self.score['gold']} GOLD"

    def _announce(self):
        self.score_pub.publish(String(data=self._text()))

    # =====================================================================
    # rilevamento del gol
    # =====================================================================
    def _on_ball(self, msg: Pose):
        x = msg.position.x
        y = msg.position.y

        in_mouth = abs(y) < self.half_w

        if self._locked:
            # sblocca quando la palla e' tornata nel campo
            if abs(x) < self.line_x - 0.5:
                self._locked = False
            return

        if not in_mouth or abs(x) < self.line_x:
            return

        # gol: la porta a x negativo e' difesa da blue, quindi segna gold
        scorer = "gold" if x < 0 else "blue"
        self.score[scorer] += 1
        self._locked = True

        self.get_logger().info(f"GOL di {scorer.upper()}!  {self._text()}")
        self.score_pub.publish(String(data=f"GOL {scorer.upper()} - {self._text()}"))

        if self.auto and self._kickoff_at is None:
            self._kickoff_at = self.get_clock().now() + Duration(seconds=self.delay)

    def _tick_kickoff(self):
        if self._kickoff_at is None:
            return
        if self.get_clock().now() < self._kickoff_at:
            return
        self._kickoff_at = None
        ok, detail = self._gz_reset()
        self._locked = False
        if ok:
            self.get_logger().info("si riparte dal centro")
        else:
            self.get_logger().warn(f"ripartenza non riuscita: {detail}")

    # =====================================================================
    # ripartenza tramite il comando nativo di Gazebo
    # =====================================================================
    def _gz_reset(self):
        cmd = [
            "gz", "service",
            "-s", f"/world/{self.world}/control",
            "--reqtype", "gz.msgs.WorldControl",
            "--reptype", "gz.msgs.Boolean",
            "--timeout", "3000",
            "--req", "reset: {all: true}",
        ]
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        except FileNotFoundError:
            return False, "comando 'gz' non trovato nel PATH"
        except subprocess.TimeoutExpired:
            return False, "Gazebo non ha risposto"
        if out.returncode != 0:
            return False, (out.stderr or out.stdout or "errore sconosciuto").strip()
        return True, (out.stdout or "").strip()


def main():
    rclpy.init()
    node = Referee()
    executor = MultiThreadedExecutor(num_threads=3)
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
