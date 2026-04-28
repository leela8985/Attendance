"""
Student routes – self-enroll in courses, view own attendance per course with date filter.
"""

from flask import (
    Blueprint, session, redirect, url_for,
    render_template, flash, request, jsonify,
)
from db import (
    get_courses_for_student, get_course, list_all_courses,
    calculate_attendance_percentage, get_attendance_for_student_course,
    enroll_student,
)
from flask import current_app

student_bp = Blueprint("student", __name__)


def require_student(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") != "student":
            flash("Access denied.", "error")
            return redirect(url_for("auth.login_page"))
        return f(*args, **kwargs)
    return decorated


# ─── Dashboard ───────────────────────────────────────────────────────────────

@student_bp.route("/dashboard")
@require_student
def dashboard():
    student_id  = session["user_id"]
    threshold   = current_app.config["ATTENDANCE_THRESHOLD"]
    enrollments = get_courses_for_student(student_id)

    # IDs already enrolled in
    enrolled_ids = {enr["course_id"] for enr in enrollments}

    # Enrolled courses with stats
    course_data = []
    for enr in enrollments:
        course = get_course(enr["course_id"])
        if not course:
            continue
        pct = calculate_attendance_percentage(student_id, enr["course_id"])
        course_data.append({
            "course_id":       course["course_id"],
            "course_name":     course["course_name"],
            "course_code":     course["course_code"],
            "percentage":      pct,
            "below_threshold": pct < threshold,
        })

    # Available courses not yet enrolled in
    all_courses     = list_all_courses()
    available       = [c for c in all_courses if c["course_id"] not in enrolled_ids]

    return render_template(
        "student_dashboard.html",
        courses=course_data,
        available=available,
        threshold=threshold,
        full_name=session["full_name"],
    )


# ─── Self-Enroll ──────────────────────────────────────────────────────────────

@student_bp.route("/enroll/<course_id>", methods=["POST"])
@require_student
def enroll(course_id):
    student_id  = session["user_id"]
    enrollments = get_courses_for_student(student_id)
    enrolled_ids = {enr["course_id"] for enr in enrollments}

    if course_id in enrolled_ids:
        flash("You are already enrolled in this course.", "error")
        return redirect(url_for("student.dashboard"))

    course = get_course(course_id)
    if not course:
        flash("Course not found.", "error")
        return redirect(url_for("student.dashboard"))

    try:
        enroll_student(course_id=course_id, student_id=student_id)
        flash(f"Successfully enrolled in '{course['course_name']}'! ✅", "success")
    except Exception as e:
        flash(f"Enrollment failed: {str(e)}", "error")

    return redirect(url_for("student.dashboard"))


# ─── View Attendance (with date filter) ──────────────────────────────────────

@student_bp.route("/attendance/<course_id>")
@require_student
def view_attendance(course_id):
    student_id  = session["user_id"]
    course      = get_course(course_id)
    threshold   = current_app.config["ATTENDANCE_THRESHOLD"]
    date_filter = request.args.get("date", "")   # optional ?date=YYYY-MM-DD

    records = get_attendance_for_student_course(student_id, course_id)
    records.sort(key=lambda r: r.get("date", ""), reverse=True)

    # Apply date filter if provided
    if date_filter:
        filtered = [r for r in records if r.get("date", "") == date_filter]
    else:
        filtered = records

    pct = calculate_attendance_percentage(student_id, course_id)

    # Unique dates for the filter dropdown
    all_dates = sorted({r.get("date", "") for r in records}, reverse=True)

    return render_template(
        "student_attendance.html",
        course=course,
        records=filtered,
        all_records=records,
        all_dates=all_dates,
        date_filter=date_filter,
        percentage=pct,
        threshold=threshold,
        full_name=session["full_name"],
    )
