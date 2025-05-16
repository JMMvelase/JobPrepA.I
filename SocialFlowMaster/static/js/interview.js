document.addEventListener('DOMContentLoaded', function() {
  const questionContainer = document.getElementById('question-container');
  const responseContainer = document.getElementById('response-container');
  const feedbackContainer = document.getElementById('feedback-container');
  const questionText = document.getElementById('question-text');
  const questionAudio = document.getElementById('question-audio');
  const recordButton = document.getElementById('record-button');
  const stopButton = document.getElementById('stop-button');
  const playResponseButton = document.getElementById('play-response-button');
  const nextQuestionButton = document.getElementById('next-question-button');
  const previousQuestionButton = document.getElementById('previous-question-button');
  const completeInterviewButton = document.getElementById('complete-interview-button');
  const progressBar = document.getElementById('progress-bar');
  const currentQuestionIndicator = document.getElementById('current-question');
  const loadingIndicator = document.getElementById('loading-indicator');
  
  // Get all questions from the data attribute
  const questions = JSON.parse(document.getElementById('questions-data').getAttribute('data-questions'));
  const interviewId = document.getElementById('interview-data').getAttribute('data-interview-id');
  
  let currentQuestionIndex = 0;
  let totalQuestions = questions.length;
  let recorder = null;
  let audioBlob = null;
  let isRecording = false;
  let completedQuestions = [];
  
  // Initialize the interview
  initializeInterview();
  
  function initializeInterview() {
    // Check if we have responses already (in case of refresh)
    questions.forEach((question, index) => {
      if (document.querySelector(`[data-response-id="${question.id}"]`)) {
        completedQuestions.push(index);
      }
    });
    
    // Set up the progress bar
    updateProgress();
    
    // Load the first question
    loadQuestion(currentQuestionIndex);
    
    // Set up event listeners
    recordButton.addEventListener('click', startRecording);
    stopButton.addEventListener('click', stopRecording);
    nextQuestionButton.addEventListener('click', goToNextQuestion);
    previousQuestionButton.addEventListener('click', goToPreviousQuestion);
    playResponseButton.addEventListener('click', playResponse);
    completeInterviewButton.addEventListener('click', completeInterview);
  }
  
  function updateProgress() {
    const progress = Math.round((completedQuestions.length / totalQuestions) * 100);
    progressBar.style.width = `${progress}%`;
    progressBar.setAttribute('aria-valuenow', progress);
    currentQuestionIndicator.textContent = `Question ${currentQuestionIndex + 1} of ${totalQuestions}`;
    
    // Update navigation buttons
    previousQuestionButton.disabled = currentQuestionIndex === 0;
    nextQuestionButton.disabled = currentQuestionIndex === totalQuestions - 1;
    
    // Show complete button only when all questions have been answered
    if (completedQuestions.length === totalQuestions) {
      completeInterviewButton.classList.remove('d-none');
    } else {
      completeInterviewButton.classList.add('d-none');
    }
  }
  
  function loadQuestion(index) {
    if (index < 0 || index >= questions.length) return;
    
    currentQuestionIndex = index;
    const question = questions[index];
    
    // Update UI for current question
    questionText.textContent = question.text;
    
    // Check if this question has been answered already
    const responseElement = document.querySelector(`[data-response-id="${question.id}"]`);
    
    if (responseElement) {
      // Question has been answered, show the response
      responseContainer.classList.remove('d-none');
      feedbackContainer.classList.remove('d-none');
      recordButton.classList.add('d-none');
      stopButton.classList.add('d-none');
      
      // Display transcription and feedback
      document.getElementById('response-transcription').textContent = responseElement.getAttribute('data-transcription');
      document.getElementById('response-feedback').textContent = responseElement.getAttribute('data-feedback');
      document.getElementById('response-score').textContent = responseElement.getAttribute('data-score');
      
      // Set up response playback
      const audioPath = responseElement.getAttribute('data-audio-path');
      if (audioPath) {
        playResponseButton.setAttribute('data-audio-path', audioPath);
        playResponseButton.classList.remove('d-none');
      }
    } else {
      // New question, set up recording
      responseContainer.classList.add('d-none');
      feedbackContainer.classList.add('d-none');
      recordButton.classList.remove('d-none');
      stopButton.classList.add('d-none');
      playResponseButton.classList.add('d-none');
    }
    
    // Get the audio for the question
    fetch(`/get_question/${question.id}`)
      .then(response => response.json())
      .then(data => {
        // Set the audio source
        questionAudio.src = data.audio_url;
        questionAudio.load();
        
        // Auto-play the question
        questionAudio.play().catch(error => {
          console.error('Error playing audio:', error);
        });
      })
      .catch(error => {
        console.error('Error fetching question audio:', error);
      });
    
    updateProgress();
  }
  
  function startRecording() {
    if (isRecording) return;
    
    // Initialize audio recording
    navigator.mediaDevices.getUserMedia({ audio: true })
      .then(stream => {
        isRecording = true;
        
        // Update UI
        recordButton.classList.add('d-none');
        stopButton.classList.remove('d-none');
        
        // Create recorder
        recorder = new RecordRTC(stream, {
          type: 'audio',
          mimeType: 'audio/webm',
          recorderType: RecordRTC.StereoAudioRecorder,
          numberOfAudioChannels: 1,
          desiredSampRate: 16000
        });
        
        recorder.startRecording();
      })
      .catch(error => {
        console.error('Error accessing microphone:', error);
        alert('Error accessing your microphone. Please check permissions and try again.');
      });
  }
  
  function stopRecording() {
    if (!isRecording || !recorder) return;
    
    isRecording = false;
    
    // Update UI to show loading
    stopButton.classList.add('d-none');
    loadingIndicator.classList.remove('d-none');
    
    // Stop recording
    recorder.stopRecording(() => {
      // Get the recording blob
      audioBlob = recorder.getBlob();
      
      // Submit the recording for processing
      submitRecording(audioBlob);
    });
  }
  
  function submitRecording(blob) {
    const formData = new FormData();
    formData.append('audio', blob, 'recording.webm');
    formData.append('question_id', questions[currentQuestionIndex].id);
    
    fetch('/submit_response', {
      method: 'POST',
      body: formData
    })
    .then(response => response.json())
    .then(data => {
      // Hide loading indicator
      loadingIndicator.classList.add('d-none');
      
      if (data.error) {
        alert(`Error: ${data.error}`);
        // Show record button again
        recordButton.classList.remove('d-none');
        return;
      }
      
      // Show response and feedback
      document.getElementById('response-transcription').textContent = data.transcription;
      document.getElementById('response-feedback').textContent = data.feedback;
      document.getElementById('response-score').textContent = data.score.toFixed(1);
      
      responseContainer.classList.remove('d-none');
      feedbackContainer.classList.remove('d-none');
      
      // Store this question as completed
      if (!completedQuestions.includes(currentQuestionIndex)) {
        completedQuestions.push(currentQuestionIndex);
      }
      
      // Create a hidden element to store the response data
      const responseData = document.createElement('div');
      responseData.classList.add('d-none');
      responseData.setAttribute('data-response-id', questions[currentQuestionIndex].id);
      responseData.setAttribute('data-transcription', data.transcription);
      responseData.setAttribute('data-feedback', data.feedback);
      responseData.setAttribute('data-score', data.score);
      
      // Add to the document
      document.body.appendChild(responseData);
      
      updateProgress();
      
      // Automatically go to next question if available
      if (currentQuestionIndex < totalQuestions - 1) {
        setTimeout(() => {
          goToNextQuestion();
        }, 3000);
      }
    })
    .catch(error => {
      console.error('Error submitting recording:', error);
      loadingIndicator.classList.add('d-none');
      recordButton.classList.remove('d-none');
      alert('Error submitting your response. Please try again.');
    });
  }
  
  function playResponse() {
    const audioPath = playResponseButton.getAttribute('data-audio-path');
    if (audioPath) {
      const audio = new Audio(`/get_audio/${audioPath}`);
      audio.play().catch(error => {
        console.error('Error playing audio:', error);
      });
    }
  }
  
  function goToNextQuestion() {
    if (currentQuestionIndex < totalQuestions - 1) {
      loadQuestion(currentQuestionIndex + 1);
    }
  }
  
  function goToPreviousQuestion() {
    if (currentQuestionIndex > 0) {
      loadQuestion(currentQuestionIndex - 1);
    }
  }
  
  function completeInterview() {
    if (completedQuestions.length < totalQuestions) {
      if (!confirm('You have not completed all questions. Are you sure you want to end the interview?')) {
        return;
      }
    }
    
    // Show loading indicator
    loadingIndicator.classList.remove('d-none');
    completeInterviewButton.disabled = true;
    
    fetch('/complete_interview', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ interview_id: interviewId })
    })
    .then(response => response.json())
    .then(data => {
      loadingIndicator.classList.add('d-none');
      
      if (data.error) {
        alert(`Error: ${data.error}`);
        completeInterviewButton.disabled = false;
        return;
      }
      
      // Redirect to results page
      window.location.href = data.redirect;
    })
    .catch(error => {
      console.error('Error completing interview:', error);
      loadingIndicator.classList.add('d-none');
      completeInterviewButton.disabled = false;
      alert('Error completing the interview. Please try again.');
    });
  }
});
