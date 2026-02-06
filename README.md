# Neobotix MP-400 Multi-Robot Simulation with Conflict Resolution

This repository contains a comprehensive simulation environment for the Neobotix MP-400 robot, designed for multi-robot scenarios with advanced replanning and conflict resolution capabilities.

## Overview

We have developed and implemented a robust system for the Neobotix MP-400 that enables multiple robots to operate simultaneously within a shared workspace. The core focus of this project is to address and resolve conflicts that arise in multi-agent environments through intelligent replanning.

## Key Features

### 🤖 Neobotix MP-400 Development
- **Advanced Implementation**: We have further developed the Neobotix MP-400 robot model to support dynamic multi-robot interactions.
- **Replanning Capability**: The robots are equipped with logic to detect potential collisions or deadlocks and autonomously replan their paths to avoid them.

### 🌐 Multi-Robot Planners
- **Global Planners**: The system utilizes global planners to orchestrate the movement of all robots, ensuring efficient pathfinding across the map.
- **Conflict Resolution**: A key feature of our implementation is the ability to resolve conflicts between multiple robots in real-time.

### 🗺️ Custom Worlds and Maps
- **Diverse Environments**: We have created and included different worlds and maps to test the robots' capabilities in various scenarios.
- See the `simulation(specify world).txt` and `navigation(specify maps) .txt` files for details on how to use these custom environments.

## Getting Started

Please refer to the workspaces included in this repository:
- `neo_multi_ws`
- `neobotix_workspace`

Follow the instructions in the provided text files to launch the simulation and navigation stacks.
