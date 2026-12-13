/*
  Keep the new conversation draft in this browser (SCRUM-128). Nothing is sent to the server.
  Each account has its own key. Drafts remain in localStorage after logout and anyone with
  access to this browser profile can inspect them. Clearing the box removes the key.
  When Send is implemented, clear it after a successful send.
*/
(function () {
  "use strict";

  var box = document.querySelector("textarea[data-draft-key]");
  if (!box) {
    return;
  }
  var key = box.getAttribute("data-draft-key");

  function read() {
    try {
      return window.localStorage.getItem(key);
    } catch (error) {
      return null;
    }
  }

  function write(text) {
    try {
      if (text.trim() === "") {
        window.localStorage.removeItem(key);
      } else {
        window.localStorage.setItem(key, text);
      }
    } catch (error) {
      // Storage unavailable: keep working without saving.
    }
  }

  // The user may have started typing while this deferred script was loading.
  if (box.value !== "") {
    write(box.value);
  } else {
    box.value = read() || "";
  }

  box.addEventListener("input", function () {
    write(box.value);
  });

  // A history entry can outlive the login that supplied its draft key.
  window.addEventListener("pagehide", function () {
    box.readOnly = true;
    box.value = "";
  });

  window.addEventListener("pageshow", function (event) {
    if (event.persisted) {
      window.location.reload();
    }
  });
})();
