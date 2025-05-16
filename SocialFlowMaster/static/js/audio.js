/**
 * Audio utility functions for the Interview AI application
 */

// Initialize audio context when allowed by user interaction
let audioContext = null;

function initAudioContext() {
  if (!audioContext) {
    try {
      audioContext = new (window.AudioContext || window.webkitAudioContext)();
      return true;
    } catch (e) {
      console.error('Error initializing AudioContext:', e);
      return false;
    }
  }
  return true;
}

// Function to handle microphone access
async function requestMicrophoneAccess() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    return stream;
  } catch (err) {
    console.error('Error accessing microphone:', err);
    throw new Error('Could not access microphone. Please check permissions and try again.');
  }
}

// Function to create a visualizer for audio recording
function createAudioVisualizer(stream, canvas) {
  if (!initAudioContext()) return null;
  
  const canvasCtx = canvas.getContext('2d');
  const source = audioContext.createMediaStreamSource(stream);
  const analyzer = audioContext.createAnalyser();
  
  analyzer.fftSize = 256;
  source.connect(analyzer);
  
  const bufferLength = analyzer.frequencyBinCount;
  const dataArray = new Uint8Array(bufferLength);
  
  // Clear the canvas
  canvasCtx.clearRect(0, 0, canvas.width, canvas.height);
  
  // Draw the visualizer
  function draw() {
    const drawVisual = requestAnimationFrame(draw);
    
    analyzer.getByteFrequencyData(dataArray);
    
    canvasCtx.fillStyle = 'rgb(23, 25, 35)';
    canvasCtx.fillRect(0, 0, canvas.width, canvas.height);
    
    const barWidth = (canvas.width / bufferLength) * 2.5;
    let barHeight;
    let x = 0;
    
    for (let i = 0; i < bufferLength; i++) {
      barHeight = dataArray[i] / 2;
      
      canvasCtx.fillStyle = `rgb(${barHeight + 100}, 65, 255)`;
      canvasCtx.fillRect(x, canvas.height - barHeight, barWidth, barHeight);
      
      x += barWidth + 1;
    }
  }
  
  draw();
  
  return {
    analyzer,
    stop: function() {
      source.disconnect();
    }
  };
}

// Helper function to play audio with visualizer
function playAudioWithVisualizer(audioElement, canvas) {
  if (!initAudioContext()) return;
  
  const canvasCtx = canvas.getContext('2d');
  const source = audioContext.createMediaElementSource(audioElement);
  const analyzer = audioContext.createAnalyser();
  
  analyzer.fftSize = 256;
  source.connect(analyzer);
  analyzer.connect(audioContext.destination);
  
  const bufferLength = analyzer.frequencyBinCount;
  const dataArray = new Uint8Array(bufferLength);
  
  // Draw the visualizer
  function draw() {
    if (audioElement.paused) {
      canvasCtx.clearRect(0, 0, canvas.width, canvas.height);
      return;
    }
    
    const drawVisual = requestAnimationFrame(draw);
    
    analyzer.getByteFrequencyData(dataArray);
    
    canvasCtx.fillStyle = 'rgb(23, 25, 35)';
    canvasCtx.fillRect(0, 0, canvas.width, canvas.height);
    
    const barWidth = (canvas.width / bufferLength) * 2.5;
    let barHeight;
    let x = 0;
    
    for (let i = 0; i < bufferLength; i++) {
      barHeight = dataArray[i] / 2;
      
      canvasCtx.fillStyle = `rgb(65, 165, ${barHeight + 100})`;
      canvasCtx.fillRect(x, canvas.height - barHeight, barWidth, barHeight);
      
      x += barWidth + 1;
    }
  }
  
  draw();
  
  // Listen for audio end to clean up
  audioElement.addEventListener('ended', function() {
    source.disconnect();
  });
  
  return analyzer;
}
