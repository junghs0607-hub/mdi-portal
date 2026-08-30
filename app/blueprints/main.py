"""Main page blueprint: basic UI shell.

STEP 1 renders the dashboard. STEP 3 adds the projects page, which is a JS SPA
backed by the authenticated ``/api/projects`` endpoints.
"""
from flask import Blueprint, render_template

main_bp = Blueprint("main", __name__)


@main_bp.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@main_bp.route("/projects", methods=["GET"])
def projects():
    return render_template("projects.html")


@main_bp.route("/login", methods=["GET"])
def login():
    return render_template("login.html")


@main_bp.route("/register", methods=["GET"])
def register():
    return render_template("register.html")


@main_bp.route("/settings", methods=["GET"])
def settings():
    return render_template("settings.html")


@main_bp.route("/admin", methods=["GET"])
def admin():
    """Step 11 admin dashboard page (client-side guards for non-admins)."""
    return render_template("admin.html")
