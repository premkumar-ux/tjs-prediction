from flask import Blueprint, request, jsonify, current_app
import pandas as pd
import numpy as np
import joblib
import os
import traceback
from config import Config

api_bp = Blueprint('api', __name__)

def load_model():
    model_path = current_app.config['MODEL_PATH']
    scaler_path = current_app.config['SCALER_PATH']
    
    if os.path.exists(model_path) and os.path.exists(scaler_path):
        try:
            model = joblib.load(model_path)
            scaler = joblib.load(scaler_path)
            return model, scaler
        except Exception as e:
            current_app.logger.error(f"Failed to load model: {e}")
    return None, None

def validate_csv_columns(df):
    required_cols = Config.FEATURES + ['target']
    missing = [col for col in required_cols if col not in df.columns]
    if missing:
        return False, f"Missing columns: {missing}"
    return True, None

@api_bp.route('/train', methods=['POST'])
def train_model():
    if 'dataset' not in request.files:
        return jsonify({'success': False, 'error': 'No file uploaded'}), 400
    
    file = request.files['dataset']
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'}), 400
    
    if not file.filename.endswith('.csv'):
        return jsonify({'success': False, 'error': 'File must be CSV format'}), 400
    
    try:
        df = pd.read_csv(file)
        
        valid, error = validate_csv_columns(df)
        if not valid:
            return jsonify({'success': False, 'error': error}), 400
        
        from sklearn.model_selection import train_test_split
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.preprocessing import StandardScaler
        from sklearn.metrics import accuracy_score, classification_report
        
        X = df[Config.FEATURES]
        y = df['target']
        
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)
        
        X_train, X_test, y_train, y_test = train_test_split(
            X_scaled, y, test_size=0.2, random_state=42, stratify=y
        )
        
        model = RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            min_samples_split=5,
            min_samples_leaf=2,
            random_state=42,
            class_weight='balanced'
        )
        model.fit(X_train, y_train)
        
        y_pred = model.predict(X_test)
        accuracy = accuracy_score(y_test, y_pred)
        report = classification_report(y_test, y_pred, 
                                      target_names=Config.TARGET_CLASSES, 
                                      output_dict=True)
        
        os.makedirs(current_app.config['MODEL_FOLDER'], exist_ok=True)
        joblib.dump(model, current_app.config['MODEL_PATH'])
        joblib.dump(scaler, current_app.config['SCALER_PATH'])
        
        current_app.logger.info(f"Model trained successfully. Accuracy: {accuracy:.4f}")
        
        return jsonify({
            'success': True,
            'accuracy': round(accuracy * 100, 2),
            'report': report,
            'message': f'Model trained with {accuracy*100:.1f}% accuracy'
        })
    
    except pd.errors.EmptyDataError:
        return jsonify({'success': False, 'error': 'CSV file is empty'}), 400
    except pd.errors.ParserError:
        return jsonify({'success': False, 'error': 'Invalid CSV format'}), 400
    except Exception as e:
        current_app.logger.error(f"Training error: {traceback.format_exc()}")
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/predict', methods=['POST'])
def predict():
    model, scaler = load_model()
    if model is None or scaler is None:
        return jsonify({'success': False, 'error': 'Model not trained yet. Please train the model first.'}), 400
    
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
        
        features = []
        for feat in Config.FEATURES:
            val = data.get(feat)
            if val is None:
                return jsonify({'success': False, 'error': f'Missing feature: {feat}'}), 400
            features.append(float(val))
        
        features_scaled = scaler.transform([features])
        prediction = model.predict(features_scaled)[0]
        probabilities = model.predict_proba(features_scaled)[0]
        confidence = probabilities.max()
        
        risk_level = Config.TARGET_CLASSES[prediction]
        
        return jsonify({
            'success': True,
            'prediction': int(prediction),
            'risk_level': risk_level,
            'confidence': round(confidence * 100, 2),
            'probabilities': {Config.TARGET_CLASSES[i]: round(p*100, 2) 
                            for i, p in enumerate(probabilities)}
        })
    
    except ValueError as e:
        return jsonify({'success': False, 'error': f'Invalid input values: {str(e)}'}), 400
    except Exception as e:
        current_app.logger.error(f"Prediction error: {traceback.format_exc()}")
        return jsonify({'success': False, 'error': str(e)}), 500

@api_bp.route('/model-info', methods=['GET'])
def model_info():
    model_path = current_app.config['MODEL_PATH']
    scaler_path = current_app.config['SCALER_PATH']
    
    exists = os.path.exists(model_path) and os.path.exists(scaler_path)
    
    info = {
        'model_trained': exists,
        'features': Config.FEATURES,
        'target_classes': Config.TARGET_CLASSES
    }
    
    if exists:
        try:
            model = joblib.load(model_path)
            info['model_type'] = type(model).__name__
            info['n_estimators'] = getattr(model, 'n_estimators', 'N/A')
            info['feature_importances'] = dict(zip(Config.FEATURES, 
                                                   model.feature_importances_.tolist()))
        except:
            pass
    
    return jsonify(info)