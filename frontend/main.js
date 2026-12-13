$(document).ready(function () {
  eel.init()();

  if ($.fn && $.fn.textillate) {
    $(".text").textillate({
      loop: true,
      speed: 1500,
      sync: true,
      in: { effect: "bounceIn" },
      out: { effect: "bounceOut" },
    });
  }

  if (typeof SiriWave !== "undefined") {
    new SiriWave({
      container: document.getElementById("siri-container"),
      width: 940,
      style: "ios9",
      amplitude: 1,
      speed: 0.3,
      height: 200,
      autostart: true,
      waveColor: "#ff0000",
      waveOffset: 0,
      rippleEffect: true,
      rippleColor: "#ffffff",
    });
  }

  eel.expose(showChat);
  function showChat() {
    $("#Start").attr("hidden", true);
    $("#SiriWave").attr("hidden", true);
    $("#Oval").attr("hidden", false);
  }

  function startListening() {
    if ($("#Oval").prop("hidden")) {
      return;
    }
    eel.playAssistantSound();
    $("#Oval").attr("hidden", true);
    $("#SiriWave").attr("hidden", false);
    eel.takeAllCommands()();
  }

  eel.expose(triggerMic);
  function triggerMic() {
    startListening();
  }

  $("#MicBtn").click(function () {
    startListening();
  });

  $("#RetryAuthBtn").click(function () {
    eel.retryFaceAuth()();
  });

  $("#SkipAuthBtn").click(function () {
    eel.skipFaceAuth()();
  });

  document.addEventListener(
    "keydown",
    function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key && e.key.toLowerCase() === "j") {
        e.preventDefault();
        startListening();
      }
    },
    false
  );

  function PlayAssistant(message) {
    if (message && message.trim() !== "") {
      $("#Oval").attr("hidden", true);
      $("#SiriWave").attr("hidden", false);
      eel.takeAllCommands(message)();
      $("#chatbox").val("");
      $("#MicBtn").attr("hidden", false);
      $("#SendBtn").attr("hidden", true);
    }
  }

  function ShowHideButton(message) {
    if (message.length === 0) {
      $("#MicBtn").attr("hidden", false);
      $("#SendBtn").attr("hidden", true);
    } else {
      $("#MicBtn").attr("hidden", true);
      $("#SendBtn").attr("hidden", false);
    }
  }

  $("#chatbox").keyup(function () {
    let message = $("#chatbox").val();
    ShowHideButton(message);
  });

  $("#SendBtn").click(function () {
    let message = $("#chatbox").val();
    PlayAssistant(message);
  });

  $("#chatbox").keydown(function (e) {
    let key = e.which || e.keyCode;
    if (key === 13) {
      e.preventDefault();
      let message = $("#chatbox").val();
      PlayAssistant(message);
    }
  });

  $("#SettingBtn").click(function () {
    $("#settingsSaveStatus").text("");
    $("#geminiKeyInput").val("");
    $("#picovoiceKeyInput").val("");
    eel.getApiKeysStatus()(function (status) {
      if (status) {
        $("#geminiKeyStatus").text("Current: " + status.gemini_masked);
        $("#picovoiceKeyStatus").text("Current: " + status.picovoice_masked);
      }
    });
    if (typeof bootstrap !== "undefined" && bootstrap.Modal) {
      var modalEl = document.getElementById("settingsModal");
      bootstrap.Modal.getOrCreateInstance(modalEl).show();
    }
  });

  $("#SaveSettingsBtn").click(function () {
    let geminiKey = $("#geminiKeyInput").val() || "";
    let picovoiceKey = $("#picovoiceKeyInput").val() || "";
    eel.saveApiKeys(geminiKey, picovoiceKey)(function (res) {
      if (res && res.status === "saved") {
        $("#settingsSaveStatus").text("Keys saved successfully.");
        eel.getApiKeysStatus()(function (status) {
          if (status) {
            $("#geminiKeyStatus").text("Current: " + status.gemini_masked);
            $("#picovoiceKeyStatus").text("Current: " + status.picovoice_masked);
          }
        });
      }
    });
  });
});
