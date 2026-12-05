from flask import Blueprint, render_template, request, redirect, url_for
from flask_login import login_required, current_user
from flask_caching import Cache
from models import db, Student, Attendance, Assessment, Subject, Notification, Complaint, AttendanceStatus, ExamResult
from datetime import date, datetime, timedelta
from sqlalchemy import func

dashboard_bp = Blueprint('dashboard', __name__)

# Cache instance will be initialized in app factory
cache = None

def get_cache():
    global cache
    if cache is None:
        from flask import current_app
        cache = current_app.extensions.get('cache')
    return cache

@dashboard_bp.route('/')
@login_required
def index():
    if current_user.is_student():
        return student_dashboard()
    else:
        return staff_dashboard()

def student_dashboard():
    student = current_user.student_profile
    
    today = date.today()
    week_ago = today - timedelta(days=7)
    
    attendance_stats = get_student_attendance_stats(student.id)
    recent_attendance = Attendance.query.filter_by(student_id=student.id)\
        .filter(Attendance.date >= week_ago)\
        .order_by(Attendance.date.desc())\
        .limit(10).all()
    
    assessment_stats = get_student_assessment_stats(student.id)
    recent_assessments = Assessment.query.filter_by(student_id=student.id)\
        .order_by(Assessment.exam_date.desc())\
        .limit(5).all()
    
    unread_notifications = Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).count()
    recent_notifications = Notification.query.filter_by(user_id=current_user.id)\
        .order_by(Notification.created_at.desc())\
        .limit(5).all()
    
    pending_complaints = Complaint.query.filter_by(
        user_id=current_user.id, 
        status__in=['pending', 'in_progress']
    ).count()
    
    attendance_chart = prepare_attendance_chart(student.id)
    performance_chart = prepare_performance_chart(student.id)
    
    return render_template('dashboard/student.html',
                         student=student,
                         attendance_stats=attendance_stats,
                         recent_attendance=recent_attendance,
                         assessment_stats=assessment_stats,
                         recent_assessments=recent_assessments,
                         unread_notifications=unread_notifications,
                         recent_notifications=recent_notifications,
                         pending_complaints=pending_complaints,
                         attendance_chart=attendance_chart,
                         performance_chart=performance_chart)

def staff_dashboard():
    staff = current_user.staff_profile
    subjects = Subject.query.filter_by(staff_id=staff.id).all()
    
    today = date.today()
    week_ago = today - timedelta(days=7)
    
    total_students = 0
    for subject in subjects:
        total_students += Student.query.filter_by(
            department=subject.department,
            year=subject.year
        ).count()
    
    recent_attendance = Attendance.query.join(Subject).filter(
        Subject.staff_id == staff.id,
        Attendance.date >= week_ago
    ).order_by(Attendance.date.desc()).limit(10).all()
    
    attendance_today = Attendance.query.join(Subject).filter(
        Subject.staff_id == staff.id,
        Attendance.date == today
    ).count()
    
    present_today = Attendance.query.join(Subject).filter(
        Subject.staff_id == staff.id,
        Attendance.date == today,
        Attendance.status == AttendanceStatus.PRESENT
    ).count()
    
    recent_assessments = Assessment.query.join(Subject).filter(
        Subject.staff_id == staff.id
    ).order_by(Assessment.created_at.desc()).limit(5).all()
    
    pending_complaints = Complaint.query.filter(
        (Complaint.assigned_to == staff.id) | (Complaint.assigned_to == None),
        Complaint.status.in_([ComplaintStatus.PENDING, ComplaintStatus.IN_PROGRESS])
    ).count()
    
    unread_notifications = Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).count()
    
    class_attendance = get_class_attendance_summary(subjects)
    
    return render_template('dashboard/staff.html',
                         staff=staff,
                         subjects=subjects,
                         total_students=total_students,
                         recent_attendance=recent_attendance,
                         attendance_today=attendance_today,
                         present_today=present_today,
                         recent_assessments=recent_assessments,
                         pending_complaints=pending_complaints,
                         unread_notifications=unread_notifications,
                         class_attendance=class_attendance)

def get_student_attendance_stats(student_id):
    cache = get_cache()
    if cache:
        stats = cache.get(f'student_attendance_stats_{student_id}')
        if stats:
            return stats
    
    total = Attendance.query.filter_by(student_id=student_id).count()
    present = Attendance.query.filter_by(student_id=student_id, status=AttendanceStatus.PRESENT).count()
    absent = Attendance.query.filter_by(student_id=student_id, status=AttendanceStatus.ABSENT).count()
    late = Attendance.query.filter_by(student_id=student_id, status=AttendanceStatus.LATE).count()
    
    stats = {
        'total': total,
        'present': present,
        'absent': absent,
        'late': late,
        'percentage': round((present / total * 100) if total > 0 else 0, 2)
    }
    
    if cache:
        cache.set(f'student_attendance_stats_{student_id}', stats, timeout=300)
    
    return stats

def get_student_assessment_stats(student_id):
    cache = get_cache()
    if cache:
        stats = cache.get(f'student_assessment_stats_{student_id}')
        if stats:
            return stats
    
    assessments = Assessment.query.filter_by(student_id=student_id).all()
    
    if not assessments:
        return {'total': 0, 'passed': 0, 'failed': 0, 'avg_percentage': 0}
    
    total = len(assessments)
    passed = sum(1 for a in assessments if a.result == ExamResult.PASS)
    failed = total - passed
    total_obtained = sum(a.obtained_marks for a in assessments)
    total_max = sum(a.max_marks for a in assessments)
    
    stats = {
        'total': total,
        'passed': passed,
        'failed': failed,
        'avg_percentage': round((total_obtained / total_max * 100) if total_max > 0 else 0, 2)
    }
    
    if cache:
        cache.set(f'student_assessment_stats_{student_id}', stats, timeout=300)
    
    return stats

def prepare_attendance_chart(student_id):
    cache = get_cache()
    if cache:
        chart = cache.get(f'student_attendance_chart_{student_id}')
        if chart:
            return chart
    
    last_30_days = date.today() - timedelta(days=30)
    
    daily_stats = db.session.query(
        Attendance.date,
        func.sum(func.case((Attendance.status == AttendanceStatus.PRESENT, 1), else_=0)).label('present'),
        func.sum(func.case((Attendance.status == AttendanceStatus.ABSENT, 1), else_=0)).label('absent'),
        func.sum(func.case((Attendance.status == AttendanceStatus.LATE, 1), else_=0)).label('late')
    ).filter(
        Attendance.student_id == student_id,
        Attendance.date >= last_30_days
    ).group_by(Attendance.date).order_by(Attendance.date).all()
    
    labels = []
    present_data = []
    absent_data = []
    late_data = []
    
    for stat in daily_stats:
        labels.append(stat.date.strftime('%b %d'))
        present_data.append(stat.present or 0)
        absent_data.append(stat.absent or 0)
        late_data.append(stat.late or 0)
    
    chart = {
        'labels': labels,
        'datasets': [
            {'label': 'Present', 'data': present_data, 'backgroundColor': '#28a745'},
            {'label': 'Absent', 'data': absent_data, 'backgroundColor': '#dc3545'},
            {'label': 'Late', 'data': late_data, 'backgroundColor': '#ffc107'}
        ]
    }
    
    if cache:
        cache.set(f'student_attendance_chart_{student_id}', chart, timeout=300)
    
    return chart

def prepare_performance_chart(student_id):
    cache = get_cache()
    if cache:
        chart = cache.get(f'student_performance_chart_{student_id}')
        if chart:
            return chart
    
    assessments = Assessment.query.filter_by(student_id=student_id)\
        .order_by(Assessment.exam_date).all()
    
    by_subject = {}
    for a in assessments:
        subj = a.subject.name if a.subject else 'Unknown'
        if subj not in by_subject:
            by_subject[subj] = {'labels': [], 'data': []}
        by_subject[subj]['labels'].append(a.exam_name)
        by_subject[subj]['data'].append(round((a.obtained_marks / a.max_marks * 100), 2))
    
    datasets = []
    colors = ['#1e3a5f', '#2d5a8a', '#c8a642', '#28a745', '#17a2b8', '#ffc107']
    for i, (subj, data) in enumerate(by_subject.items()):
        datasets.append({
            'label': subj,
            'data': data['data'],
            'borderColor': colors[i % len(colors)],
            'backgroundColor': colors[i % len(colors)] + '33',
            'fill': False
        })
    
    all_labels = []
    for data in by_subject.values():
        all_labels.extend(data['labels'])
    
    chart = {
        'labels': list(dict.fromkeys(all_labels)),
        'datasets': datasets
    }
    
    if cache:
        cache.set(f'student_performance_chart_{student_id}', chart, timeout=300)
    
    return chart

def get_class_attendance_summary(subjects):
    cache = get_cache()
    if cache:
        # Create cache key based on subject IDs
        subject_ids = tuple(sorted([s.id for s in subjects]))
        summary = cache.get(f'class_attendance_summary_{subject_ids}')
        if summary:
            return summary
    
    summary = []
    for subject in subjects:
        students = Student.query.filter_by(
            department_id=subject.department_id,
            year=subject.year
        ).all()
        
        if not students:
            continue
        
        total_classes = 0
        total_present = 0
        
        for student in students:
            attendances = Attendance.query.filter_by(
                student_id=student.id,
                subject_id=subject.id
            ).all()
            total_classes += len(attendances)
            total_present += sum(1 for a in attendances if a.status == AttendanceStatus.PRESENT)
        
        percentage = round((total_present / total_classes * 100) if total_classes > 0 else 0, 2)
        
        summary.append({
            'subject': subject.name,
            'code': subject.code,
            'students': len(students),
            'total_classes': total_classes,
            'present': total_present,
            'percentage': percentage
        })
    
    if cache:
        subject_ids = tuple(sorted([s.id for s in subjects]))
        cache.set(f'class_attendance_summary_{subject_ids}', summary, timeout=300)
    
    return summary