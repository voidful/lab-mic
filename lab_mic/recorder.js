function render({ model, el }) {
  const button = document.createElement("button");
  const status = document.createElement("p");
  const preview = document.createElement("audio");
  button.type = "button";
  button.textContent = "Start recording";
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  status.textContent = model.get("info").message;
  preview.controls = true;
  preview.hidden = true;
  preview.setAttribute("aria-label", "Review recording");
  preview.style.maxWidth = "100%";
  const panel = document.createElement("div");
  panel.className = "lab-mic-panel";
  panel.setAttribute("role", "group");
  panel.setAttribute("aria-label", "Audio recorder");
  panel.append(button, status, preview);
  el.append(panel);

  let take = null;
  let stream = null;
  let recorder = null;
  let previewURL = null;
  let state = "idle";

  function release() {
    if (stream) stream.getTracks().forEach(track => track.stop());
    stream = null;
    recorder = null;
  }

  function clearPreview() {
    preview.pause();
    preview.removeAttribute("src");
    preview.hidden = true;
    if (previewURL) URL.revokeObjectURL(previewURL);
    previewURL = null;
  }

  function show(next, label, message) {
    state = next;
    panel.dataset.state = next;
    button.setAttribute("aria-disabled", String(next === "processing"));
    button.textContent = label;
    status.textContent = message;
  }

  function fail(message) {
    const id = take;
    take = null;
    release();
    clearPreview();
    show("error", "Try again", message);
    if (id) model.send({ event: "error", take: id, message });
  }

  function update() {
    const info = model.get("info");
    if (info.take !== take) return;
    if (info.state === "ready" || info.state === "error") {
      show(info.state, info.state === "ready" ? "Record again" : "Try again", info.message);
      take = null;
    }
  }

  async function start() {
    clearPreview();
    const id = take = Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-");
    show("requesting", "Cancel", "Waiting for microphone permission");
    model.send({ event: "request", take: id });
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      fail("Microphone unavailable. Use a supported browser on HTTPS or localhost.");
      return;
    }
    try {
      const input = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (take !== id) {
        input.getTracks().forEach(track => track.stop());
        return;
      }
      stream = input;
      const chunks = [];
      recorder = new MediaRecorder(input);
      recorder.ondataavailable = event => {
        if (take === id && event.data.size) chunks.push(event.data);
      };
      recorder.onerror = () => {
        if (take === id) fail("Recording failed. Check your input device and try again.");
      };
      recorder.onstop = async () => {
        if (take !== id) return;
        const blob = new Blob(chunks, { type: recorder.mimeType });
        release();
        if (!blob.size) return fail("No audio captured. Try a longer recording.");
        show("processing", "Processing…", "Converting audio in Python");
        try {
          const buffer = await blob.arrayBuffer();
          if (take !== id) return;
          previewURL = URL.createObjectURL(blob);
          preview.src = previewURL;
          preview.hidden = false;
          model.send({ event: "audio", take: id }, undefined, [buffer]);
        } catch {
          if (take === id) fail("Audio transfer failed. Check the kernel connection.");
        }
      };
      recorder.start();
      model.send({ event: "recording", take: id });
      show("recording", "Stop recording", "Recording. Stop when you are finished.");
    } catch (error) {
      if (take !== id) return;
      fail(error.name === "NotAllowedError"
        ? "Microphone permission denied. Allow access in the browser, then try again."
        : "Cannot open the microphone. Check your device and try again.");
    }
  }

  button.onclick = () => {
    if (state === "requesting") return fail("Request cancelled.");
    if (state === "recording") {
      show("processing", "Stopping…", "Finishing recording");
      try { recorder.stop(); }
      catch { fail("Cannot stop recording. Try again."); }
    } else if (state !== "processing") {
      start();
    }
  };

  function cleanup() {
    take = null;
    release();
    clearPreview();
    model.off("change:info", update);
    window.removeEventListener("pagehide", cleanup);
  }
  model.on("change:info", update);
  window.addEventListener("pagehide", cleanup);
  return cleanup;
}

export default { render };
