import os
from jinja2 import Environment, FileSystemLoader

env = Environment(loader=FileSystemLoader('templates'))

for filename in os.listdir('templates'):
    if filename.endswith('.html'):
        try:
            env.get_template(filename)
        except Exception as e:
            print(f"Error in {filename}: {e}")
