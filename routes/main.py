from flask import Blueprint, render_template, current_app, send_file
import os

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    model_exists = os.path.exists(current_app.config['MODEL_PATH'])
    return render_template('index.html', 
                         model_trained=model_exists,
                         college_name=current_app.config['COLLEGE_NAME'],
                         college_tagline=current_app.config['COLLEGE_TAGLINE'],
                         college_location=current_app.config['COLLEGE_LOCATION'])

@main_bp.route('/health')
def health():
    return {'status': 'healthy', 'service': 'tjs-student-prediction'}

@main_bp.route('/sample-data')
def sample_data():
    sample_path = current_app.config['UPLOAD_FOLDER'] / 'sample_student_data.csv'
    if os.path.exists(sample_path):
        return send_file(sample_path, as_attachment=True, download_name='sample_student_data.csv')
    return {'error': 'Sample data not found'}, 404