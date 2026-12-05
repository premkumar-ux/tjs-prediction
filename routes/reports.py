from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_login import login_required, current_user
from models import db, Report, Student, Attendance, Assessment, Subject, User, Role
from datetime import date, datetime, timedelta
from sqlalchemy import func
import io
import csv

reports_bp = Blueprint('reports', __name__)

def staff_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_staff():
            flash('Access denied. Staff only.', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated_function

@reports_bp.route('/')
@login_required
def index():
    if current_user.is_student():
        student = current_user.student_profile
        reports = Report.query.filter_by(student_id=student.id).order_by(Report.generated_at.desc()).all()
        return render_template('reports/student_index.html', reports=reports)
    
    else:
        reports = Report.query.join(Student).join(Subject).filter(
            Subject.staff_id == current_user.staff_profile.id
        ).order_by(Report.generated_at.desc()).limit(50).all()
        return render_template('reports/staff_index.html', reports=reports)

@reports_bp.route('/generate/attendance', methods=['GET', 'POST'])
@login_required
@staff_required
def generate_attendance_report():
    subjects = Subject.query.filter_by(staff_id=current_user.staff_profile.id).all()
    
    if request.method == 'POST':
        subject_id = int(request.form.get('subject_id'))
        section = request.form.get('section')
        start_date = datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date()
        end_date = datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date()
        report_type = request.form.get('report_type', 'summary')
        
        subject = Subject.query.get_or_404(subject_id)
        
        if report_type == 'summary':
            return generate_summary_report(subject, section, start_date, end_date)
        elif report_type == 'detailed':
            return generate_detailed_report(subject, section, start_date, end_date)
        elif report_type == 'defaulters':
            return generate_defaulters_report(subject, section, start_date, end_date)
    
    return render_template('reports/generate_attendance.html', subjects=subjects)

def generate_summary_report(subject, section, start_date, end_date):
    query = Attendance.query.filter(
        Attendance.subject_id == subject.id,
        Attendance.date >= start_date,
        Attendance.date <= end_date
    )
    
    if section:
        query = query.join(Period).filter(Period.section == section)
    
    attendances = query.all()
    
    student_stats = {}
    for a in attendances:
        student = a.student
        key = f"{student.register_number} - {student.user.full_name}"
        if key not in student_stats:
            student_stats[key] = {'total': 0, 'present': 0, 'absent': 0, 'late': 0, 'excused': 0}
        student_stats[key]['total'] += 1
        student_stats[key][a.status.value] += 1
    
    report_data = []
    for student_name, stats in student_stats.items():
        stats['percentage'] = round((stats['present'] / stats['total'] * 100) if stats['total'] > 0 else 0, 2)
        report_data.append({'student': student_name, **stats})
    
    report = Report(
        student_id=None,
        report_type='attendance_summary',
        title=f'Attendance Summary - {subject.name} ({start_date} to {end_date})',
        content=generate_summary_content(report_data, subject, start_date, end_date),
        generated_by=current_user.staff_profile.id
    )
    db.session.add(report)
    db.session.commit()
    
    return render_template('reports/view_attendance_summary.html',
                         report=report,
                         data=report_data,
                         subject=subject,
                         start_date=start_date,
                         end_date=end_date)

def generate_detailed_report(subject, section, start_date, end_date):
    query = Attendance.query.filter(
        Attendance.subject_id == subject.id,
        Attendance.date >= start_date,
        Attendance.date <= end_date
    ).order_by(Attendance.date, Attendance.period_id)
    
    if section:
        query = query.join(Period).filter(Period.section == section)
    
    attendances = query.all()
    
    report = Report(
        student_id=None,
        report_type='attendance_detailed',
        title=f'Detailed Attendance - {subject.name} ({start_date} to {end_date})',
        content=generate_detailed_content(attendances, subject, start_date, end_date),
        generated_by=current_user.staff_profile.id
    )
    db.session.add(report)
    db.session.commit()
    
    return render_template('reports/view_attendance_detailed.html',
                         report=report,
                         attendances=attendances,
                         subject=subject,
                         start_date=start_date,
                         end_date=end_date)

def generate_defaulters_report(subject, section, start_date, end_date, threshold=75):
    query = Attendance.query.filter(
        Attendance.subject_id == subject.id,
        Attendance.date >= start_date,
        Attendance.date <= end_date
    )
    
    if section:
        query = query.join(Period).filter(Period.section == section)
    
    attendances = query.all()
    
    student_stats = {}
    for a in attendances:
        student = a.student
        key = student.id
        if key not in student_stats:
            student_stats[key] = {'student': student, 'total': 0, 'present': 0}
        student_stats[key]['total'] += 1
        if a.status.value == 'present':
            student_stats[key]['present'] += 1
    
    defaulters = []
    for stats in student_stats.values():
        percentage = round((stats['present'] / stats['total'] * 100) if stats['total'] > 0 else 0, 2)
        if percentage < threshold:
            stats['percentage'] = percentage
            defaulters.append(stats)
    
    report = Report(
        student_id=None,
        report_type='attendance_defaulters',
        title=f'Attendance Defaulters (<{threshold}%) - {subject.name} ({start_date} to {end_date})',
        content=generate_defaulters_content(defaulters, subject, start_date, end_date, threshold),
        generated_by=current_user.staff_profile.id
    )
    db.session.add(report)
    db.session.commit()
    
    return render_template('reports/view_defaulters.html',
                         report=report,
                         defaulters=defaulters,
                         subject=subject,
                         threshold=threshold)

def generate_summary_content(data, subject, start_date, end_date):
    lines = [
        f'Attendance Summary Report',
        f'Subject: {subject.name} ({subject.code})',
        f'Period: {start_date} to {end_date}',
        f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M")}',
        f'',
        f'{"Student":<35} {"Total":<8} {"Present":<8} {"Absent":<8} {"Late":<8} {"Excused":<8} {"%":<8}',
        '-' * 85
    ]
    for row in data:
        lines.append(f"{row['student']:<35} {row['total']:<8} {row['present']:<8} {row['absent']:<8} {row['late']:<8} {row['excused']:<8} {row['percentage']:<8}")
    return '\n'.join(lines)

def generate_detailed_content(attendances, subject, start_date, end_date):
    lines = [
        f'Detailed Attendance Report',
        f'Subject: {subject.name} ({subject.code})',
        f'Period: {start_date} to {end_date}',
        f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M")}',
        f'',
        f'{"Date":<12} {"Period":<10} {"Student":<30} {"Status":<10} {"Remarks"}',
        '-' * 80
    ]
    for a in attendances:
        student_name = a.student.user.full_name if a.student and a.student.user else 'Unknown'
        period_info = f"{a.period.day} P{a.period.period_number}" if a.period else 'N/A'
        lines.append(f"{a.date:<12} {period_info:<10} {student_name:<30} {a.status.value:<10} {a.remarks or ''}")
    return '\n'.join(lines)

def generate_defaulters_content(defaulters, subject, start_date, end_date, threshold):
    lines = [
        f'Attendance Defaulters Report (<{threshold}%)',
        f'Subject: {subject.name} ({subject.code})',
        f'Period: {start_date} to {end_date}',
        f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M")}',
        f'',
        f'{"Reg Number":<20} {"Name":<25} {"Total":<8} {"Present":<8} {"%":<8}',
        '-' * 70
    ]
    for d in defaulters:
        student = d['student']
        lines.append(f"{student.register_number:<20} {student.user.full_name:<25} {d['total']:<8} {d['present']:<8} {d['percentage']:<8}")
    return '\n'.join(lines)

@reports_bp.route('/generate/assessment', methods=['GET', 'POST'])
@login_required
@staff_required
def generate_assessment_report():
    subjects = Subject.query.filter_by(staff_id=current_user.staff_profile.id).all()
    
    if request.method == 'POST':
        subject_id = int(request.form.get('subject_id'))
        exam_type = request.form.get('exam_type')
        
        subject = Subject.query.get_or_404(subject_id)
        
        query = Assessment.query.filter_by(subject_id=subject_id)
        if exam_type:
            query = query.filter_by(exam_type=exam_type)
        
        assessments = query.order_by(Assessment.exam_date.desc()).all()
        
        report = Report(
            student_id=None,
            report_type='assessment',
            title=f'Assessment Report - {subject.name}',
            content=generate_assessment_content(assessments, subject),
            generated_by=current_user.staff_profile.id
        )
        db.session.add(report)
        db.session.commit()
        
        return render_template('reports/view_assessment.html',
                             report=report,
                             assessments=assessments,
                             subject=subject)
    
    return render_template('reports/generate_assessment.html', subjects=subjects)

def generate_assessment_content(assessments, subject):
    lines = [
        f'Assessment Report',
        f'Subject: {subject.name} ({subject.code})',
        f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M")}',
        f'',
        f'{"Exam":<25} {"Type":<15} {"Student":<30} {"Obtained":<10} {"Max":<8} {"%":<8} {"Result"}',
        '-' * 110
    ]
    for a in assessments:
        student_name = a.student.user.full_name if a.student and a.student.user else 'Unknown'
        percentage = round((a.obtained_marks / a.max_marks * 100), 2)
        lines.append(f"{a.exam_name:<25} {a.exam_type:<15} {student_name:<30} {a.obtained_marks:<10} {a.max_marks:<8} {percentage:<8} {a.result.value}")
    return '\n'.join(lines)

@reports_bp.route('/export/<int:report_id>')
@login_required
def export_report(report_id):
    report = Report.query.get_or_404(report_id)
    
    if current_user.is_student() and report.student_id != current_user.student_profile.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('reports.index'))
    
    if current_user.is_staff() and report.generated_by != current_user.staff_profile.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('reports.index'))
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Report', report.title])
    writer.writerow(['Type', report.report_type])
    writer.writerow(['Generated', report.generated_at.strftime('%Y-%m-%d %H:%M')])
    writer.writerow([])
    
    for line in report.content.split('\n'):
        writer.writerow([line])
    
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'{report.title.replace(" ", "_")}.csv'
    )