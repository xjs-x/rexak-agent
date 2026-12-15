"""Replace the hosted launcher process with the existing configured Pi Worker."""

import os

from scripts.start_ultra_worker import worker_process

from agent_workbench.config.settings import get_settings

if __name__ == "__main__":
    command, environment = worker_process(get_settings())
    os.execvpe(command[0], command, environment)
