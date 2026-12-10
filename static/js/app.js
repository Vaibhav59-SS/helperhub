/**
 * HelperHub Web Application Client Scripts
 * Includes Voice Assistant (Web Speech API) & UI Interactions
 */

document.addEventListener("DOMContentLoaded", () => {
  // -------------------------------------------------------------
  // Chat Auto-Scroll
  // -------------------------------------------------------------
  const chatMessages = document.querySelector("#chat-messages");
  if (chatMessages) {
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  // -------------------------------------------------------------
  // Voice Assistant (Web Speech API)
  // -------------------------------------------------------------
  const voiceToggleBtn = document.querySelector("#voice-toggle-btn");
  const voicePanel = document.querySelector("#voice-panel");
  const voiceCloseBtn = document.querySelector("#voice-close-btn");
  const voiceListenBtn = document.querySelector("#voice-listen-btn");
  const voiceSpeakBtn = document.querySelector("#voice-speak-btn");
  const voiceStopBtn = document.querySelector("#voice-stop-btn");
  const voiceStatus = document.querySelector("#voice-status");
  const voiceTranscript = document.querySelector("#voice-transcript");

  // Toggle Panel
  if (voiceToggleBtn && voicePanel) {
    voiceToggleBtn.addEventListener("click", () => {
      const isHidden = voicePanel.style.display === "none" || !voicePanel.style.display;
      voicePanel.style.display = isHidden ? "block" : "none";
    });
  }

  if (voiceCloseBtn && voicePanel) {
    voiceCloseBtn.addEventListener("click", () => {
      voicePanel.style.display = "none";
      if (window.speechSynthesis) window.speechSynthesis.cancel();
    });
  }

  // Voice Synthesis (Reading Guidance)
  const pageGuideText =
    "Welcome to HelperHub domestic helper job portal. " +
    "You can browse open jobs, manage your profile, apply for positions, or submit documents for manual administrative review. " +
    "You can also use voice commands by clicking the microphone button.";

  if (voiceSpeakBtn) {
    voiceSpeakBtn.addEventListener("click", () => {
      if (!("speechSynthesis" in window)) {
        if (voiceStatus) voiceStatus.textContent = "Speech synthesis not supported in this browser.";
        return;
      }
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(pageGuideText);
      utterance.rate = 1.0;
      utterance.onstart = () => {
        if (voiceStatus) voiceStatus.textContent = "Reading page guidance...";
      };
      utterance.onend = () => {
        if (voiceStatus) voiceStatus.textContent = "Finished speaking.";
      };
      window.speechSynthesis.speak(utterance);
    });
  }

  if (voiceStopBtn) {
    voiceStopBtn.addEventListener("click", () => {
      if (window.speechSynthesis) window.speechSynthesis.cancel();
      if (voiceStatus) voiceStatus.textContent = "Voice stopped.";
    });
  }

  // Voice Recognition (Speech-to-Text Commands)
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  let recognition = null;
  let isListening = false;

  if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = "en-US";

    recognition.onstart = () => {
      isListening = true;
      if (voiceListenBtn) voiceListenBtn.classList.add("listening");
      if (voiceToggleBtn) voiceToggleBtn.classList.add("listening");
      if (voiceStatus) voiceStatus.textContent = "Listening... Speak a command.";
    };

    recognition.onend = () => {
      isListening = false;
      if (voiceListenBtn) voiceListenBtn.classList.remove("listening");
      if (voiceToggleBtn) voiceToggleBtn.classList.remove("listening");
    };

    recognition.onerror = (event) => {
      isListening = false;
      if (voiceListenBtn) voiceListenBtn.classList.remove("listening");
      if (voiceToggleBtn) voiceToggleBtn.classList.remove("listening");
      if (voiceStatus) {
        if (event.error === "not-allowed") {
          voiceStatus.textContent = "Microphone access denied. Please grant permission in browser settings.";
        } else {
          voiceStatus.textContent = "Voice recognition error: " + event.error;
        }
      }
    };

    recognition.onresult = (event) => {
      const command = event.results[0][0].transcript.toLowerCase().trim();
      if (voiceTranscript) {
        voiceTranscript.textContent = `Heard: "${command}"`;
      }

      handleVoiceCommand(command);
    };
  }

  if (voiceListenBtn) {
    voiceListenBtn.addEventListener("click", () => {
      if (!SpeechRecognition) {
        if (voiceStatus) {
          voiceStatus.textContent = "Speech recognition is not supported in this browser. Try Chrome or Edge.";
        }
        return;
      }
      if (isListening) {
        recognition.stop();
      } else {
        try {
          recognition.start();
        } catch (e) {
          console.error(e);
        }
      }
    });
  }

  function handleVoiceCommand(cmd) {
    if (voiceStatus) voiceStatus.textContent = `Executing command: "${cmd}"`;

    if (cmd.includes("job") || cmd.includes("work")) {
      window.location.href = "/jobs";
    } else if (cmd.includes("profile")) {
      window.location.href = "/profile";
    } else if (cmd.includes("application")) {
      window.location.href = "/applications";
    } else if (cmd.includes("message") || cmd.includes("chat")) {
      window.location.href = "/messages";
    } else if (cmd.includes("dashboard")) {
      window.location.href = "/dashboard";
    } else if (cmd.includes("verification") || cmd.includes("document")) {
      window.location.href = "/verification";
    } else if (cmd.includes("video") || cmd.includes("kyc") || cmd.includes("appointment")) {
      window.location.href = "/video-kyc";
    } else if (cmd.includes("home")) {
      window.location.href = "/";
    } else if (cmd.startsWith("search for ")) {
      const query = cmd.replace("search for ", "").trim();
      window.location.href = "/jobs?q=" + encodeURIComponent(query);
    } else {
      if (voiceStatus) voiceStatus.textContent = `Command not recognized. Say 'open jobs', 'open dashboard', etc.`;
    }
  }

  // -------------------------------------------------------------
  // Quick-Fill Demo Credentials (for demonstration convenience)
  // -------------------------------------------------------------
  window.fillDemoCredentials = function (role) {
    const emailField = document.querySelector("#login-email");
    const passwordField = document.querySelector("#login-password");
    if (!emailField || !passwordField) return;

    if (role === "admin") {
      emailField.value = "admin@example.test";
      passwordField.value = "DemoAdmin123!";
    } else if (role === "worker") {
      emailField.value = "worker@example.test";
      passwordField.value = "DemoWorker123!";
    } else if (role === "employer") {
      emailField.value = "employer@example.test";
      passwordField.value = "DemoEmployer123!";
    }
  };

  // -------------------------------------------------------------
  // Input Restrictions: Mobile Number (10 digits only) & Name (letters/spaces only)
  // -------------------------------------------------------------
  // Mobile numbers: Only numbers allowed, strictly restricted to 10 digits
  const attachPhoneRestrictions = (el) => {
    el.setAttribute("maxlength", "10");
    el.setAttribute("inputmode", "numeric");
    el.addEventListener("input", function () {
      this.value = this.value.replace(/\D/g, "").slice(0, 10);
    });
  };

  document.querySelectorAll('input[name="phone"], #reg-phone, input[type="tel"]').forEach(attachPhoneRestrictions);

  // Names: Letters and spaces only, strictly no special symbols and no digits
  const attachNameRestrictions = (el) => {
    el.addEventListener("input", function () {
      this.value = this.value.replace(/[^A-Za-z\s]/g, "");
    });
  };

  document.querySelectorAll('#reg-name, input[name="name"]').forEach(attachNameRestrictions);
});
