from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import db, Complaint, User, Role, ComplaintStatus, Student, Staff
from datetime import datetime

complaints_bp = Blueprint('complaints', __name__)

def staff_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_staff():
            flash('Access denied. Staff only.', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated_function

@complaints_bp.route('/')
@login_required
def index():
    if current_user.is_student():
        complaints = Complaint.query.filter_by(user_id=current_user.id).order_by(Complaint.created_at.desc()).all()
        return render_template('complaints/student_index.html', complaints=complaints)
    
    else:
        status_filter = request.args.get('status')
        category_filter = request.args.get('category')
        
        query = Complaint.query
        
        if current_user.is_admin():
            pass
        else:
            query = query.filter(
                (Complaint.assigned_to == current_user.staff_profile.id) | (Complaint.assigned_to == None)
            )
        
        if status_filter:
            query = query.filter_by(status=ComplaintStatus(status_filter))
        if category_filter:
            query = query.filter_by(category=category_filter)
        
        complaints = query.order_by(Complaint.created_at.desc()).all()
        
        stats = {
            'total': Complaint.query.count(),
            'pending': Complaint.query.filter_by(status=ComplaintStatus.PENDING).count(),
            'in_progress': Complaint.query.filter_by(status=ComplaintStatus.IN_PROGRESS).count(),
            'resolved': Complaint.query.filter_by(status=ComplaintStatus.RESOLVED).count(),
        }
        
        return render_template('complaints/staff_index.html',
                             complaints=complaints,
                             stats=stats,
                             status_filter=status_filter,
                             category_filter=category_filter)

@complaints_bp.route('/new', methods=['GET', 'POST'])
@login_required
def new():
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        category = request.form.get('category')
        priority = request.form.get('priority', 'medium')
        
        if not title or not description or not category:
            flash('All fields are required.', 'danger')
            return render_template('complaints/new.html')
        
        complaint = Complaint(
            user_id=current_user.id,
            title=title,
            description=description,
            category=category,
            priority=priority
        )
        db.session.add(complaint)
        db.session.commit()
        
        notify_staff(complaint)
        
        flash('Complaint submitted successfully!', 'success')
        return redirect(url_for('complaints.index'))
    
    return render_template('complaints/new.html')

@complaints_bp.route('/<int:complaint_id>')
@login_required
def view(complaint_id):
    complaint = Complaint.query.get_or_404(complaint_id)
    
    if current_user.is_student() and complaint.user_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('complaints.index'))
    
    if current_user.is_staff() and not current_user.is_admin():
        if complaint.assigned_to != current_user.staff_profile.id and complaint.assigned_to is not None:
            flash('Access denied.', 'danger')
            return redirect(url_for('complaints.index'))
    
    return render_template('complaints/view.html', complaint=complaint)

@complaints_bp.route('/<int:complaint_id>/update', methods=['POST'])
@login_required
@staff_required
def update(complaint_id):
    complaint = Complaint.query.get_or_404(complaint_id)
    
    if not current_user.is_admin() and complaint.assigned_to != current_user.staff_profile.id and complaint.assigned_to is not None:
        flash('Access denied.', 'danger')
        return redirect(url_for('complaints.index'))
    
    status = request.form.get('status')
    resolution = request.form.get('resolution')
    assigned_to = request.form.get('assigned_to')
    
    if status:
        complaint.status = ComplaintStatus(status)
        if status == 'resolved':
            complaint.resolved_at = datetime.utcnow()
    
    if resolution:
        complaint.resolution = resolution
    
    if assigned_to and current_user.is_admin():
        complaint.assigned_to = int(assigned_to) if assigned_to else None
    
    complaint.updated_at = datetime.utcnow()
    db.session.commit()
    
    notify_complainant(complaint)
    
    flash('Complaint updated successfully!', 'success')
    return redirect(url_for('complaints.view', complaint_id=complaint_id))

@complaints_bp.route('/<int:complaint_id>/assign', methods=['POST'])
@login_required
@staff_required
def assign(complaint_id):
    if not current_user.is_admin():
        flash('Only admins can assign complaints.', 'danger')
        return redirect(url_for('complaints.index'))
    
    complaint = Complaint.query.get_or_404(complaint_id)
    assigned_to = request.form.get('assigned_to')
    
    if assigned_to:
        complaint.assigned_to = int(assigned_to)
        complaint.status = ComplaintStatus.IN_PROGRESS
        complaint.updated_at = datetime.utcnow()
        db.session.commit()
        
        notify_assignee(complaint)
        
        flash('Complaint assigned successfully!', 'success')
    else:
        flash('Please select a staff member.', 'warning')
    
    return redirect(url_for('complaints.view', complaint_id=complaint_id))

def notify_staff(complaint):
    from models import Notification
    staff_members = Staff.query.all()
    for staff in staff_members:
        notification = Notification(
            user_id=staff.user_id,
            title=f'New Complaint: {complaint.title}',
            message=f'A new complaint has been submitted by {complaint.author.full_name} ({complaint.author.username}). Category: {complaint.category}. Priority: {complaint.priority}.',
            type='new_complaint',
            related_id=complaint.id
        )
        db.session.add(notification)
    db.session.commit()

def notify_complainant(complaint):
    from models import Notification
    notification = Notification(
        user_id=complaint.user_id,
        title=f'Complaint Update: {complaint.title}',
        message=f'Your complaint has been updated. Status: {complaint.status.value}. {complaint.resolution or ""}',
        type='complaint_update',
        related_id=complaint.id
    )
    db.session.add(notification)
    db.session.commit()

def notify_assignee(complaint):
    from models import Notification
    if complaint.assigned_to:
        assignee = Staff.query.get(complaint.assigned_to)
        if assignee:
            notification = Notification(
                user_id=assignee.user_id,
                title=f'Complaint Assigned: {complaint.title}',
                message=f'You have been assigned a new complaint by {complaint.author.full_name}. Category: {complaint.category}. Priority: {complaint.priority}.',
                type='complaint_assigned',
                related_id=complaint.id
            )
            db.session.add(notification)
            db.session.commit()