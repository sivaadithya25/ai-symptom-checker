from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit
from datetime import datetime
from sklearn.feature_extraction.text import TfidfVectorizer

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'
socketio = SocketIO(app)

# In-memory store for each user's conversation state
user_sessions = {}

class AISymptomChecker:
    """An AI-powered symptom checker with natural language processing."""
    
    def __init__(self):
        self.conversation_history = []
        self.symptoms = []
        self.current_question = None
        self.medical_knowledge = self._load_medical_knowledge()
        self.vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
        self._initialize_medical_vectors()
        
    def _load_medical_knowledge(self):
        """Load comprehensive medical knowledge base."""
        return {
            'symptoms': {
                'headache': {
                    'keywords': ['head', 'headache', 'head pain', 'migraine', 'tension'],
                    'severity_indicators': ['severe', 'intense', 'throbbing', 'pounding', 'unbearable'],
                    'associated_symptoms': ['nausea', 'vomiting', 'light sensitivity', 'sound sensitivity', 'fever'],
                    'conditions': ['migraine', 'tension headache', 'cluster headache', 'sinus headache']
                },
                'fever': {
                    'keywords': ['fever', 'temperature', 'hot', 'burning', 'chills'],
                    'severity_indicators': ['high', 'very high', 'dangerous', 'critical'],
                    'associated_symptoms': ['sweating', 'chills', 'body aches', 'fatigue', 'headache'],
                    'conditions': ['viral infection', 'bacterial infection', 'flu', 'cold', 'pneumonia']
                },
                'cough': {
                    'keywords': ['cough', 'coughing', 'hack', 'clear throat'],
                    'severity_indicators': ['persistent', 'severe', 'dry', 'productive', 'bloody'],
                    'associated_symptoms': ['sore throat', 'chest pain', 'shortness of breath', 'fatigue'],
                    'conditions': ['cold', 'flu', 'bronchitis', 'pneumonia', 'asthma', 'allergies']
                },
                'fatigue': {
                    'keywords': ['tired', 'fatigue', 'exhausted', 'weak', 'lethargic'],
                    'severity_indicators': ['extreme', 'severe', 'debilitating', 'chronic'],
                    'associated_symptoms': ['sleep problems', 'muscle weakness', 'concentration issues'],
                    'conditions': ['anemia', 'depression', 'chronic fatigue', 'thyroid issues']
                },
                'nausea': {
                    'keywords': ['nausea', 'nauseous', 'sick', 'queasy', 'vomit'],
                    'severity_indicators': ['severe', 'persistent', 'frequent', 'uncontrollable'],
                    'associated_symptoms': ['vomiting', 'dizziness', 'headache', 'abdominal pain'],
                    'conditions': ['food poisoning', 'migraine', 'pregnancy', 'gastroenteritis']
                }
            },
            'conditions': {
                'migraine': {
                    'symptoms': ['headache', 'nausea', 'light sensitivity', 'sound sensitivity'],
                    'severity': 'moderate to severe',
                    'duration': '4-72 hours',
                    'recommendations': ['rest in dark room', 'avoid triggers', 'stay hydrated']
                },
                'flu': {
                    'symptoms': ['fever', 'cough', 'body aches', 'fatigue', 'headache'],
                    'severity': 'moderate to severe',
                    'duration': '1-2 weeks',
                    'recommendations': ['rest', 'fluids', 'fever reducers', 'seek medical attention if severe']
                },
                'common_cold': {
                    'symptoms': ['cough', 'sore throat', 'runny nose', 'sneezing'],
                    'severity': 'mild to moderate',
                    'duration': '7-10 days',
                    'recommendations': ['rest', 'fluids', 'symptom relief', 'good hygiene']
                }
            }
        }
    
    def _initialize_medical_vectors(self):
        """Initialize TF-IDF vectors for medical knowledge."""
        all_text = []
        for symptom_data in self.medical_knowledge['symptoms'].values():
            all_text.extend(symptom_data['keywords'])
            all_text.extend(symptom_data['associated_symptoms'])
        
        for condition_data in self.medical_knowledge['conditions'].values():
            all_text.extend(condition_data['symptoms'])
            
        self.medical_vectors = self.vectorizer.fit_transform(all_text)
    
    def _extract_symptoms(self, text):
        """Extract symptoms from natural language input."""
        text_lower = text.lower()
        found_symptoms = []
        
        for symptom, data in self.medical_knowledge['symptoms'].items():
            for keyword in data['keywords']:
                if keyword in text_lower:
                    found_symptoms.append(symptom)
                    break
                    
        return found_symptoms
    
    def _analyze_symptom_severity(self, text):
        """Analyze the severity of symptoms mentioned."""
        text_lower = text.lower()
        severity_score = 0
        
        for symptom_data in self.medical_knowledge['symptoms'].values():
            for indicator in symptom_data['severity_indicators']:
                if indicator in text_lower:
                    severity_score += 1
                    
        return min(severity_score, 5)  # Scale 0-5
    
    def _find_associated_symptoms(self, symptoms):
        """Find symptoms that commonly occur together."""
        associated = set()
        for symptom in symptoms:
            if symptom in self.medical_knowledge['symptoms']:
                associated.update(self.medical_knowledge['symptoms'][symptom]['associated_symptoms'])
        return list(associated)
    
    def _suggest_conditions(self, symptoms):
        """Suggest possible conditions based on symptoms."""
        condition_scores = {}
        
        for condition, data in self.medical_knowledge['conditions'].items():
            score = 0
            for symptom in symptoms:
                if symptom in data['symptoms']:
                    score += 1
            condition_scores[condition] = score / len(data['symptoms'])
            
        return sorted(condition_scores.items(), key=lambda x: x[1], reverse=True)
    
    def _generate_ai_response(self, user_input):
        """Generate AI-powered response based on conversation context."""
        # Extract symptoms from input
        new_symptoms = self._extract_symptoms(user_input)
        self.symptoms.extend(new_symptoms)
        self.symptoms = list(set(self.symptoms))  # Remove duplicates
        
        # Analyze severity
        severity = self._analyze_symptom_severity(user_input)
        
        # Store conversation
        self.conversation_history.append({
            'user': user_input,
            'timestamp': datetime.now().isoformat(),
            'symptoms_found': new_symptoms,
            'severity': severity
        })
        
        # Check for negative responses that should move to analysis
        user_input_lower = user_input.lower().strip()
        negative_responses = ['none', 'no', 'nope', "that's it", 'nothing else', 'no more', 'no other symptoms']
        
        if any(neg in user_input_lower for neg in negative_responses):
            # User is indicating no additional symptoms, move to analysis
            return self._provide_analysis()
        
        # Generate response based on current state
        if not self.symptoms:
            return self._ask_initial_question()
        elif len(self.symptoms) == 1:
            return self._ask_follow_up_question()
        else:
            return self._provide_analysis()
    
    def _ask_initial_question(self):
        """Ask initial symptom question."""
        return {
            'type': 'question',
            'message': "I'm here to help assess your symptoms. Can you describe what you're experiencing? For example, are you having headaches, fever, cough, fatigue, or other symptoms?",
            'suggestions': ['headache', 'fever', 'cough', 'fatigue', 'nausea', 'body aches']
        }
    
    def _ask_follow_up_question(self):
        """Ask follow-up questions based on current symptoms."""
        primary_symptom = self.symptoms[0]
        symptom_data = self.medical_knowledge['symptoms'].get(primary_symptom, {})
        associated = symptom_data.get('associated_symptoms', [])
        
        if len(associated) > 0:
            question = f"Are you also experiencing any of these symptoms: {', '.join(associated[:3])}?"
            return {
                'type': 'question',
                'message': question,
                'suggestions': associated[:3] + ['none', 'other']
            }
        else:
            return self._provide_analysis()
    
    def _provide_analysis(self):
        """Provide AI-powered analysis and recommendations."""
        if not self.symptoms:
            return {
                'type': 'analysis',
                'message': "I need more information about your symptoms to provide an assessment."
            }
        
        # Find possible conditions
        possible_conditions = self._suggest_conditions(self.symptoms)
        
        # Calculate overall severity
        total_severity = sum([self._analyze_symptom_severity(conv['user']) 
                            for conv in self.conversation_history])
        avg_severity = total_severity / len(self.conversation_history) if self.conversation_history else 0
        
        # Generate analysis
        analysis = f"**Symptom Analysis:**\n\n"
        analysis += f"**Primary Symptoms:** {', '.join(self.symptoms)}\n\n"
        
        if possible_conditions:
            top_condition = possible_conditions[0]
            analysis += f"**Most Likely Condition:** {top_condition[0].replace('_', ' ').title()}\n"
            analysis += f"**Confidence:** {top_condition[1]:.1%}\n\n"
            
            # Get recommendations
            condition_data = self.medical_knowledge['conditions'].get(top_condition[0], {})
            if 'recommendations' in condition_data:
                analysis += f"**Recommendations:**\n"
                for rec in condition_data['recommendations']:
                    analysis += f"• {rec}\n"
                analysis += "\n"
        
        # Severity assessment
        if avg_severity >= 4:
            analysis += "⚠️ **High Severity Alert:** Your symptoms appear severe. Please seek immediate medical attention.\n\n"
        elif avg_severity >= 2:
            analysis += "⚠️ **Moderate Severity:** Monitor your symptoms closely and consider consulting a healthcare provider.\n\n"
        else:
            analysis += "✅ **Mild Symptoms:** Continue monitoring and follow general health practices.\n\n"
        
        # Medical disclaimer
        analysis += "**⚠️ IMPORTANT DISCLAIMER:**\n"
        analysis += "This AI assessment is for informational purposes only and is not a substitute for professional medical advice, diagnosis, or treatment. Always consult with a qualified healthcare provider for proper medical evaluation."
        
        return {
            'type': 'analysis',
            'message': analysis,
            'symptoms': self.symptoms,
            'severity': avg_severity,
            'possible_conditions': possible_conditions[:3]
        }
    
    def reset(self):
        """Reset the conversation."""
        self.conversation_history = []
        self.symptoms = []
        self.current_question = None

@app.route('/')
def index():
    return render_template('ai_index.html')

@socketio.on('connect')
def handle_connect():
    """Initialize AI symptom checker for new user."""
    sid = request.sid
    user_sessions[sid] = AISymptomChecker()
    welcome_message = "🤖 **AI-Powered Medical Symptom Checker**\n\nI'm an advanced AI assistant that can analyze your symptoms using natural language processing and medical knowledge. I can understand complex descriptions and provide intelligent assessments.\n\n**IMPORTANT:** I am not a substitute for a real doctor. This tool is for informational purposes only."
    initial_response = user_sessions[sid]._ask_initial_question()
    emit('response', {'message': welcome_message})
    emit('response', {'message': initial_response['message'], 'type': initial_response['type']})

@socketio.on('send_message')
def handle_send_message(data):
    """Process user message with AI analysis."""
    sid = request.sid
    checker = user_sessions.get(sid)
    if not checker:
        emit('response', {'message': "Session expired. Please refresh to start over."})
        return

    user_message = data['message']
    ai_response = checker._generate_ai_response(user_message)
    
    emit('response', {
        'message': ai_response['message'],
        'type': ai_response.get('type', 'response'),
        'suggestions': ai_response.get('suggestions', [])
    })

@socketio.on('reset_conversation')
def handle_reset():
    """Reset the conversation."""
    sid = request.sid
    if sid in user_sessions:
        user_sessions[sid].reset()
        initial_response = user_sessions[sid]._ask_initial_question()
        emit('response', {
            'message': "Conversation reset. Let's start fresh!",
            'type': 'reset'
        })
        emit('response', {
            'message': initial_response['message'],
            'type': initial_response['type'],
            'suggestions': initial_response.get('suggestions', [])
        })

@socketio.on('disconnect')
def handle_disconnect():
    """Clean up user session."""
    sid = request.sid
    if sid in user_sessions:
        del user_sessions[sid]

if __name__ == '__main__':
    socketio.run(app, debug=True, port=5001)
