(() => {
  const trigger = document.getElementById("sosButton");
  if (!trigger) return;

  const modalElement = document.getElementById("sosModal");
  const modal = bootstrap.Modal.getOrCreateInstance(modalElement, { backdrop: "static" });
  const confirmButton = document.getElementById("confirmSos");
  const cancelButton = document.getElementById("cancelSos");
  const noGpsButton = document.getElementById("sendWithoutLocation");
  const stopButton = document.getElementById("stopSiren");
  const countdownPanel = document.getElementById("countdownPanel");
  const countdownNumber = document.getElementById("countdownNumber");
  const progress = document.getElementById("sosProgress");
  const resultPanel = document.getElementById("smsResults");
  const locationStatus = document.getElementById("locationStatus");
  const emergencyStatus = document.getElementById("emergencyStatus");
  const overlay = document.getElementById("alarmOverlay");
  let countdownTimer;
  let phase = "idle";
  let audioContext;
  let sirenOscillator;
  let sirenGain;
  let alertRequestId;
  let audioSweep;
  let locationFailureReason = "unavailable";

  const setStatus = (message) => {
    if (emergencyStatus) emergencyStatus.textContent = message;
  };
  const setProgress = (message) => {
    progress.textContent = message;
    progress.classList.remove("d-none");
  };
  const startSiren = async () => {
    overlay.classList.add("alarm-active");
    document.body.classList.add("alarm-active");
    stopButton.classList.remove("d-none");
    if (navigator.vibrate) navigator.vibrate([300, 150, 300, 150, 600]);
    try {
      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      if (!AudioContextClass) return;
      audioContext = new AudioContextClass();
      await audioContext.resume();
      sirenOscillator = audioContext.createOscillator();
      sirenGain = audioContext.createGain();
      sirenOscillator.type = "sawtooth";
      sirenGain.gain.value = 0.045;
      sirenOscillator.connect(sirenGain);
      sirenGain.connect(audioContext.destination);
      sirenOscillator.start();
      let rising = true;
      sirenOscillator.frequency.value = 620;
      audioSweep = window.setInterval(() => {
        if (!audioContext || !sirenOscillator) return;
        sirenOscillator.frequency.setTargetAtTime(rising ? 1050 : 620, audioContext.currentTime, 0.16);
        rising = !rising;
      }, 520);
    } catch (error) {
      console.warn("Siren audio is unavailable in this browser.", error);
    }
  };
  const stopSiren = () => {
    window.clearInterval(audioSweep);
    audioSweep = undefined;
    if (sirenOscillator) {
      try { sirenOscillator.stop(); } catch (_) { /* Already stopped. */ }
      sirenOscillator.disconnect();
      sirenOscillator = undefined;
    }
    if (sirenGain) {
      sirenGain.disconnect();
      sirenGain = undefined;
    }
    if (audioContext) {
      audioContext.close().catch(() => {});
      audioContext = undefined;
    }
    if (navigator.vibrate) navigator.vibrate(0);
    overlay.classList.remove("alarm-active");
    document.body.classList.remove("alarm-active");
    stopButton.classList.add("d-none");
  };
  const resetModal = () => {
    window.clearInterval(countdownTimer);
    countdownTimer = undefined;
    stopSiren();
    phase = "idle";
    countdownPanel.classList.add("d-none");
    progress.classList.add("d-none");
    resultPanel.classList.add("d-none");
    resultPanel.replaceChildren();
    noGpsButton.classList.add("d-none");
    confirmButton.classList.remove("d-none");
    confirmButton.disabled = false;
    cancelButton.classList.remove("d-none");
    cancelButton.textContent = "Cancel emergency";
  };
  const displayResults = (payload) => {
    resultPanel.replaceChildren();
    const summary = document.createElement("p");
    summary.className = payload.status === "sent" ? "result-summary success" : "result-summary warning";
    if (payload.total_count === 0) {
      summary.textContent = "Alert saved, but no emergency contacts are registered yet.";
    } else {
      summary.textContent = `${payload.sent_count} of ${payload.total_count} emergency SMS message(s) accepted by Twilio.`;
    }
    resultPanel.append(summary);
    (payload.sms_results || []).forEach((item) => {
      const row = document.createElement("div");
      row.className = "sms-result-row";
      const label = document.createElement("span");
      label.textContent = `${item.contact} · ${item.phone}`;
      const status = document.createElement("strong");
      const accepted = ["accepted", "queued", "sending", "sent", "delivered"].includes(item.status);
      status.textContent = item.status.charAt(0).toUpperCase() + item.status.slice(1);
      status.className = accepted ? "text-success" : "text-danger";
      row.append(label, status);
      resultPanel.append(row);
    });
    resultPanel.classList.remove("d-none");
  };
  const sendAlert = async (position, locationReason) => {
    if (phase === "sending" || phase === "done") return;
    phase = "sending";
    noGpsButton.classList.add("d-none");
    confirmButton.classList.add("d-none");
    cancelButton.classList.add("d-none");
    stopButton.classList.remove("d-none");
    setProgress(position
      ? "Location received. Sending your alert to your contacts…"
      : "Sending your alert without GPS location…");
    setStatus("Sending emergency alert");
    if (position) {
      const { latitude, longitude } = position.coords;
      if (locationStatus) locationStatus.textContent = `${latitude.toFixed(5)}, ${longitude.toFixed(5)} · resolving address`;
    }
    const body = {
      request_id: alertRequestId,
      latitude: position ? position.coords.latitude : null,
      longitude: position ? position.coords.longitude : null,
      location_unavailable_reason: locationReason || null,
    };
    try {
      const response = await fetch("/alerts/send", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": document.querySelector('meta[name="csrf-token"]').content,
          "Accept": "application/json",
        },
        credentials: "same-origin",
        body: JSON.stringify(body),
      });
      const payload = await response.json().catch(() => ({
        error: "The server returned an invalid response. Please check your connection.",
      }));
      if (!response.ok) throw new Error(payload.error || "The alert could not be sent.");
      phase = "done";
      setProgress(payload.status === "sent"
        ? `Alert #${payload.alert_id} accepted by Twilio. SMS delivery may still be in progress.`
        : `Alert #${payload.alert_id} recorded. SMS status: ${payload.status}.`);
      setStatus(payload.status === "sent" ? "Alert accepted by SMS provider" : "Alert recorded — check delivery status");
      if (locationStatus) locationStatus.textContent = payload.location;
      displayResults(payload);
    } catch (error) {
      phase = "done";
      setProgress(error.message || "The alert could not be sent. Please try again or contact emergency services.");
      setStatus("Alert delivery needs attention");
      const failed = document.createElement("p");
      failed.className = "result-summary warning";
      failed.textContent = "No successful server confirmation was received. Check your connection before retrying.";
      resultPanel.replaceChildren(failed);
      resultPanel.classList.remove("d-none");
    } finally {
      stopSiren();
      cancelButton.classList.remove("d-none");
      cancelButton.textContent = "Close";
      if (navigator.vibrate) navigator.vibrate(0);
    }
  };
  const requestLocation = () => {
    phase = "locating";
    countdownPanel.classList.add("d-none");
    setProgress("Requesting your current GPS location…");
    setStatus("Waiting for GPS location");
    if (!navigator.geolocation) {
      locationFailureReason = "unsupported";
      if (locationStatus) locationStatus.textContent = "GPS is not supported by this browser";
      setProgress("GPS is not supported. You can still send an alert without location.");
      noGpsButton.classList.remove("d-none");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        if (phase === "locating") sendAlert(position, null);
      },
      (error) => {
        if (phase !== "locating") return;
        const reasons = { 1: "permission_denied", 2: "unavailable", 3: "timeout" };
        const reason = reasons[error.code] || "unavailable";
        locationFailureReason = reason;
        const messages = {
          permission_denied: "Location permission was denied",
          unavailable: "Your location could not be determined",
          timeout: "Location request timed out",
        };
        if (locationStatus) locationStatus.textContent = `${messages[reason]} — GPS unavailable`;
        setProgress(`${messages[reason]}. Your alert can still be sent without GPS.`);
        noGpsButton.classList.remove("d-none");
      },
      { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 },
    );
  };

  trigger.addEventListener("click", () => {
    if (phase !== "idle" && phase !== "done") return;
    resetModal();
    alertRequestId = window.crypto && crypto.randomUUID
      ? crypto.randomUUID()
      : "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (char) => {
        const random = Math.random() * 16 | 0;
        return (char === "x" ? random : (random & 3 | 8)).toString(16);
      });
    setStatus("Emergency alert ready");
    modal.show();
  });
  confirmButton.addEventListener("click", async () => {
    if (phase !== "idle") return;
    phase = "countdown";
    confirmButton.disabled = true;
    confirmButton.classList.add("d-none");
    cancelButton.classList.remove("d-none");
    countdownPanel.classList.remove("d-none");
    await startSiren();
    if (phase !== "countdown") return;
    let remaining = 5;
    countdownNumber.textContent = remaining;
    setProgress("Emergency sequence started. Cancel any time before the alert is sent.");
    setStatus("Emergency sequence in progress");
    countdownTimer = window.setInterval(() => {
      remaining -= 1;
      countdownNumber.textContent = remaining;
      if (remaining <= 0) {
        window.clearInterval(countdownTimer);
        countdownTimer = undefined;
        requestLocation();
      }
    }, 1000);
  });
  noGpsButton.addEventListener("click", () => {
    if (phase === "locating") sendAlert(null, locationFailureReason);
  });
  cancelButton.addEventListener("click", () => {
    if (phase === "countdown") {
      resetModal();
      setStatus("Emergency alert cancelled");
    } else if (phase === "locating") {
      resetModal();
      setStatus("Emergency alert cancelled");
    } else if (phase === "idle") {
      setStatus("Emergency system ready");
    } else if (phase === "done") {
      resetModal();
      setStatus("Emergency system ready");
    }
  });
  stopButton.addEventListener("click", stopSiren);
  modalElement.addEventListener("hidden.bs.modal", () => {
    if (phase === "countdown") {
      resetModal();
      setStatus("Emergency alert cancelled");
    } else if (phase === "locating") {
      resetModal();
      setStatus("Emergency alert cancelled");
    } else if (phase === "idle") {
      stopSiren();
    }
  });
})();
