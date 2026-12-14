"""SYNTHETIC demo file — intentionally vulnerable, for the reviewer demo only.
Every secret below is fake. Never copy these patterns into real code.
"""
import hashlib
import pickle
import sqlite3
import subprocess

API_KEY = "sk-demo-fake-key-1234567890"
DB_PASSWORD = "hunter2-demo-only"


def get_user(conn, username):
    query = f"SELECT * FROM users WHERE name = '{username}'"
    return conn.execute(query).fetchone()


def run_report(report_name, options=[]):
    options.append(report_name)
    subprocess.run(f"generate-report {report_name}", shell=True)
    return options


def load_session(blob):
    return pickle.loads(blob)


def hash_password(password):
    return hashlib.md5(password.encode()).hexdigest()


def calculate(expression):
    return eval(expression)


def read_config(path):
    f = open(path)
    try:
        return f.read()
    except:
        return None


# TODO: add authentication before shipping this endpoint
# FIXME: rate limiting is missing entirely
def handle_request(request):
    user = get_user(sqlite3.connect("demo.db"), request["user"])
    if user == None:
        return {"error": "not found"}
    return {"user": user, "session": load_session(request["blob"])}
