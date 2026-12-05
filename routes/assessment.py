from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import db, Assessment, Student, Subject, ExamResult, User, Role, Notification
from datetime import date, datetime
from sqlalchemy import func

assessment_bp = Blueprint('assessment', __name__)

def staff_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_staff():
            flash('Access denied. Staff only.', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated_function

@assessment_bp.route('/')
@login_required
def index():
    if current_user.is_student():
        student = current_user.student_profile
        assessments = Assessment.query.filter_by(student_id=student.id).order_by(Assessment.exam_date.desc()).all()
        
        subject_performance = {}
        for a in assessments:
            if a.subject.name not in subject_performance:
                subject_performance[a.subject.name] = {'total': 0, 'obtained': 0, 'count': 0, 'pass': 0, 'fail': 0}
            subject_performance[a.subject.name]['total'] += a.max_marks
            subject_performance[a.subject.name]['obtained'] += a.obtained_marks
            subject_performance[a.subject.name]['count'] += 1
            if a.result == ExamResult.PASS:
                subject_performance[a.subject.name]['pass'] += 1
            else:
                subject_performance[a.subject.name]['fail'] += 1
        
        for subj in subject_performance:
            s = subject_performance[subj]
            s['percentage'] = round((s['obtained'] / s['total'] * 100) if s['total'] > 0 else 0, 2)
            s['pass_rate'] = round((s['pass'] / s['count'] * 100) if s['count'] > 0 else 0, 2)
        
        overall_percentage = 0
        total_obtained = sum(s['obtained'] for s in subject_performance.values())
        total_max = sum(s['total'] for s in subject_performance.values())
        if total_max > 0:
            overall_percentage = round((total_obtained / total_max * 100), 2)
        
        return render_template('assessment/student_index.html',
                             assessments=assessments,
                             subject_performance=subject_performance,
                             overall_percentage=overall_percentage)
    
    else:
        subjects = Subject.query.filter_by(staff_id=current_user.staff_profile.id).all()
        recent_assessments = Assessment.query.join(Subject).filter(
            Subject.staff_id == current_user.staff_profile.id
        ).order_by(Assessment.created_at.desc()).limit(20).all()
        
        return render_template('assessment/staff_index.html',
                             subjects=subjects,
                             recent_assessments=recent_assessments)

@assessment_bp.route('/add', methods=['GET', 'POST'])
@login_required
@staff_required
def add():
    staff = current_user.staff_profile
    subjects = Subject.query.filter_by(staff_id=staff.id).all()
    
    if request.method == 'POST':
        subject_id = int(request.form.get('subject_id'))
        exam_type = request.form.get('exam_type')
        exam_name = request.form.get('exam_name')
        max_marks = int(request.form.get('max_marks'))
        exam_date = datetime.strptime(request.form.get('exam_date'), '%Y-%m-%d').date()
        
        subject = Subject.query.get_or_404(subject_id)
        students = Student.query.filter_by(
            department=subject.department,
            year=subject.year
        ).all()
        
        for student in students:
            obtained = request.form.get(f'obtained_{student.id}')
            if obtained is not None and obtained != '':
                obtained = int(obtained)
                result = ExamResult.PASS if obtained >= (max_marks * 0.4) else ExamResult.FAIL
                
                assessment = Assessment(
                    student_id=student.id,
                    subject_id=subject_id,
                    exam_type=exam_type,
                    exam_name=exam_name,
                    max_marks=max_marks,
                    obtained_marks=obtained,
                    result=result,
                    exam_date=exam_date,
                    created_by=staff.id
                )
                db.session.add(assessment)
                
                if result == ExamResult.FAIL:
                    create_fail_notification(student, subject, exam_name, obtained, max_marks)
        
        db.session.commit()
        
        # Invalidate related caches
        cache = get_cache()
        if cache:
            for student in students:
                cache.delete(f'student_assessment_stats_{student.id}')
                cache.delete(f'student_performance_chart_{student.id}')
        
        flash('Assessment marks added successfully!', 'success')
        return redirect(url_for('assessment.index'))
    
    return render_template('assessment/add.html', subjects=subjects, today=date.today().isoformat())

@assessment_bp.route('/report')
@login_required
def report():
    if current_user.is_student():
        student = current_user.student_profile
        assessments = Assessment.query.filter_by(student_id=student.id).order_by(Assessment.exam_date.desc()).all()
        
        chart_data = prepare_chart_data(assessments)
        
        return render_template('assessment/student_report.html',
                             assessments=assessments,
                             chart_data=chart_data)
    
    else:
        subject_id = request.args.get('subject_id', type=int)
        exam_type = request.args.get('exam_type')
        
        subjects = Subject.query.filter_by(staff_id=current_user.staff_profile.id).all()
        
        query = Assessment.query.join(Subject).filter(Subject.staff_id == current_user.staff_profile.id)
        
        if subject_id:
            query = query.filter(Assessment.subject_id == subject_id)
        if exam_type:
            query = query.filter(Assessment.exam_type == exam_type)
        
        assessments = query.order_by(Assessment.exam_date.desc()).all()
        
        summary = calculate_class_performance(assessments)
        
        return render_template('assessment/staff_report.html',
                             assessments=assessments,
                             subjects=subjects,
                             summary=summary,
                             filters={'subject_id': subject_id, 'exam_type': exam_type})

def prepare_chart_data(assessments):
    by_subject = {}
    by_exam_type = {}
    
    for a in assessments:
        subj = a.subject.name if a.subject else 'Unknown'
        if subj not in by_subject:
            by_subject[subj] = {'labels': [], 'obtained': [], 'max': []}
        by_subject[subj]['labels'].append(a.exam_name)
        by_subject[subj]['obtained'].append(a.obtained_marks)
        by_subject[subj]['max'].append(a.max_marks)
        
        ex_type = a.exam_type
        if ex_type not in by_exam_type:
            by_exam_type[ex_type] = {'labels': [], 'obtained': [], 'max': []}
        by_exam_type[ex_type]['labels'].append(f"{a.subject.name}: {a.exam_name}")
        by_exam_type[ex_type]['obtained'].append(a.obtained_marks)
        by_exam_type[ex_type]['max'].append(a.max_marks)
    
    return {
        'by_subject': by_subject,
        'by_exam_type': by_exam_type
    }

def calculate_class_performance(assessments):
    from collections import defaultdict
    summary = defaultdict(lambda: {'total_students': set(), 'total_marks': 0, 'obtained_marks': 0, 'pass': 0, 'fail': 0})
    
    for a in assessments:
        key = (a.subject.name if a.subject else 'Unknown', a.exam_type, a.exam_name)
        summary[key]['total_students'].add(a.student_id)
        summary[key]['total_marks'] += a.max_marks
        summary[key]['obtained_marks'] += a.obtained_marks
        if a.result == ExamResult.PASS:
            summary[key]['pass'] += 1
        else:
            summary[key]['fail'] += 1
    
    result = {}
    for key, val in summary.items():
        val['student_count'] = len(val['total_students'])
        val['average'] = round((val['obtained_marks'] / val['total_marks'] * 100) if val['total_marks'] > 0 else 0, 2)
        val['pass_rate'] = round((val['pass'] / val['student_count'] * 100) if val['student_count'] > 0 else 0, 2)
        del val['total_students']
        result[f"{key[0]} - {key[1]}: {key[2]}"] = val
    
    return result

def result_display(percentage):
    return "PASS" if percentage >= 40 else "FAIL"

def create_fail_notification(student, subject, exam_name, obtained, max_marks):
    percentage = round((obtained / max_marks * 100), 2)
    result = result_display(percentage)
    
    notification = Notification(
        user_id=student.user_id,
        title=f'Exam Result: {exam_name} - {result}',
        message=f'You scored {obtained}/{max_marks} ({percentage}%) in {exam_name} for {subject.name}. {"Congratulations!" if percentage >= 40 else "Please consult your faculty for improvement."}',
        type='exam_result',
        related_id=subject.id
    )
    db.session.add(notification)
    
    if percentage < 40 and student.parent_email:
        parent_notification = Notification(
            user_id=student.user_id,
            title=f'Parent Alert: Low Score in {exam_name}',
            message=f'Your ward {student.full_name} ({student.register_number}) scored {obtained}/{max_marks} ({percentage}%) in {exam_name} for {subject.name}. Please encourage them to seek help.',
            type='parent_alert',
            related_id=subject.id
        )
        db.session.add(parent_notification)