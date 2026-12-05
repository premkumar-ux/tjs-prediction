from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_login import login_required, current_user
from models import db, Assignment, AssignmentSubmission, Subject, Student, AssignmentStatus, User, Role, Notification
from datetime import date, datetime
from sqlalchemy import func
import os

assignments_bp = Blueprint('assignments', __name__)

def staff_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_staff():
            flash('Access denied. Staff only.', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated_function

@assignments_bp.route('/')
@login_required
def index():
    if current_user.is_student():
        student = current_user.student_profile
        
        assignments = Assignment.query.join(Subject).filter(
            Subject.department_id == student.department_id,
            Subject.year == student.year,
            Subject.semester == student.semester,
            Assignment.is_active == True
        ).order_by(Assignment.due_date.asc()).all()
        
        submissions = {s.assignment_id: s for s in AssignmentSubmission.query.filter_by(student_id=student.id).all()}
        
        pending = []
        submitted = []
        overdue = []
        
        for a in assignments:
            submission = submissions.get(a.id)
            if submission:
                if submission.status == AssignmentStatus.GRADED:
                    submitted.append((a, submission))
                elif submission.status in [AssignmentStatus.SUBMITTED, AssignmentStatus.LATE]:
                    submitted.append((a, submission))
                else:
                    pending.append((a, submission))
            else:
                if a.is_overdue():
                    overdue.append((a, None))
                else:
                    pending.append((a, None))
        
        return render_template('assignments/student_index.html',
                             pending=pending,
                             submitted=submitted,
                             overdue=overdue)
    
    else:
        subjects = Subject.query.filter_by(staff_id=current_user.staff_profile.id, is_active=True).all()
        
        my_assignments = Assignment.query.filter_by(created_by=current_user.staff_profile.id).order_by(Assignment.created_at.desc()).limit(20).all()
        
        return render_template('assignments/staff_index.html',
                             subjects=subjects,
                             my_assignments=my_assignments)

@assignments_bp.route('/create', methods=['GET', 'POST'])
@login_required
@staff_required
def create():
    subjects = Subject.query.filter_by(staff_id=current_user.staff_profile.id, is_active=True).all()
    
    if request.method == 'POST':
        subject_id = int(request.form.get('subject_id'))
        title = request.form.get('title')
        description = request.form.get('description')
        assignment_type = request.form.get('assignment_type', 'homework')
        max_marks = int(request.form.get('max_marks', 100))
        weightage = float(request.form.get('weightage', 1.0))
        assigned_date = datetime.strptime(request.form.get('assigned_date'), '%Y-%m-%d').date()
        due_date = datetime.strptime(request.form.get('due_date'), '%Y-%m-%d').date()
        allowed_file_types = request.form.get('allowed_file_types', 'pdf,doc,docx,txt,zip')
        max_file_size_mb = int(request.form.get('max_file_size_mb', 10))
        
        if not title or not due_date:
            flash('Title and due date are required.', 'danger')
            return render_template('assignments/create.html', subjects=subjects, today=date.today().isoformat())
        
        assignment = Assignment(
            subject_id=subject_id,
            title=title,
            description=description,
            assignment_type=assignment_type,
            max_marks=max_marks,
            weightage=weightage,
            assigned_date=assigned_date,
            due_date=due_date,
            allowed_file_types=allowed_file_types,
            max_file_size_mb=max_file_size_mb,
            created_by=current_user.staff_profile.id
        )
        db.session.add(assignment)
        db.session.commit()
        
        notify_students_new_assignment(assignment)
        
        flash('Assignment created successfully!', 'success')
        return redirect(url_for('assignments.index'))
    
    return render_template('assignments/create.html', subjects=subjects, today=date.today().isoformat())

@assignments_bp.route('/<int:assignment_id>')
@login_required
def view(assignment_id):
    assignment = Assignment.query.get_or_404(assignment_id)
    
    if current_user.is_student():
        student = current_user.student_profile
        submission = AssignmentSubmission.query.filter_by(
            assignment_id=assignment_id, student_id=student.id
        ).first()
        
        return render_template('assignments/student_view.html',
                             assignment=assignment,
                             submission=submission)
    
    else:
        submissions = AssignmentSubmission.query.filter_by(assignment_id=assignment_id)\
            .join(Student).join(User).order_by(AssignmentSubmission.submitted_at.desc()).all()
        
        stats = {
            'total_students': Student.query.filter_by(
                department_id=assignment.subject.department_id,
                year=assignment.subject.year,
                semester=assignment.subject.semester
            ).count(),
            'submitted': len([s for s in submissions if s.status in [AssignmentStatus.SUBMITTED, AssignmentStatus.LATE, AssignmentStatus.GRADED]]),
            'graded': len([s for s in submissions if s.status == AssignmentStatus.GRADED]),
            'pending': 0
        }
        stats['pending'] = stats['total_students'] - stats['submitted']
        
        return render_template('assignments/staff_view.html',
                             assignment=assignment,
                             submissions=submissions,
                             stats=stats)

@assignments_bp.route('/<int:assignment_id>/submit', methods=['GET', 'POST'])
@login_required
def submit(assignment_id):
    if not current_user.is_student():
        flash('Only students can submit assignments.', 'danger')
        return redirect(url_for('assignments.index'))
    
    assignment = Assignment.query.get_or_404(assignment_id)
    student = current_user.student_profile
    
    existing = AssignmentSubmission.query.filter_by(
        assignment_id=assignment_id, student_id=student.id
    ).first()
    
    if existing and existing.status in [AssignmentStatus.SUBMITTED, AssignmentStatus.GRADED]:
        flash('You have already submitted this assignment.', 'warning')
        return redirect(url_for('assignments.view', assignment_id=assignment_id))
    
    if request.method == 'POST':
        content = request.form.get('content')
        file = request.files.get('file')
        
        if not content and not file:
            flash('Please provide content or upload a file.', 'danger')
            return render_template('assignments/submit.html', assignment=assignment, existing=existing)
        
        is_late = assignment.is_overdue()
        
        if existing:
            submission = existing
            submission.content = content
            submission.submitted_at = datetime.utcnow()
            submission.is_late = is_late
            submission.status = AssignmentStatus.LATE if is_late else AssignmentStatus.SUBMITTED
        else:
            submission = AssignmentSubmission(
                assignment_id=assignment_id,
                student_id=student.id,
                student_user_id=current_user.id,
                content=content,
                is_late=is_late,
                status=AssignmentStatus.LATE if is_late else AssignmentStatus.SUBMITTED
            )
            db.session.add(submission)
        
        if file and file.filename:
            filename = f"assignment_{assignment_id}_student_{student.id}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{file.filename}"
            upload_folder = 'uploads/assignments'
            os.makedirs(upload_folder, exist_ok=True)
            filepath = os.path.join(upload_folder, filename)
            file.save(filepath)
            
            submission.file_path = filepath
            submission.file_name = file.filename
            submission.file_size = os.path.getsize(filepath)
        
        db.session.commit()
        
        notify_staff_submission(assignment, submission)
        
        flash('Assignment submitted successfully!', 'success')
        return redirect(url_for('assignments.view', assignment_id=assignment_id))
    
    return render_template('assignments/submit.html', assignment=assignment, existing=existing)

@assignments_bp.route('/submission/<int:submission_id>/grade', methods=['POST'])
@login_required
@staff_required
def grade(submission_id):
    submission = AssignmentSubmission.query.get_or_404(submission_id)
    
    if submission.assignment.created_by != current_user.staff_profile.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('assignments.index'))
    
    obtained_marks = request.form.get('obtained_marks')
    feedback = request.form.get('feedback')
    
    if obtained_marks:
        submission.obtained_marks = float(obtained_marks)
    submission.feedback = feedback
    submission.status = AssignmentStatus.GRADED
    submission.graded_by = current_user.staff_profile.id
    submission.graded_at = datetime.utcnow()
    
    db.session.commit()
    
    notify_student_graded(submission)
    
    flash('Assignment graded successfully!', 'success')
    return redirect(url_for('assignments.view', assignment_id=submission.assignment_id))

def notify_students_new_assignment(assignment):
    students = Student.query.filter_by(
        department_id=assignment.subject.department_id,
        year=assignment.subject.year,
        semester=assignment.subject.semester
    ).all()
    
    for student in students:
        notification = Notification(
            user_id=student.user_id,
            title=f'New Assignment: {assignment.title}',
            message=f'A new {assignment.assignment_type} has been assigned for {assignment.subject.name}. Due date: {assignment.due_date.strftime("%B %d, %Y")}. Max marks: {assignment.max_marks}.',
            type='new_assignment',
            related_id=assignment.id
        )
        db.session.add(notification)
    
    db.session.commit()

def notify_staff_submission(assignment, submission):
    notification = Notification(
        user_id=assignment.subject.staff.user_id,
        title=f'Assignment Submitted: {assignment.title}',
        message=f'{submission.student.user.full_name} ({submission.student.register_number}) submitted "{assignment.title}". {"Late submission" if submission.is_late else "On time"}.',
        type='assignment_submitted',
        related_id=submission.id
    )
    db.session.add(notification)
    db.session.commit()

def notify_student_graded(submission):
    notification = Notification(
        user_id=submission.student_user_id,
        title=f'Assignment Graded: {submission.assignment.title}',
        message=f'Your assignment "{submission.assignment.title}" has been graded. Score: {submission.obtained_marks}/{submission.assignment.max_marks} ({round(submission.obtained_marks/submission.assignment.max_marks*100, 1) if submission.assignment.max_marks > 0 else 0}%). Feedback: {submission.feedback or "None"}',
        type='assignment_graded',
        related_id=submission.id
    )
    db.session.add(notification)
    db.session.commit()

@assignments_bp.route('/submission/<int:submission_id>/download')
@login_required
def download_submission(submission_id):
    submission = AssignmentSubmission.query.get_or_404(submission_id)
    
    if current_user.is_student() and submission.student_user_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('assignments.index'))
    
    if current_user.is_staff() and submission.assignment.created_by != current_user.staff_profile.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('assignments.index'))
    
    if not submission.file_path or not os.path.exists(submission.file_path):
        flash('File not found.', 'danger')
        return redirect(url_for('assignments.view', assignment_id=submission.assignment_id))
    
    return send_file(submission.file_path, as_attachment=True, download_name=submission.file_name)