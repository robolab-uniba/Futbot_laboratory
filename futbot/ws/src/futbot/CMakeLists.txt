cmake_minimum_required(VERSION 3.8)
project(futbot)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)

# ---------------------------------------------------------------------------
# Risorse: modello del robot, mondo, launch
# ---------------------------------------------------------------------------
install(DIRECTORY
  urdf
  worlds
  launch
  rviz
  DESTINATION share/${PROJECT_NAME}
)

# ---------------------------------------------------------------------------
# Nodi Python
# ---------------------------------------------------------------------------
install(PROGRAMS
  scripts/referee.py
  scripts/stall_monitor.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
