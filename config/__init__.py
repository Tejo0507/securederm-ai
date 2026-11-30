# Config package
from config.env_file import load_project_env

# Before any module reads os.getenv: importing anything under config applies .env.
load_project_env()
