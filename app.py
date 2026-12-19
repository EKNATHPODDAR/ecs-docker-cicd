from flask import Flask, jsonify, request

app = Flask(__name__)
tasks = []

@app.route("/health")
def health():
    return jsonify(status="ok"), 200

@app.route("/")
def home():
    return jsonify(message="Task Manager API deployed via GitHub Actions CI/CD")

@app.route("/tasks", methods=["GET"])
def get_tasks():
    return jsonify(tasks)

@app.route("/tasks", methods=["POST"])
def add_task():
    task = {"id": len(tasks) + 1, "title": request.json.get("title", "")}
    tasks.append(task)
    return jsonify(task), 201