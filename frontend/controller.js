$(document).ready(function () {
  function escapeHtml(text) {
    var div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
  }

  eel.expose(DisplayStartStatus);
  function DisplayStartStatus(message) {
    $("#WishMessage").text(message || "");
  }

  eel.expose(DisplayMessage);
  function DisplayMessage(message) {
    $("#Oval").attr("hidden", true);
    $("#SiriWave").attr("hidden", false);
    $("#ask-text").text(message || "");
  }

  eel.expose(ShowHood);
  function ShowHood() {
    $("#Start").attr("hidden", true);
    $("#SiriWave").attr("hidden", true);
    $("#Oval").attr("hidden", false);
  }

  eel.expose(senderText);
  function senderText(message) {
    var chatBox = document.getElementById("chat-canvas-body");
    if (message && message.trim() !== "") {
      chatBox.innerHTML +=
        '<div class="row justify-content-end mb-4">' +
        '<div class="width-size">' +
        '<div class="sender_message">' + escapeHtml(message) + '</div>' +
        '</div></div>';
      chatBox.scrollTop = chatBox.scrollHeight;
    }
  }

  eel.expose(receiverText);
  function receiverText(message) {
    var chatBox = document.getElementById("chat-canvas-body");
    if (message && message.trim() !== "") {
      chatBox.innerHTML +=
        '<div class="row justify-content-start mb-4">' +
        '<div class="width-size">' +
        '<div class="receiver_message">' + escapeHtml(message) + '</div>' +
        '</div></div>';
      chatBox.scrollTop = chatBox.scrollHeight;
    }
  }

  eel.expose(hideLoader);
  function hideLoader() {
    $("#Loader").attr("hidden", true);
    $("#FaceAuth").attr("hidden", false);
  }

  eel.expose(hideFaceAuth);
  function hideFaceAuth() {
    $("#FaceAuth").attr("hidden", true);
    $("#FaceAuthActions").attr("hidden", true);
    $("#FaceAuthSuccess").attr("hidden", false);
  }

  eel.expose(hideFaceAuthSuccess);
  function hideFaceAuthSuccess() {
    $("#FaceAuthSuccess").attr("hidden", true);
    $("#HelloGreet").attr("hidden", false);
  }

  eel.expose(showFaceAuthRetry);
  function showFaceAuthRetry() {
    $("#FaceAuthActions").attr("hidden", false);
  }

  eel.expose(hideFaceAuthRetry);
  function hideFaceAuthRetry() {
    $("#FaceAuthActions").attr("hidden", true);
  }

  eel.expose(hideStart);
  function hideStart() {
    $("#Start").attr("hidden", true);
    $("#SiriWave").attr("hidden", true);
    $("#Oval").attr("hidden", false).addClass("animated zoomIn");
  }
});
