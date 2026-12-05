from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import db, Attendance, Student, Subject, Period, AttendanceStatus, User, Role, Notification
from datetime import date, datetime, timedelta
from sqlalchemy import func, and_, or_

attendance_bp = Blueprint('attendance', __name__)

def staff_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_staff():
            flash('Access denied. Staff only.', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated_function

@attendance_bp.route('/')
@login_required
def index():
    if current_user.is_student():
        student = current_user.student_profile
        attendances = Attendance.query.filter_by(student_id=student.id).order_by(Attendance.date.desc()).limit(50).all()
        
        stats = calculate_attendance_stats(student.id)
        
        return render_template('attendance/student_index.html', 
                             attendances=attendances, 
                             stats=stats,
                             student=student)
    
    elif current_user.is_staff():
        subjects = Subject.query.filter_by(staff_id=current_user.staff_profile.id).all()
        today = date.today()
        
        recent_records = Attendance.query.join(Subject).filter(
            Subject.staff_id == current_user.staff_profile.id,
            Attendance.date >= today - timedelta(days=7)
        ).order_by(Attendance.date.desc()).limit(20).all()
        
        return render_template('attendance/staff_index.html',
                             subjects=subjects,
                             recent_records=recent_records,
                             today=today)

@attendance_bp.route('/mark', methods=['GET', 'POST'])
@login_required
@staff_required
def mark():
    staff = current_user.staff_profile
    subjects = Subject.query.filter_by(staff_id=staff.id).all()
    
    if request.method == 'POST':
        subject_id = int(request.form.get('subject_id'))
        attendance_date = datetime.strptime(request.form.get('date'), '%Y-%m-%d').date()
        period_id = int(request.form.get('period_id'))
        
        period = Period.query.get_or_404(period_id)
        
        students = Student.query.filter_by(
            department=period.subject.department,
            year=period.subject.year,
            section=period.section
        ).all()
        
        for student in students:
            status = request.form.get(f'status_{student.id}')
            remarks = request.form.get(f'remarks_{student.id}', '')
            
            if status:
                attendance = Attendance.query.filter_by(
                    student_id=student.id,
                    period_id=period_id,
                    date=attendance_date
                ).first()
                
                if not attendance:
                    attendance = Attendance(
                        student_id=student.id,
                        subject_id=subject_id,
                        period_id=period_id,
                        date=attendance_date,
                        marked_by=staff.id
                    )
                    db.session.add(attendance)
                
                attendance.status = AttendanceStatus(status)
                attendance.remarks = remarks
                
                if status == 'absent':
                    create_absent_notification(student, period, attendance_date)
        
        db.session.commit()
        
        # Invalidate related caches
        cache = get_cache()
        if cache:
            for student in students:
                cache.delete(f'student_attendance_stats_{student.id}')
                cache.delete(f'student_attendance_chart_{student.id}')
            # Invalidate class summary cache
            cache.delete_memoized(get_class_attendance_summary)
        
        flash('Attendance marked successfully!', 'success')
        return redirect(url_for('attendance.index'))
    
    subject_id = request.args.get('subject_id', type=int)
    selected_date = request.args.get('date', date.today().isoformat())
    
    periods = []
    students = []
    
    if subject_id:
        subject = Subject.query.get_or_404(subject_id)
        periods = Period.query.filter_by(subject_id=subject_id).all()
        
        period_id = request.args.get('period_id', type=int)
        if period_id:
            period = Period.query.get_or_404(period_id)
            students = Student.query.filter_by(
                department=subject.department,
                year=subject.year,
                section=period.section
            ).all()
            
            existing = Attendance.query.filter_by(
                period_id=period_id,
                date=selected_date
            ).all()
            existing_map = {a.student_id: a for a in existing}
            
            for student in students:
                student.existing_attendance = existing_map.get(student.id)
    
    return render_template('attendance/mark.html',
                         subjects=subjects,
                         periods=periods,
                         students=students,
                         selected_date=selected_date,
                         subject_id=subject_id)

@attendance_bp.route('/periods/<int:subject_id>')
@login_required
@staff_required
def get_periods(subject_id):
    periods = Period.query.filter_by(subject_id=subject_id).all()
    return jsonify([{'id': p.id, 'day': p.day, 'period_number': p.period_number, 
                     'start_time': p.start_time.strftime('%H:%M'), 'end_time': p.end_time.strftime('%H:%M')} 
                    for p in periods])

@attendance_bp.route('/report')
@login_required
def report():
    if current_user.is_student():
        student = current_user.student_profile
        subject_id = request.args.get('subject_id', type=int)
        
        query = Attendance.query.filter_by(student_id=student.id)
        if subject_id:
            query = query.filter_by(subject_id=subject_id)
        
        attendances = query.order_by(Attendance.date.desc()).all()
        
        subjects = Subject.query.filter_by(
            department=student.department,
            year=student.year
        ).all()
        
        stats = calculate_detailed_stats(student.id, subject_id)
        
        return render_template('attendance/student_report.html',
                             attendances=attendances,
                             subjects=subjects,
                             stats=stats,
                             selected_subject=subject_id)
    
    else:
        subject_id = request.args.get('subject_id', type=int)
        section = request.args.get('section')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        subjects = Subject.query.filter_by(staff_id=current_user.staff_profile.id).all()
        
        query = Attendance.query.join(Subject).filter(Subject.staff_id == current_user.staff_profile.id)
        
        if subject_id:
            query = query.filter(Attendance.subject_id == subject_id)
        if section:
            query = query.join(Period).filter(Period.section == section)
        if start_date:
            query = query.filter(Attendance.date >= start_date)
        if end_date:
            query = query.filter(Attendance.date <= end_date)
        
        attendances = query.order_by(Attendance.date.desc()).all()
        
        summary = calculate_class_summary(attendances)
        
        return render_template('attendance/staff_report.html',
                             attendances=attendances,
                             subjects=subjects,
                             summary=summary,
                             filters={'subject_id': subject_id, 'section': section,
                                     'start_date': start_date, 'end_date': end_date})

def calculate_attendance_stats(student_id):
    total = Attendance.query.filter_by(student_id=student_id).count()
    present = Attendance.query.filter_by(student_id=student_id, status=AttendanceStatus.PRESENT).count()
    absent = Attendance.query.filter_by(student_id=student_id, status=AttendanceStatus.ABSENT).count()
    late = Attendance.query.filter_by(student_id=student_id, status=AttendanceStatus.LATE).count()
    excused = Attendance.query.filter_by(student_id=student_id, status=AttendanceStatus.EXCUSED).count()
    
    percentage = round((present / total * 100) if total > 0 else 0, 2)
    
    return {
        'total': total,
        'present': present,
        'absent': absent,
        'late': late,
        'excused': excused,
        'percentage': percentage
    }

def calculate_detailed_stats(student_id, subject_id=None):
    query = Attendance.query.filter_by(student_id=student_id)
    if subject_id:
        query = query.filter_by(subject_id=subject_id)
    
    attendances = query.all()
    
    by_subject = {}
    for a in attendances:
        subj_name = a.subject.name if a.subject else 'Unknown'
        if subj_name not in by_subject:
            by_subject[subj_name] = {'total': 0, 'present': 0, 'absent': 0, 'late': 0}
        by_subject[subj_name]['total'] += 1
        by_subject[subj_name][a.status.value] += 1
    
    for subj in by_subject:
        s = by_subject[subj]
        s['percentage'] = round((s['present'] / s['total'] * 100) if s['total'] > 0 else 0, 2)
    
    return by_subject

def calculate_class_summary(attendances):
    from collections import defaultdict
    summary = defaultdict(lambda: {'total': 0, 'present': 0, 'absent': 0, 'late': 0, 'students': set()})
    
    for a in attendances:
        key = (a.subject.name if a.subject else 'Unknown', a.period.day if a.period else 'Unknown', a.period.period_number if a.period else 0)
        summary[key]['total'] += 1
        summary[key][a.status.value] += 1
        summary[key]['students'].add(a.student_id)
    
    result = {}
    for key, val in summary.items():
        val['student_count'] = len(val['students'])
        val['percentage'] = round((val['present'] / val['total'] * 100) if val['total'] > 0 else 0, 2)
        del val['students']
        result[f"{key[0]} - {key[1]} P{key[2]}"] = val
    
    return result

def create_absent_notification(student, period, attendance_date):
    notification = Notification(
        user_id=student.user_id,
        title=f'Absent Alert: {period.subject.name}',
        message=f'You were marked absent for {period.subject.name} on {attendance_date.strftime("%B %d, %Y")} ({period.day} Period {period.period_number}). Please contact your faculty if this is an error.',
        type='attendance_absent',
        related_id=period.id
    )
    db.session.add(notification)
    
    if student.parent_email:
        parent_notification = Notification(
            user_id=student.user_id,
            title=f'Parent Alert: {student.full_name} Absent',
            message=f'Your ward {student.full_name} ({student.register_number}) was marked absent for {period.subject.name} on {attendance_date.strftime("%B %d, %Y")}.',
            type='parent_alert',
            related_id=period.id
        )
        db.session.add(parent_notification)