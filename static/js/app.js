document.addEventListener('DOMContentLoaded', function() {
    const logoImg = document.getElementById('collegeLogo');
    const logoPlaceholder = document.getElementById('logoPlaceholder');
    const bannerImg = document.getElementById('collegeBanner');
    const bannerPlaceholder = document.getElementById('bannerPlaceholder');

    logoImg.onerror = () => {
        logoImg.style.display = 'none';
        logoPlaceholder.style.display = 'flex';
    };

    bannerImg.onerror = () => {
        bannerImg.style.display = 'none';
        bannerPlaceholder.style.display = 'flex';
    };

    const fileInput = document.getElementById('datasetFile');
    const fileNameSpan = document.getElementById('fileName');
    const trainBtn = document.getElementById('trainBtn');
    const trainingProgress = document.getElementById('trainingProgress');
    const trainingResult = document.getElementById('trainingResult');
    const predictionForm = document.getElementById('predictionForm');
    const predictionResult = document.getElementById('predictionResult');

    if (fileInput) {
        fileInput.addEventListener('change', function() {
            if (this.files.length > 0) {
                fileNameSpan.textContent = this.files[0].name;
                trainBtn.disabled = false;
            } else {
                fileNameSpan.textContent = 'No file chosen';
                trainBtn.disabled = true;
            }
        });

        trainBtn.addEventListener('click', async function() {
            const file = fileInput.files[0];
            if (!file) return;

            const formData = new FormData();
            formData.append('dataset', file);

            trainBtn.disabled = true;
            trainBtn.textContent = 'Training...';
            trainingProgress.classList.remove('hidden');
            trainingResult.classList.add('hidden');

            try {
                const response = await fetch('/api/train', {
                    method: 'POST',
                    body: formData
                });

                const data = await response.json();

                trainingProgress.classList.add('hidden');

                if (data.success) {
                    trainingResult.className = 'result success';
                    trainingResult.innerHTML = `
                        <h4>✅ Model Trained Successfully!</h4>
                        <p><strong>Accuracy:</strong> ${data.accuracy}%</p>
                        <p><strong>Classes:</strong> Low Risk, Medium Risk, High Risk</p>
                        <button class="btn btn-primary" onclick="location.reload()">Go to Prediction</button>
                    `;
                } else {
                    trainingResult.className = 'result error';
                    trainingResult.innerHTML = `<h4>❌ Training Failed</h4><p>${data.error}</p>`;
                    trainBtn.disabled = false;
                    trainBtn.textContent = 'Train Model';
                }
                trainingResult.classList.remove('hidden');
            } catch (error) {
                trainingProgress.classList.add('hidden');
                trainingResult.className = 'result error';
                trainingResult.innerHTML = `<h4>❌ Error</h4><p>${error.message}</p>`;
                trainingResult.classList.remove('hidden');
                trainBtn.disabled = false;
                trainBtn.textContent = 'Train Model';
            }
        });
    }

    if (predictionForm) {
        predictionForm.addEventListener('submit', async function(e) {
            e.preventDefault();

            const formData = new FormData(this);
            const data = {};
            for (let [key, value] of formData.entries()) {
                data[key] = parseFloat(value);
            }

            const submitBtn = this.querySelector('button[type="submit"]');
            submitBtn.disabled = true;
            submitBtn.textContent = 'Predicting...';
            predictionResult.classList.add('hidden');

            try {
                const response = await fetch('/api/predict', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(data)
                });

                const result = await response.json();

                submitBtn.disabled = false;
                submitBtn.textContent = 'Predict Risk Level';

                if (!result.success) {
                    predictionResult.className = 'result error';
                    predictionResult.innerHTML = `<h4>❌ Prediction Failed</h4><p>${result.error}</p>`;
                } else {
                    const riskClass = `risk-${result.risk_level.toLowerCase().replace(' ', '-')}`;
                    predictionResult.className = 'result success';
                    predictionResult.innerHTML = `
                        <h4>🎯 Prediction Result</h4>
                        <div class="prediction-output">
                            <span class="risk-badge ${riskClass}">${result.risk_level}</span>
                            <span class="confidence">Confidence: ${result.confidence}%</span>
                        </div>
                        <p class="interpretation">${getInterpretation(result.risk_level)}</p>
                    `;
                }
                predictionResult.classList.remove('hidden');
            } catch (error) {
                submitBtn.disabled = false;
                submitBtn.textContent = 'Predict Risk Level';
                predictionResult.className = 'result error';
                predictionResult.innerHTML = `<h4>❌ Error</h4><p>${error.message}</p>`;
                predictionResult.classList.remove('hidden');
            }
        });
    }

    function getInterpretation(riskLevel) {
        const interpretations = {
            'Low Risk': 'Student is on track. Continue current study habits and monitor periodically.',
            'Medium Risk': 'Student shows early warning signs. Recommend counseling, extra tutoring, and parent engagement.',
            'High Risk': 'Student at significant risk. Immediate intervention needed: academic support, mentoring, and regular check-ins.'
        };
        return interpretations[riskLevel] || '';
    }
});